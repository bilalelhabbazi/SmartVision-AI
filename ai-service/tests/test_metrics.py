"""Mesures pour Prometheus : lues par HTTP, comme le fait Prometheus."""
import json
import time
import uuid

from prometheus_client.parser import text_string_to_metric_families

from app.config import settings
from tests.test_live import BUS, client, configured, jpeg, send_frame, ticket  # noqa: F401


def read(client):  # noqa: F811
    r = client.get("/metrics")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    return {(s.name, *sorted(s.labels.values())): s.value
            for family in text_string_to_metric_families(r.text) for s in family.samples}


def gain(before, after, *key):
    key = (key[0], *sorted(key[1:]))
    return after.get(key, 0) - before.get(key, 0)


def test_photo_et_erreurs(client):  # noqa: F811
    before = read(client)
    assert client.post("/detect", files={"file": ("x.jpg", BUS.read_bytes(), "image/jpeg")}).status_code == 200
    assert client.post("/detect", files={"file": ("x.jpg", b"texte", "image/jpeg")}).status_code == 415
    client.get("/health")
    client.get("/inconnue/" + str(uuid.uuid4()))
    client.get("/videos/" + str(uuid.uuid4()))
    after = read(client)
    assert gain(before, after, "smartvision_inference_seconds_count", "photo") == 1
    assert gain(before, after, "smartvision_http_seconds_count", "/detect", "200") == 1
    assert gain(before, after, "smartvision_http_seconds_count", "/detect", "415") == 1
    # Une adresse ne crée jamais sa propre série, et les contrôles automatiques ne sont pas comptés
    assert gain(before, after, "smartvision_http_seconds_count", "autre", "404") == 1
    assert gain(before, after, "smartvision_http_seconds_count", "/videos/{session_id}", "404") == 1
    assert not any("/health" in key or "/metrics" in key for key in after)
    assert after["smartvision_model_loaded", settings.model_version] == 1


def test_direct_images_analysees_et_remplacees(client, configured):  # noqa: F811
    before = read(client)
    session = str(uuid.uuid4())
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "auth", "ticket": ticket(session)}))
        ws.receive_json()
        assert read(client)["smartvision_live_streams",] == before["smartvision_live_streams",] + 1
        image = jpeg()
        for i in range(8):
            send_frame(ws, i, image)
        while ws.receive_json()["frameId"] != 7:
            pass
        send_frame(ws, 8, b"pas une image")
        assert ws.receive_json()["type"] == "error"
    end = time.monotonic() + 5
    while (after := read(client))["smartvision_live_streams",] and time.monotonic() < end:
        time.sleep(0.02)
    analysed = gain(before, after, "smartvision_live_frames_total", "analysee")
    replaced = gain(before, after, "smartvision_live_frames_total", "remplacee")
    assert analysed >= 1 and replaced >= 1 and analysed + replaced == 8
    assert gain(before, after, "smartvision_live_frames_total", "illisible") == 1
    assert gain(before, after, "smartvision_live_latency_seconds_count") == analysed
    assert gain(before, after, "smartvision_inference_seconds_count", "direct") == analysed
    assert after["smartvision_live_streams",] == before["smartvision_live_streams",]
    assert session not in client.get("/metrics").text


def test_video_en_echec(client):  # noqa: F811
    before = read(client)
    session = str(uuid.uuid4())
    broken = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200
    r = client.post("/videos", data={"sessionId": session}, files={"file": ("v.mp4", broken, "video/mp4")})
    assert r.status_code == 202
    end = time.monotonic() + 10
    # Une lecture pendant la fin de l'analyse peut voir l'échec et la vidéo encore en attente : attendre les deux
    while time.monotonic() < end:
        after = read(client)
        if gain(before, after, "smartvision_videos_total", "ECHEC") and not after["smartvision_videos_pending",]:
            break
        time.sleep(0.02)
    assert gain(before, after, "smartvision_videos_total", "ECHEC") == 1
    assert after["smartvision_videos_pending",] == 0
