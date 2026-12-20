"""Zones, score de risque et choix de l'alerte (cahier des charges, § 5.2 à 5.4)."""
from dataclasses import dataclass

from .classes import CLASS_WEIGHTS, LABELS

# Coefficients du score : 0,4 × C + 0,3 × T + 0,2 × Z + 0,1 × S
W_CLASS, W_SIZE, W_ZONE, W_PERSISTENCE = 0.4, 0.3, 0.2, 0.1
SIZE_REFERENCE = 0.25        # une boîte de 25 % de l'image donne T = 1
ZONE_FACTOR = {"GAUCHE": 0.4, "CENTRE": 1.0, "DROITE": 0.4}
FRAMES_FOR_FULL_PERSISTENCE = 3
MEDIUM_FROM, HIGH_ABOVE = 0.40, 0.70

POSITION_WORDS = {"GAUCHE": "à gauche", "CENTRE": "devant", "DROITE": "à droite"}
LEVELS = ["FAIBLE", "MOYEN", "ELEVE"]
LEVEL_RANK = {level: i for i, level in enumerate(LEVELS)}


@dataclass
class Detection:
    cls: str
    confidence: float
    bbox: tuple[float, float, float, float]   # x_min, y_min, x_max, y_max
    zone: str = ""
    risk_score: float = 0.0
    risk_level: str = "FAIBLE"
    track_id: int | None = None
    frame_number: int | None = None
    time_ms: int | None = None
    consecutive_frames: int = 1     # images consécutives où l'objet suivi est vu
    approaching: bool = False       # surface en hausse de plus de 20 % en une seconde

    @property
    def area(self) -> float:
        x1, y1, x2, y2 = self.bbox
        return max(0.0, x2 - x1) * max(0.0, y2 - y1)

    def to_dict(self) -> dict:
        data = {
            "trackId": self.track_id,
            "frameNumber": self.frame_number,
            "class": self.cls,
            "confidence": round(self.confidence, 3),
            "bbox": [round(v, 1) for v in self.bbox],
            "zone": self.zone,
            "riskScore": round(self.risk_score, 2),
            "riskLevel": self.risk_level,
        }
        if self.time_ms is not None:
            data["timeMs"] = self.time_ms
        return data


def zone_of(bbox: tuple[float, float, float, float], image_width: float) -> str:
    """Zone selon le centre horizontal de la boîte."""
    xc = (bbox[0] + bbox[2]) / 2
    if xc < image_width / 3:
        return "GAUCHE"
    if xc <= 2 * image_width / 3:
        return "CENTRE"
    return "DROITE"


def risk_score(cls: str, area_ratio: float, zone: str, consecutive_frames: int) -> float:
    c = CLASS_WEIGHTS[cls]
    t = min(1.0, area_ratio / SIZE_REFERENCE)
    z = ZONE_FACTOR[zone]
    s = min(1.0, consecutive_frames / FRAMES_FOR_FULL_PERSISTENCE)
    return W_CLASS * c + W_SIZE * t + W_ZONE * z + W_PERSISTENCE * s


def risk_level(score: float) -> str:
    if score > HIGH_ABOVE:
        return "ELEVE"
    if score >= MEDIUM_FROM:
        return "MOYEN"
    return "FAIBLE"


def analyze(detections: list[Detection], width: int, height: int) -> list[Detection]:
    """Complète zone, score et niveau, puis trie par risque décroissant.

    Un objet qui s'approche monte d'un niveau (§ 5.3, « Approche »).
    """
    image_area = float(width * height)
    for d in detections:
        d.zone = zone_of(d.bbox, width)
        d.risk_score = risk_score(d.cls, d.area / image_area, d.zone, d.consecutive_frames)
        d.risk_level = risk_level(d.risk_score)
        if d.approaching:
            d.risk_level = LEVELS[min(LEVEL_RANK[d.risk_level] + 1, len(LEVELS) - 1)]
    detections.sort(key=lambda d: (LEVEL_RANK[d.risk_level], d.risk_score), reverse=True)
    return detections


def alert_for(top: Detection, detections: list[Detection]) -> dict:
    """Message pour `top`. Plusieurs objets de la même classe et du même niveau minimal
    dans la même zone donnent un seul message."""
    same = [d for d in detections
            if d.cls == top.cls and d.zone == top.zone and LEVEL_RANK[d.risk_level] >= LEVEL_RANK["MOYEN"]]
    singular, plural = LABELS[top.cls]
    label = f"Plusieurs {plural.lower()}" if len(same) > 1 else singular
    alert = {
        "trackId": top.track_id,
        "message": f"{label}, {POSITION_WORDS[top.zone]}",
        "level": top.risk_level,
    }
    if top.time_ms is not None:
        alert["timeMs"] = top.time_ms
    return alert


def choose_alert(detections: list[Detection]) -> dict | None:
    """Alerte de l'objet le plus à risque, à partir du niveau moyen (`detections` déjà triées)."""
    for d in detections:
        if LEVEL_RANK[d.risk_level] >= LEVEL_RANK["MOYEN"]:
            return alert_for(d, detections)
        break
    return None
