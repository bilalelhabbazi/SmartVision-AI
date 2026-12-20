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
    model_version: str = os.environ.get("MODEL_VERSION", "yolo11n-coco-pretrained")
    conf_threshold: float = _float("CONF_THRESHOLD", 0.25)
    iou_threshold: float = _float("IOU_THRESHOLD", 0.45)
    max_detections: int = _int("MAX_DETECTIONS", 100)
    max_upload_bytes: int = _int("MAX_UPLOAD_MB", 10) * 1024 * 1024
    max_image_pixels: int = _int("MAX_IMAGE_MEGAPIXELS", 40) * 1_000_000
    ort_threads: int = _int("ORT_THREADS", 4)


settings = Settings()
