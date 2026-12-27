"""Service IA : API HTTP de détection."""
import io
import json
import logging
import os
import tempfile
import threading
import time
import urllib.request
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, Request, UploadFile, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.concurrency import run_in_threadpool
from PIL import Image, ImageOps, UnidentifiedImageError

from . import metrics
from .analysis import analyze, choose_alert
from .config import settings
from .detector import Detector
from .live import LiveService
from .video import VideoError, analyze_video, sniff_video

log = logging.getLogger("ai-service")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

Image.MAX_IMAGE_PIXELS = settings.max_image_pixels
ACCEPTED_FORMATS = {"JPEG", "PNG"}
CHUNK = 1024 * 1024


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.detector = Detector(settings.model_path, settings.ort_threads, settings.image_size)
        log.info("Modèle chargé : %s", settings.model_version)
    except Exception:
        app.state.detector = None
        log.exception("Échec du chargement du modèle")
    metrics.MODEL_LOADED.labels(settings.model_version).set(app.state.detector is not None)
    yield
    await live.drain()


app = FastAPI(title="SmartVision AI – service IA", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def measure(request: Request, call_next):
    if request.url.path in {"/health", "/metrics"}:
        return await call_next(request)
    started, status = time.perf_counter(), 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        # Modèle de l'adresse (« /videos/{session_id} ») : jamais d'identifiant dans les mesures
        route = getattr(request.scope.get("route"), "path", "autre")
        metrics.HTTP.labels(route, status).observe(time.perf_counter() - started)


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, exc: ApiError):
    return JSONResponse(status_code=exc.status, content={"code": exc.code, "message": exc.message})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={
        "code": "INVALID_REQUEST",
        "message": "Requête incomplète ou invalide : vérifiez le fichier envoyé et les champs du formulaire.",
    })


def _detector(request: Request) -> Detector:
    detector = request.app.state.detector
    if detector is None:
        raise ApiError(503, "MODEL_UNAVAILABLE", "Le modèle de détection n'est pas disponible.")
    return detector


@app.get("/health")
def health(request: Request):
    _detector(request)
    return {"status": "ok", "modelVersion": settings.model_version}


@app.get("/metrics")
def prometheus_metrics():
    with _jobs_lock:
        metrics.VIDEOS_PENDING.set(sum(j["status"] in UNFINISHED for j in _jobs.values()))
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


async def _read_limited(file: UploadFile) -> bytes:
    data = bytearray()
    while chunk := await file.read(CHUNK):
        data += chunk
        if len(data) > settings.max_upload_bytes:
            raise ApiError(413, "FILE_TOO_LARGE",
                           f"Image trop volumineuse : {settings.max_upload_bytes // (1024 * 1024)} Mo au maximum.")
    if not data:
        raise ApiError(422, "EMPTY_FILE", "Le fichier est vide.")
    return bytes(data)


def _open_image(data: bytes) -> Image.Image:
    """Vérifie le format réel du fichier, puis applique l'orientation EXIF des photos de téléphone."""
    try:
        image = Image.open(io.BytesIO(data))
        if image.format not in ACCEPTED_FORMATS:
            raise ApiError(415, "UNSUPPORTED_MEDIA",
                           "Format non pris en charge. Utilisez une image JPEG ou PNG.")
        image.load()
    except ApiError:
        raise
    except Image.DecompressionBombError:
        raise ApiError(413, "IMAGE_TOO_LARGE", "Image trop grande en nombre de pixels.")
    except UnidentifiedImageError:
        raise ApiError(415, "UNSUPPORTED_MEDIA",
                       "Format non pris en charge. Utilisez une image JPEG ou PNG.")
    except (OSError, SyntaxError, ValueError):
        raise ApiError(422, "CORRUPTED_IMAGE", "L'image est endommagée ou incomplète.")
    return ImageOps.exif_transpose(image).convert("RGB")


@app.post("/detect")
async def detect(request: Request, file: UploadFile = File(...)):
    detector = _detector(request)
    image = _open_image(await _read_limited(file))
    width, height = image.size

    started = time.perf_counter()
    # Calcul hors de la boucle asynchrone, pour garder le service réactif
    detections = await run_in_threadpool(
        detector.detect, image, settings.conf_threshold, settings.iou_threshold, settings.max_detections)
    detections = analyze(detections, width, height)
    alert = choose_alert(detections)
    inference_ms = (time.perf_counter() - started) * 1000
    metrics.INFERENCE.labels("photo").observe(inference_ms / 1000)

    log.info("detect %dx%d : %d objet(s) en %.0f ms", width, height, len(detections), inference_ms)
    return {
        "modelVersion": settings.model_version,
        "imageWidth": width,
        "imageHeight": height,
        "inferenceMs": round(inference_ms, 1),
        "detections": [d.to_dict() for d in detections],
        "alert": alert,
    }


# --- Vidéos -------------------------------------------------------------------
# Une seule vidéo est analysée à la fois ; les suivantes attendent leur tour.
_video_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video")
_jobs: "OrderedDict[str, dict]" = OrderedDict()
_jobs_lock = threading.Lock()
MAX_KEPT_JOBS = 50
UNFINISHED = {"EN_ATTENTE", "EN_COURS"}


def _set_job(session_id: str, **fields) -> None:
    with _jobs_lock:
        _jobs[session_id].update(fields)


def deliver_results(session_id: str, payload: dict) -> None:
    """Envoie les résultats au backend (route interne du contrat), si configuré."""
    if not settings.backend_url:
        return
    req = urllib.request.Request(
        f"{settings.backend_url}/internal/sessions/{session_id}/results",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "X-Internal-Key": settings.internal_api_key},
        method="POST")
    urllib.request.urlopen(req, timeout=10).close()


def _run_video_job(session_id: str, path: str, detector: Detector) -> None:
    _set_job(session_id, status="EN_COURS", progress=0)
    try:
        result = analyze_video(
            path, detector, sample_fps=settings.video_sample_fps, max_seconds=settings.max_video_seconds,
            conf=settings.conf_threshold, iou=settings.iou_threshold, max_det=settings.max_detections,
            on_progress=lambda p: _set_job(session_id, progress=p))
        payload = {"status": "TERMINEE", "progress": 100, "modelVersion": settings.model_version} | result
        log.info("vidéo %s : %d image(s) analysée(s), %d objet(s), %d alerte(s)", session_id,
                 result["framesAnalyzed"], len(result["detections"]), len(result["alerts"]))
    except VideoError as exc:
        payload = {"status": "ECHEC", "progress": 100, "modelVersion": settings.model_version,
                   "error": {"code": exc.code, "message": exc.message}, "detections": [], "alerts": []}
    except Exception:
        log.exception("Échec de l'analyse vidéo %s", session_id)
        payload = {"status": "ECHEC", "progress": 100, "modelVersion": settings.model_version,
                   "error": {"code": "INTERNAL_ERROR", "message": "L'analyse de la vidéo a échoué."},
                   "detections": [], "alerts": []}
    finally:
        os.unlink(path)
    try:
        deliver_results(session_id, payload)
        delivered = bool(settings.backend_url)
    except Exception:
        log.exception("Résultats de la vidéo %s non transmis au backend", session_id)
        delivered = False
    _set_job(session_id, **payload, delivered=delivered)
    metrics.VIDEOS.labels(payload["status"]).inc()


def _forget_old_jobs() -> None:
    finished = [k for k, v in _jobs.items() if v["status"] not in UNFINISHED]
    for key in finished[:max(0, len(_jobs) - MAX_KEPT_JOBS)]:
        del _jobs[key]


@app.post("/videos", status_code=202)
async def submit_video(request: Request, sessionId: uuid.UUID = Form(...), file: UploadFile = File(...)):
    detector = _detector(request)
    session_id = str(sessionId)
    with _jobs_lock:
        if session_id in _jobs:
            raise ApiError(409, "SESSION_EXISTS", "Une vidéo est déjà associée à cette session.")
        if sum(j["status"] in UNFINISHED for j in _jobs.values()) >= settings.max_pending_videos:
            raise ApiError(503, "BUSY", "Trop de vidéos en attente. Réessayez dans quelques minutes.")

    fd, path = tempfile.mkstemp(suffix=".video")
    size = 0
    try:
        with os.fdopen(fd, "wb") as out:
            while chunk := await file.read(CHUNK):
                if size == 0 and sniff_video(chunk[:16]) is None:
                    raise ApiError(415, "UNSUPPORTED_MEDIA",
                                   "Format non pris en charge. Utilisez une vidéo MP4 ou WebM.")
                size += len(chunk)
                if size > settings.max_video_bytes:
                    raise ApiError(413, "FILE_TOO_LARGE",
                                   f"Vidéo trop volumineuse : {settings.max_video_bytes // (1024 * 1024)} Mo au maximum.")
                out.write(chunk)
        if size == 0:
            raise ApiError(422, "EMPTY_FILE", "Le fichier est vide.")
    except BaseException:
        os.unlink(path)
        raise

    with _jobs_lock:
        _forget_old_jobs()
        _jobs[session_id] = {"sessionId": session_id, "status": "EN_ATTENTE", "progress": 0}
    _video_executor.submit(_run_video_job, session_id, path, detector)
    return {"sessionId": session_id, "status": "EN_ATTENTE"}


@app.get("/videos/{session_id}")
def video_status(session_id: uuid.UUID):
    with _jobs_lock:
        job = _jobs.get(str(session_id))
        if job is None:
            raise ApiError(404, "NOT_FOUND", "Aucune vidéo pour cette session.")
        return dict(job)


# --- Caméra en direct ---------------------------------------------------------
live = LiveService(lambda session_id, payload: deliver_results(session_id, payload))


@app.websocket("/ws/detect")
async def live_detect(ws: WebSocket):
    await live.handle(ws, ws.app.state.detector)
