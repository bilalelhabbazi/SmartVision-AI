"""Analyse d'une vidéo : échantillonnage, détection, suivi, alertes et résumé."""
import time
from collections import Counter
from typing import Callable

import cv2
from PIL import Image

from .analysis import LEVEL_RANK, Detection, analyze
from .detector import Detector
from .metrics import INFERENCE
from .tracking import AlertScheduler, IouTracker

MP4_BRANDS_OFFSET = 4
WEBM_MAGIC = b"\x1a\x45\xdf\xa3"


class VideoError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def sniff_video(head: bytes) -> str | None:
    """Type réel d'après les premiers octets : 'mp4', 'webm' ou None."""
    if len(head) >= 12 and head[MP4_BRANDS_OFFSET:MP4_BRANDS_OFFSET + 4] == b"ftyp":
        return "mp4"
    if head.startswith(WEBM_MAGIC):
        return "webm"
    return None


def analyze_video(path: str, detector: Detector, *, sample_fps: float, max_seconds: float,
                  conf: float, iou: float, max_det: int,
                  on_progress: Callable[[int], None] = lambda p: None) -> dict:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise VideoError(422, "CORRUPTED_VIDEO", "La vidéo est illisible ou endommagée.")
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if fps > 0 and frame_count > 0 and frame_count / fps > max_seconds + 0.5:
            raise VideoError(413, "VIDEO_TOO_LONG", f"Vidéo trop longue : {max_seconds:.0f} secondes au maximum.")

        tracker = IouTracker(max_missed=max(1, round(sample_fps)))   # oublier après ~1 s d'absence
        scheduler = AlertScheduler()
        best: dict[int, Detection] = {}                 # objet suivi -> moment le plus risqué
        seen: dict[int, list[int]] = {}                 # objet suivi -> [premier, dernier] temps (ms)
        alerts: list[dict] = []
        interval = 1.0 / sample_fps
        next_t, index, analyzed, total_ms = 0.0, -1, 0, 0.0
        width = height = 0
        last_progress = -1

        while cap.grab():
            index += 1
            t = index / fps if fps > 0 else cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if t > max_seconds + 0.5:
                raise VideoError(413, "VIDEO_TOO_LONG", f"Vidéo trop longue : {max_seconds:.0f} secondes au maximum.")
            if t + 1e-6 < next_t:
                continue
            while next_t <= t + 1e-6:
                next_t += interval
            ok, frame = cap.retrieve()
            if not ok:
                continue
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            width, height = image.size
            t_ms = round(t * 1000)

            started = time.perf_counter()
            dets = detector.detect(image, conf, iou, max_det)
            tracker.update(dets, t)
            for d in dets:
                d.frame_number, d.time_ms = index, t_ms
            analyze(dets, width, height)
            elapsed = time.perf_counter() - started
            INFERENCE.labels("video").observe(elapsed)
            total_ms += elapsed * 1000
            analyzed += 1

            alert = scheduler.step(dets, t)
            if alert:
                alerts.append(alert)
            for d in dets:
                previous = best.get(d.track_id)
                if previous is None or (LEVEL_RANK[d.risk_level], d.risk_score) > (
                        LEVEL_RANK[previous.risk_level], previous.risk_score):
                    best[d.track_id] = d
                seen.setdefault(d.track_id, [t_ms, t_ms])[1] = t_ms

            if frame_count > 0:
                progress = min(99, 100 * (index + 1) // frame_count)
                if progress != last_progress:
                    on_progress(progress)
                    last_progress = progress

        if analyzed == 0:
            raise VideoError(422, "CORRUPTED_VIDEO", "La vidéo est illisible ou endommagée.")
    finally:
        cap.release()

    objects = sorted(best.values(), key=lambda d: (LEVEL_RANK[d.risk_level], d.risk_score), reverse=True)
    duration_ms = round((index + 1) / fps * 1000) if fps > 0 else max((v[1] for v in seen.values()), default=0)
    return {
        "imageWidth": width,
        "imageHeight": height,
        "durationMs": duration_ms,
        "framesAnalyzed": analyzed,
        "avgLatencyMs": round(total_ms / analyzed, 1),
        "objectCounts": dict(Counter(d.cls for d in objects).most_common()),
        "detections": [d.to_dict() | {"firstSeenMs": seen[d.track_id][0], "lastSeenMs": seen[d.track_id][1]}
                       for d in objects],
        "alerts": alerts,
    }
