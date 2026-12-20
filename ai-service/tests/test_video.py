"""Vidéos : vraie vidéo générée à partir d'une photo, avec un zoom qui simule une approche."""
import io
import time
import uuid
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.main as main
from app.analysis import LEVEL_RANK
from app.config import settings
from app.detector import Detector
from app.video import VideoError, analyze_video, sniff_video

BUS = Path(__file__).parent / "assets" / "bus.jpg"
OUT_W, OUT_H, FPS = 540, 720, 10


def make_video(path: Path, seconds: float, zoom_to: float = 0.55) -> Path:
    """Zoom progressif sur le centre de la photo : les objets grossissent comme si l'on avançait."""
    src = cv2.cvtColor(np.asarray(Image.open(BUS).convert("RGB")), cv2.COLOR_RGB2BGR)
    h, w = src.shape[:2]
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (OUT_W, OUT_H))
    n = round(seconds * FPS)
    for i in range(n):
        f = 1 - (1 - zoom_to) * i / max(1, n - 1)
        cw, ch = int(w * f), int(h * f)
        x0, y0 = (w - cw) // 2, (h - ch) // 2
        writer.write(cv2.resize(src[y0:y0 + ch, x0:x0 + cw], (OUT_W, OUT_H)))
    writer.release()
    return path


@pytest.fixture(scope="module")
def video(tmp_path_factory) -> Path:
    return make_video(tmp_path_factory.mktemp("v") / "approche.mp4", 4)


@pytest.fixture(scope="module")
def detector() -> Detector:
    return Detector(settings.model_path, 2)


def run(path, detector, **kw):
    args = dict(sample_fps=5, max_seconds=120, conf=0.25, iou=0.45, max_det=100) | kw
    return analyze_video(str(path), detector, **args)


def test_sniff_video():
    assert sniff_video(b"\x00\x00\x00\x18ftypmp42") == "mp4"
    assert sniff_video(b"\x1a\x45\xdf\xa3\x01\x00") == "webm"
    assert sniff_video(b"GIF89a.........") is None


def test_echantillonnage_et_resume(video, detector):
    r = run(video, detector)
    assert r["framesAnalyzed"] == 20                       # 4 s à 5 images par seconde
    assert abs(r["durationMs"] - 4000) <= 100
    assert (r["imageWidth"], r["imageHeight"]) == (OUT_W, OUT_H)
    assert r["objectCounts"].get("bus") == 1               # un seul bus suivi du début à la fin
    assert r["objectCounts"].get("personne", 0) >= 2
    bus = next(d for d in r["detections"] if d["class"] == "bus")
    assert bus["riskLevel"] == "ELEVE"
    assert bus["firstSeenMs"] < 500 and bus["lastSeenMs"] > 3500
    levels = [(LEVEL_RANK[d["riskLevel"]], d["riskScore"]) for d in r["detections"]]
    assert levels == sorted(levels, reverse=True)


def test_regles_d_alerte_respectees(video, detector):
    alerts = run(video, detector)["alerts"]
    assert alerts, "aucune alerte"
    assert alerts[0]["timeMs"] >= 200                      # confirmation sur deux images
    by_track: dict[int, list[dict]] = {}
    for a in alerts:
        by_track.setdefault(a["trackId"], []).append(a)
    for track_alerts in by_track.values():
        for prev, nxt in zip(track_alerts, track_alerts[1:]):
            assert (nxt["timeMs"] - prev["timeMs"] >= 5000
                    or LEVEL_RANK[nxt["level"]] > LEVEL_RANK[prev["level"]])


def test_video_trop_longue(video, detector):
    with pytest.raises(VideoError) as err:
        run(video, detector, max_seconds=1)
    assert err.value.code == "VIDEO_TOO_LONG"


def test_video_illisible(tmp_path, detector):
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 2000)
    with pytest.raises(VideoError) as err:
        run(bad, detector)
    assert err.value.code == "CORRUPTED_VIDEO"


# --- API ---------------------------------------------------------------------

@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as c:
        yield c


def submit(client, content, session_id=None, mime="video/mp4"):
    sid = session_id or str(uuid.uuid4())
    r = client.post("/videos", data={"sessionId": sid}, files={"file": ("v.mp4", content, mime)})
    return sid, r


def wait_done(client, sid, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = client.get(f"/videos/{sid}").json()
        if job["status"] in {"TERMINEE", "ECHEC"}:
            return job
        time.sleep(0.2)
    raise AssertionError("analyse vidéo trop longue")


def test_api_video_de_bout_en_bout(client, video, monkeypatch):
    delivered = []
    monkeypatch.setattr(main, "deliver_results", lambda sid, payload: delivered.append((sid, payload)))
    sid, r = submit(client, video.read_bytes())
    assert r.status_code == 202 and r.json() == {"sessionId": sid, "status": "EN_ATTENTE"}
    job = wait_done(client, sid)
    assert job["status"] == "TERMINEE" and job["progress"] == 100
    assert job["objectCounts"]["bus"] == 1 and job["alerts"]
    assert job["modelVersion"] == settings.model_version
    assert len(delivered) == 1 and delivered[0][0] == sid and delivered[0][1]["status"] == "TERMINEE"

    _, again = submit(client, video.read_bytes(), session_id=sid)
    assert again.status_code == 409


def test_api_video_illisible_donne_echec(client, monkeypatch):
    monkeypatch.setattr(main, "deliver_results", lambda sid, payload: None)
    sid, r = submit(client, b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 2000)
    assert r.status_code == 202
    job = wait_done(client, sid)
    assert job["status"] == "ECHEC" and job["error"]["code"] == "CORRUPTED_VIDEO"


def test_api_type_reel_verifie(client):
    buf = io.BytesIO()
    Image.open(BUS).save(buf, "JPEG")
    _, r = submit(client, buf.getvalue())
    assert r.status_code == 415 and r.json()["code"] == "UNSUPPORTED_MEDIA"


def test_api_fichier_vide_et_session_invalide(client):
    _, r = submit(client, b"")
    assert r.status_code == 422 and r.json()["code"] == "EMPTY_FILE"
    _, r = submit(client, b"x", session_id="pas-un-uuid")
    assert r.status_code == 422 and r.json()["code"] == "INVALID_REQUEST"


def test_api_session_inconnue(client):
    r = client.get(f"/videos/{uuid.uuid4()}")
    assert r.status_code == 404 and r.json()["code"] == "NOT_FOUND"
