"""Service IA : API HTTP de détection."""
import io
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from PIL import Image, ImageOps, UnidentifiedImageError

from .analysis import analyze, choose_alert
from .config import settings
from .detector import Detector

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
        app.state.detector = Detector(settings.model_path, settings.ort_threads)
        log.info("Modèle chargé : %s", settings.model_version)
    except Exception:
        app.state.detector = None
        log.exception("Échec du chargement du modèle")
    yield


app = FastAPI(title="SmartVision AI – service IA", version="0.1.0", lifespan=lifespan)


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, exc: ApiError):
    return JSONResponse(status_code=exc.status, content={"code": exc.code, "message": exc.message})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={
        "code": "INVALID_REQUEST",
        "message": "Requête incomplète : envoyez une image dans le champ « file ».",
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

    log.info("detect %dx%d : %d objet(s) en %.0f ms", width, height, len(detections), inference_ms)
    return {
        "modelVersion": settings.model_version,
        "imageWidth": width,
        "imageHeight": height,
        "inferenceMs": round(inference_ms, 1),
        "detections": [d.to_dict() for d in detections],
        "alert": alert,
    }
