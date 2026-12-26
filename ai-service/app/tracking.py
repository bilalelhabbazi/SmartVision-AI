"""Suivi d'objets d'une image à l'autre et règles d'alerte dans le temps (§ 5.2 et 5.4).

Le suivi associe les boîtes par recouvrement (IoU), classe par classe. C'est une
version simplifiée de ByteTrack, sans prédiction de mouvement : elle suffit à 5 images
par seconde pour des piétons, et reste facile à tester.
"""
from collections import deque
from dataclasses import dataclass, field

from .analysis import LEVEL_RANK, Detection, alert_for

APPROACH_GROWTH = 1.20      # surface en hausse de plus de 20 %…
APPROACH_WINDOW_S = 1.0     # …en une seconde
APPROACH_MIN_SPAN_S = 0.5   # recul minimal pour juger


def iou(a: tuple, b: tuple) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


@dataclass
class Track:
    id: int
    cls: str
    bbox: tuple
    consecutive: int = 1
    missed: int = 0
    history: deque = field(default_factory=lambda: deque(maxlen=64))   # (temps, surface)


class IouTracker:
    def __init__(self, iou_threshold: float = 0.3, max_missed: int = 5):
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed    # images manquées avant d'oublier un objet
        self.tracks: list[Track] = []
        self._next_id = 1

    def update(self, detections: list[Detection], t: float) -> list[Detection]:
        """Associe les détections aux objets suivis ; renseigne track_id,
        consecutive_frames et approaching."""
        pairs = sorted(
            ((iou(tr.bbox, d.bbox), ti, di)
             for ti, tr in enumerate(self.tracks)
             for di, d in enumerate(detections) if tr.cls == d.cls),
            reverse=True)
        used_t, used_d = set(), set()
        for score, ti, di in pairs:
            if score < self.iou_threshold:
                break
            if ti in used_t or di in used_d:
                continue
            used_t.add(ti)
            used_d.add(di)
            tr, d = self.tracks[ti], detections[di]
            tr.consecutive = tr.consecutive + 1 if tr.missed == 0 else 1
            tr.missed = 0
            tr.bbox = d.bbox
            self._attach(tr, d, t)

        for ti, tr in enumerate(self.tracks):
            if ti not in used_t:
                tr.missed += 1
        for di, d in enumerate(detections):
            if di not in used_d:
                tr = Track(self._next_id, d.cls, d.bbox)
                self._next_id += 1
                self.tracks.append(tr)
                self._attach(tr, d, t)
        self.tracks = [tr for tr in self.tracks if tr.missed <= self.max_missed]
        return detections

    @staticmethod
    def _attach(tr: Track, d: Detection, t: float) -> None:
        tr.history.append((t, d.area))
        d.track_id = tr.id
        d.consecutive_frames = tr.consecutive
        past = [(pt, pa) for pt, pa in tr.history if t - APPROACH_WINDOW_S <= pt <= t - APPROACH_MIN_SPAN_S]
        d.approaching = bool(past) and past[0][1] > 0 and d.area / past[0][1] > APPROACH_GROWTH


class AlertScheduler:
    """Décide, image après image, quelle alerte prononcer (§ 5.4).

    La mémoire porte sur le message (classe et zone), pas sur l'objet : dans une rue chargée,
    le suivi perd et retrouve sans cesse les mêmes objets sous de nouveaux identifiants.
    """

    def __init__(self, confirm_frames: int = 2, repeat_after_s: float = 10.0,
                 repeat_urgent_s: float = 5.0, min_gap_s: float = 1.5):
        self.confirm_frames = confirm_frames
        self.repeat_after_s = repeat_after_s
        self.repeat_urgent_s = repeat_urgent_s      # danger élevé qui s'approche encore
        self.min_gap_s = min_gap_s                  # durée d'une phrase : laisser finir la précédente
        self._last: dict[tuple[str, str], tuple[float, int]] = {}   # (classe, zone) -> (temps, rang du niveau)
        self._seen: dict[tuple[str, str], float] = {}               # (classe, zone) -> dernière confirmation
        self._spoken: tuple[float, int, tuple[str, str]] | None = None      # dernière alerte : temps, rang, clé

    def step(self, detections: list[Detection], t: float) -> dict | None:
        """`detections` : analysées et triées par risque décroissant."""
        ready: list[Detection] = []
        for d in detections:
            rank = LEVEL_RANK[d.risk_level]
            if rank < LEVEL_RANK["MOYEN"] or (ready and rank < LEVEL_RANK[ready[0].risk_level]):
                break
            if self._confirmed(d, t) and self._due(d, rank, t):
                ready.append(d)
        if not ready:
            return None
        rank = LEVEL_RANK[ready[0].risk_level]
        if self._spoken and t - self._spoken[0] < self.min_gap_s:
            if rank <= self._spoken[1]:
                return None
            self._last.pop(self._spoken[2], None)       # phrase coupée par une plus grave : à redire
        # À niveau égal, d'abord ce qui n'a pas encore été dit, ou l'a été il y a le plus longtemps
        top = min(ready, key=lambda d: self._last.get((d.cls, d.zone), (float("-inf"), 0))[0])
        key = (top.cls, top.zone)
        self._last[key] = (t, rank)
        self._spoken = (t, rank, key)
        return alert_for(top, detections)

    def _confirmed(self, d: Detection, t: float) -> bool:
        """Vu sur deux images de suite, à l'instant ou pendant la phrase précédente."""
        key = (d.cls, d.zone)
        if d.consecutive_frames >= self.confirm_frames:
            self._seen[key] = t
        return t - self._seen.get(key, float("-inf")) <= self.min_gap_s

    def _due(self, d: Detection, rank: int, t: float) -> bool:
        last = self._last.get((d.cls, d.zone))
        urgent = d.approaching and d.risk_level == "ELEVE"
        wait = self.repeat_urgent_s if urgent else self.repeat_after_s
        return last is None or t - last[0] >= wait or rank > last[1]
