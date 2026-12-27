"""Caméra en direct : WebSocket /ws/detect (docs/api/websocket.md).

Une image est analysée pendant qu'une seule autre attend : une nouvelle image remplace
celle qui attend, pour toujours analyser la plus récente. Un résumé part vers le backend
toutes les 5 secondes : une ligne par objet suivi, à son niveau de risque maximal.
"""
import asyncio
import io
import json
import logging
import threading
import time
from dataclasses import dataclass, field

import jwt
import numpy as np
from fastapi import WebSocket
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from . import metrics
from .analysis import LEVEL_RANK, Detection, analyze
from .config import settings
from .detector import Detector
from .tracking import AlertScheduler, IouTracker

log = logging.getLogger("ai-service.live")

AUTH_TIMEOUT_S = 5
IDLE_TIMEOUT_S = 30
MAX_FRAME_BYTES = 1024 * 1024
# Codes de fermeture de docs/api/websocket.md
CLOSE_NORMAL, CLOSE_BUSY, CLOSE_INTERNAL = 1000, 1013, 1011
CLOSE_BAD_TICKET, CLOSE_NO_TICKET, CLOSE_TOO_LARGE = 4401, 4408, 4413

# Seuils de « Image peu visible » (§ 5.5), mesurés sur une image réduite en niveaux de gris
DARK_BELOW = 35        # luminosité moyenne, de 0 à 255
FLAT_BELOW = 100       # variance du contraste local : image floue ou objectif masqué (net : > 1000)


class TicketRegistry:
    """Tickets déjà utilisés, gardés jusqu'à leur expiration : chacun ne sert qu'une fois."""

    def __init__(self):
        self._used: dict[str, float] = {}
        self._lock = threading.Lock()

    def check(self, token: str, secret: str) -> str | None:
        """Renvoie l'identifiant de la session, ou None si le ticket est refusé."""
        if not secret:
            log.error("STREAM_TICKET_SECRET absent : tout ticket est refusé")
            return None
        try:
            claims = jwt.decode(token, secret, algorithms=["HS256"], audience="stream",
                                options={"require": ["exp", "jti", "sub"]})
        except jwt.PyJWTError:
            return None
        now = time.time()
        with self._lock:
            self._used = {k: exp for k, exp in self._used.items() if exp > now}
            if claims["jti"] in self._used:
                return None
            self._used[claims["jti"]] = claims["exp"]
        return claims["sub"]


def visibility(image: Image.Image) -> str:
    gray = np.asarray(image.convert("L").resize((160, 120)), dtype=np.float32)
    if gray.mean() < DARK_BELOW:
        return "SOMBRE"
    lap = 4 * gray[1:-1, 1:-1] - gray[:-2, 1:-1] - gray[2:, 1:-1] - gray[1:-1, :-2] - gray[1:-1, 2:]
    return "FLOUE" if lap.var() < FLAT_BELOW else "BONNE"


@dataclass
class LiveSession:
    session_id: str
    started: float = field(default_factory=time.monotonic)
    tracker: IouTracker = field(default_factory=lambda: IouTracker(max_missed=8))
    scheduler: AlertScheduler = field(default_factory=AlertScheduler)
    best: dict[int, Detection] = field(default_factory=dict)
    new_alerts: list[dict] = field(default_factory=list)
    changed: bool = False
    frames: int = 0
    total_ms: float = 0.0
    size: tuple[int, int] = (0, 0)
    # L'analyse et les résumés tournent dans des threads différents
    state_lock: threading.Lock = field(default_factory=threading.Lock)
    send_lock: threading.Lock = field(default_factory=threading.Lock)

    def process(self, image: Image.Image, detector: Detector) -> dict:
        with self.state_lock:
            return self._process(image, detector)

    def _process(self, image: Image.Image, detector: Detector) -> dict:
        t = time.monotonic() - self.started
        started = time.perf_counter()
        dets = detector.detect(image, settings.conf_threshold, settings.iou_threshold, settings.max_detections,
                               settings.live_image_size)
        self.tracker.update(dets, t)
        for d in dets:
            d.time_ms = round(t * 1000)
        analyze(dets, *image.size)
        alert = self.scheduler.step(dets, t)
        elapsed = (time.perf_counter() - started) * 1000
        metrics.INFERENCE.labels("direct").observe(elapsed / 1000)
        quality = visibility(image)

        self.frames += 1
        self.total_ms += elapsed
        self.size = image.size
        for d in dets:
            old = self.best.get(d.track_id)
            if old is None or (LEVEL_RANK[d.risk_level], d.risk_score) > (LEVEL_RANK[old.risk_level], old.risk_score):
                self.best[d.track_id] = d
                self.changed = True
        if alert:
            self.new_alerts.append(alert)
            self.changed = True
        return {
            "modelVersion": settings.model_version,
            "imageWidth": image.size[0],
            "imageHeight": image.size[1],
            "inferenceMs": round(elapsed, 1),
            "visibility": quality,
            "detections": [d.to_dict() for d in dets],
            "alert": alert,
        }

    def report(self, final: bool) -> dict | None:
        """Résumé pour le backend, ou None si rien n'a changé depuis le précédent."""
        with self.state_lock:
            return self._report(final)

    def _report(self, final: bool) -> dict | None:
        if not (self.changed or final):
            return None
        alerts, self.new_alerts, self.changed = self.new_alerts, [], False
        return {
            "status": "TERMINEE" if final else "EN_COURS",
            "modelVersion": settings.model_version,
            "avgLatencyMs": round(self.total_ms / self.frames, 1) if self.frames else None,
            "imageWidth": self.size[0] or None,
            "imageHeight": self.size[1] or None,
            "detections": [d.to_dict() for d in self.best.values()],
            "alerts": alerts,
        }


class LiveService:
    def __init__(self, deliver):
        self.deliver = deliver          # envoi au backend, remplaçable dans les tests
        self.tickets = TicketRegistry()
        self.active = 0
        self._closing: set[asyncio.Task] = set()

    def _report_now(self, session: LiveSession, final: bool) -> None:
        """Un envoi à la fois : le résumé final part toujours après les autres."""
        with session.send_lock:
            payload = session.report(final)
            if payload is not None:
                self.deliver(session.session_id, payload)

    async def _send_report(self, session: LiveSession, final: bool) -> None:
        try:
            await run_in_threadpool(self._report_now, session, final)
        except Exception:
            log.warning("Résumé du direct %s non transmis au backend", session.session_id)

    async def drain(self) -> None:
        """À l'arrêt du service : attend les résumés finaux en cours d'envoi."""
        if self._closing:
            await asyncio.gather(*self._closing, return_exceptions=True)

    async def handle(self, ws: WebSocket, detector: Detector | None) -> None:
        await ws.accept()
        if detector is None:
            await ws.close(CLOSE_INTERNAL)
            return
        if self.active >= settings.max_live_streams:
            metrics.LIVE_REFUSED.inc()
            await ws.close(CLOSE_BUSY, "Trop d'analyses en direct en même temps.")
            return
        try:
            first = await asyncio.wait_for(ws.receive(), AUTH_TIMEOUT_S)
        except asyncio.TimeoutError:
            await ws.close(CLOSE_NO_TICKET)
            return
        session_id = None
        if first.get("text"):
            try:
                msg = json.loads(first["text"])
                if msg.get("type") == "auth" and isinstance(msg.get("ticket"), str):
                    session_id = self.tickets.check(msg["ticket"], settings.stream_ticket_secret)
            except (ValueError, AttributeError):
                pass
        if session_id is None:
            if first.get("type") != "websocket.disconnect":
                await ws.close(CLOSE_BAD_TICKET)
            return

        self.active += 1
        metrics.LIVE_STREAMS.set(self.active)
        session = LiveSession(session_id)
        log.info("Direct %s ouvert", session_id)
        try:
            await ws.send_json({"type": "ready", "modelVersion": settings.model_version})
            await self._stream(ws, session, detector)
        finally:
            self.active -= 1
            metrics.LIVE_STREAMS.set(self.active)
            # Tâche séparée : la fermeture de la connexion peut annuler celle-ci,
            # et sans résumé final la session resterait « EN_COURS » dans le backend.
            closing = asyncio.create_task(self._send_report(session, final=True))
            self._closing.add(closing)
            closing.add_done_callback(self._closing.discard)
            await asyncio.shield(closing)
            log.info("Direct %s fermé : %d image(s)", session_id, session.frames)

    async def _stream(self, ws: WebSocket, session: LiveSession, detector: Detector) -> None:
        waiting: list = [None]              # (description, octets, réception) de l'image en attente
        ready = asyncio.Event()

        async def analyze_frames():
            while True:
                await ready.wait()
                ready.clear()
                meta, data, received = waiting[0]
                waiting[0] = None
                try:
                    image = Image.open(io.BytesIO(data))
                    if image.format != "JPEG":
                        raise UnidentifiedImageError
                    image = image.convert("RGB")
                except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
                    metrics.LIVE_FRAMES.labels("illisible").inc()
                    await ws.send_json({"type": "error", "frameId": meta.get("frameId"), "code": "CORRUPTED_IMAGE",
                                        "message": "Image illisible."})
                    continue
                result = await run_in_threadpool(session.process, image, detector)
                await ws.send_json({"type": "result", "frameId": meta.get("frameId"),
                                    "capturedAt": meta.get("capturedAt")} | result)
                metrics.LIVE_FRAMES.labels("analysee").inc()
                metrics.LIVE_LATENCY.observe(time.perf_counter() - received)

        async def report_regularly():
            while True:
                await asyncio.sleep(settings.live_report_seconds)
                await self._send_report(session, final=False)

        tasks = [asyncio.create_task(analyze_frames()), asyncio.create_task(report_regularly())]
        meta = None
        try:
            while True:
                receive = asyncio.create_task(ws.receive())
                done, _ = await asyncio.wait([receive, tasks[0]], timeout=IDLE_TIMEOUT_S,
                                             return_when=asyncio.FIRST_COMPLETED)
                if tasks[0] in done:            # erreur pendant l'analyse
                    receive.cancel()
                    tasks[0].result()
                if not done:
                    receive.cancel()
                    await ws.close(CLOSE_NORMAL, "Aucune image reçue.")
                    return
                msg = receive.result()
                if msg["type"] == "websocket.disconnect":
                    return
                if msg.get("text") is not None:
                    try:
                        parsed = json.loads(msg["text"])
                        meta = parsed if isinstance(parsed, dict) and parsed.get("type") == "frame" else None
                    except ValueError:
                        meta = None
                elif msg.get("bytes") is not None:
                    if len(msg["bytes"]) > MAX_FRAME_BYTES:
                        await ws.close(CLOSE_TOO_LARGE, "Image trop volumineuse.")
                        return
                    if meta is not None:
                        if waiting[0] is not None:
                            metrics.LIVE_FRAMES.labels("remplacee").inc()
                        waiting[0] = (meta, msg["bytes"], time.perf_counter())
                        ready.set()
                        meta = None
        except Exception:
            log.exception("Erreur du direct %s", session.session_id)
            try:
                await ws.close(CLOSE_INTERNAL)
            except Exception:
                pass
        finally:
            for task in tasks:
                task.cancel()
