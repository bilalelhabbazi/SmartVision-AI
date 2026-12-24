"""Réglages du service, lus dans les variables d'environnement."""
import os
from dataclasses import dataclass


def _float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    model_path: str = os.environ.get("MODEL_PATH", "/models/model.onnx")
    # Second modèle, pour les classes que le premier ne connaît pas (désactivé si vide)
    extra_model_path: str = os.environ.get("EXTRA_MODEL_PATH", "/models/smartvision-v1.onnx")
    model_version: str = os.environ.get("MODEL_VERSION", "yolo11n-coco+smartvision-v1")
    conf_threshold: float = _float("CONF_THRESHOLD", 0.25)
    iou_threshold: float = _float("IOU_THRESHOLD", 0.45)
    max_detections: int = _int("MAX_DETECTIONS", 100)
    max_upload_bytes: int = _int("MAX_UPLOAD_MB", 10) * 1024 * 1024
    max_image_pixels: int = _int("MAX_IMAGE_MEGAPIXELS", 40) * 1_000_000
    ort_threads: int = _int("ORT_THREADS", 2)       # par modèle ; mesuré : 2 est plus rapide que 4 avec deux modèles
    # Vidéos
    max_video_bytes: int = _int("MAX_VIDEO_MB", 100) * 1024 * 1024
    max_video_seconds: float = _float("MAX_VIDEO_SECONDS", 120)
    video_sample_fps: float = _float("VIDEO_SAMPLE_FPS", 5)
    max_pending_videos: int = _int("MAX_PENDING_VIDEOS", 3)
    # Envoi des résultats au backend (désactivé si vide)
    backend_url: str = os.environ.get("BACKEND_URL", "").rstrip("/")
    internal_api_key: str = os.environ.get("INTERNAL_API_KEY", "")
    # Caméra en direct
    stream_ticket_secret: str = os.environ.get("STREAM_TICKET_SECRET", "")
    max_live_streams: int = _int("MAX_LIVE_STREAMS", 2)
    live_report_seconds: float = _float("LIVE_REPORT_SECONDS", 5)


settings = Settings()
