"""Tests de bout en bout avec le vrai modèle et une vraie photo."""
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import settings
from app.main import app

BUS = Path(__file__).parent / "assets" / "bus.jpg"
LEVELS = {"FAIBLE", "MOYEN", "ELEVE"}
ZONES = {"GAUCHE", "CENTRE", "DROITE"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def post(client, content: bytes, name="photo.jpg", mime="image/jpeg"):
    return client.post("/detect", files={"file": (name, content, mime)})


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "modelVersion": settings.model_version}


def test_detection_sur_une_vraie_photo(client):
    r = post(client, BUS.read_bytes())
    assert r.status_code == 200
    body = r.json()
    w, h = body["imageWidth"], body["imageHeight"]
    assert (w, h) == Image.open(BUS).size
    classes = [d["class"] for d in body["detections"]]
    assert "bus" in classes and classes.count("personne") >= 3
    for d in body["detections"]:
        x1, y1, x2, y2 = d["bbox"]
        assert 0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h
        assert 0.25 <= d["confidence"] <= 1
        assert d["zone"] in ZONES and d["riskLevel"] in LEVELS
        assert 0 <= d["riskScore"] <= 1
    scores = [d["riskScore"] for d in body["detections"]]
    assert scores == sorted(scores, reverse=True)
    assert body["alert"]["level"] in {"MOYEN", "ELEVE"}
    assert body["alert"]["message"].startswith("Bus")


def test_png_accepte(client):
    buf = io.BytesIO()
    Image.open(BUS).save(buf, "PNG")
    r = post(client, buf.getvalue(), "photo.png", "image/png")
    assert r.status_code == 200 and r.json()["detections"]


def test_orientation_exif_appliquee(client):
    """Photo de téléphone tenue verticalement : pixels couchés + EXIF Orientation = 6."""
    image = Image.open(BUS).rotate(90, expand=True)   # couchée
    exif = Image.Exif()
    exif[0x0112] = 6
    buf = io.BytesIO()
    image.save(buf, "JPEG", exif=exif)
    r = post(client, buf.getvalue())
    w, h = Image.open(BUS).size
    assert (r.json()["imageWidth"], r.json()["imageHeight"]) == (w, h)


def test_le_type_reel_est_verifie(client):
    r = post(client, b"ceci n'est pas une image", "photo.jpg", "image/jpeg")
    assert r.status_code == 415 and r.json()["code"] == "UNSUPPORTED_MEDIA"


def test_format_image_non_accepte(client):
    buf = io.BytesIO()
    Image.new("RGB", (64, 64)).save(buf, "GIF")
    r = post(client, buf.getvalue(), "anim.gif", "image/gif")
    assert r.status_code == 415


def test_fichier_vide(client):
    r = post(client, b"")
    assert r.status_code == 422 and r.json()["code"] == "EMPTY_FILE"


def test_image_tronquee(client):
    r = post(client, BUS.read_bytes()[:5000])
    assert r.status_code == 422 and r.json()["code"] == "CORRUPTED_IMAGE"


def test_fichier_trop_volumineux(client):
    r = post(client, b"\xff\xd8" + b"0" * settings.max_upload_bytes)
    assert r.status_code == 413 and r.json()["code"] == "FILE_TOO_LARGE"


def test_champ_file_absent(client):
    r = client.post("/detect")
    assert r.status_code == 422
    assert set(r.json()) == {"code", "message"}
