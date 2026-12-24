"""Inférence YOLO avec ONNX Runtime, sans PyTorch."""
import ast
import threading
from collections.abc import Collection
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import onnxruntime as ort
from PIL import Image

from .analysis import Detection
from .classes import MODEL_NAME_TO_CLASS

PAD_VALUE = 114


def letterbox(image: Image.Image, size: int) -> tuple[np.ndarray, float, float, float]:
    """Redimensionne sans déformer et complète en carré. Retourne le tenseur, l'échelle et le décalage."""
    w, h = image.size
    scale = min(size / w, size / h)
    new_w, new_h = round(w * scale), round(h * scale)
    resized = image.resize((new_w, new_h), Image.Resampling.BILINEAR)
    canvas = Image.new("RGB", (size, size), (PAD_VALUE,) * 3)
    pad_x, pad_y = (size - new_w) // 2, (size - new_h) // 2
    canvas.paste(resized, (pad_x, pad_y))
    tensor = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255.0
    return np.ascontiguousarray(tensor), scale, pad_x, pad_y


def nms(boxes: np.ndarray, scores: np.ndarray, iou_threshold: float) -> list[int]:
    """Suppression des non-maxima. `boxes` : x1, y1, x2, y2."""
    order = scores.argsort()[::-1]
    areas = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    keep: list[int] = []
    while order.size:
        i = order[0]
        keep.append(int(i))
        rest = order[1:]
        xx1 = np.maximum(boxes[i, 0], boxes[rest, 0])
        yy1 = np.maximum(boxes[i, 1], boxes[rest, 1])
        xx2 = np.minimum(boxes[i, 2], boxes[rest, 2])
        yy2 = np.minimum(boxes[i, 3], boxes[rest, 3])
        inter = np.clip(xx2 - xx1, 0, None) * np.clip(yy2 - yy1, 0, None)
        iou = inter / (areas[i] + areas[rest] - inter + 1e-9)
        order = rest[iou <= iou_threshold]
    return keep


def decode(output: np.ndarray, class_ids: np.ndarray, class_names: list[str],
           conf_threshold: float, iou_threshold: float, max_detections: int,
           scale: float, pad_x: float, pad_y: float, width: int, height: int) -> list[Detection]:
    """Transforme la sortie brute (1, 4 + classes, N) en détections dans l'image d'origine.

    `class_ids` : colonnes de classes retenues ; `class_names` : nom du projet pour chacune.
    """
    preds = output[0].T                              # (N, 4 + classes)
    scores_all = preds[:, 4:][:, class_ids]
    best = scores_all.argmax(axis=1)
    scores = scores_all[np.arange(len(best)), best]
    mask = scores >= conf_threshold
    if not mask.any():
        return []
    xywh, scores, best = preds[mask, :4], scores[mask], best[mask]
    boxes = np.empty_like(xywh)
    boxes[:, 0] = xywh[:, 0] - xywh[:, 2] / 2
    boxes[:, 1] = xywh[:, 1] - xywh[:, 3] / 2
    boxes[:, 2] = xywh[:, 0] + xywh[:, 2] / 2
    boxes[:, 3] = xywh[:, 1] + xywh[:, 3] / 2
    # NMS par classe : décaler les boîtes de chaque classe pour qu'elles ne se chevauchent pas
    offset = best[:, None] * 10_000.0
    keep = nms(boxes + offset, scores, iou_threshold)[:max_detections]

    detections = []
    for i in keep:
        x1 = float(np.clip((boxes[i, 0] - pad_x) / scale, 0, width))
        y1 = float(np.clip((boxes[i, 1] - pad_y) / scale, 0, height))
        x2 = float(np.clip((boxes[i, 2] - pad_x) / scale, 0, width))
        y2 = float(np.clip((boxes[i, 3] - pad_y) / scale, 0, height))
        if x2 - x1 < 1 or y2 - y1 < 1:
            continue
        detections.append(Detection(class_names[best[i]], float(scores[i]), (x1, y1, x2, y2)))
    return detections


class Detector:
    def __init__(self, model_path: str, threads: int, ignored: Collection[str] = ()):
        """`ignored` : classes du modèle à ne pas renvoyer."""
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(model_path, options, providers=["CPUExecutionProvider"])
        model_input = self.session.get_inputs()[0]
        self.input_name = model_input.name
        self.size = int(model_input.shape[2])
        names = ast.literal_eval(self.session.get_modelmeta().custom_metadata_map["names"])
        kept = [(i, MODEL_NAME_TO_CLASS[n]) for i, n in sorted(names.items()) if n in MODEL_NAME_TO_CLASS]
        if not kept:
            raise ValueError("Le modèle ne contient aucune classe d'obstacle connue")
        self.class_ids = np.array([i for i, _ in kept])
        self.class_names = [c for _, c in kept]
        self.ignored = frozenset(ignored)
        self._lock = threading.Lock()   # une inférence à la fois : protège CPU et mémoire

    def detect(self, image: Image.Image, conf: float, iou: float, max_det: int) -> list[Detection]:
        width, height = image.size
        tensor, scale, pad_x, pad_y = letterbox(image, self.size)
        with self._lock:
            output = self.session.run(None, {self.input_name: tensor})[0]
        found = decode(output, self.class_ids, self.class_names, conf, iou, max_det,
                       scale, pad_x, pad_y, width, height)
        # Filtrer à la fin : une chaise ignorée ne doit pas devenir un « poteau » peu sûr
        return [d for d in found if d.cls not in self.ignored]


class DualDetector:
    """Deux modèles en même temps : le second n'apporte que les classes inconnues du premier."""

    def __init__(self, base: Detector, extra: Detector):
        self.base, self.extra = base, extra
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="modele-2")

    def detect(self, image: Image.Image, conf: float, iou: float, max_det: int) -> list[Detection]:
        image.load()        # décodage terminé avant de partager l'image entre les deux fils
        extra = self._pool.submit(self.extra.detect, image, conf, iou, max_det)
        found = self.base.detect(image, conf, iou, max_det) + extra.result()
        return sorted(found, key=lambda d: d.confidence, reverse=True)[:max_det]


def load_detector(model_path: str, extra_model_path: str, threads: int) -> "Detector | DualDetector":
    base = Detector(model_path, threads)
    if not extra_model_path:
        return base
    return DualDetector(base, Detector(extra_model_path, threads, ignored=base.class_names))
