"""Caméra en direct : vrai WebSocket, vrai modèle, backend simulé."""
import asyncio
import dataclasses
import io
import json
import time
import uuid
from pathlib import Path

import anyio
import jwt
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageFilter
from starlette.websockets import WebSocketDisconnect

import app.live as live_module
import app.main as main
from app.config import settings

SECRET = "secret-de-test-pour-les-tickets-0123456789"
BUS = Path(__file__).parent / "assets" / "bus.jpg"


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setattr(live_module, "settings",
                        dataclasses.replace(settings, stream_ticket_secret=SECRET, live_report_seconds=0.3))
    sent = []
    monkeypatch.setattr(main.live, "deliver", lambda sid, payload: sent.append((sid, payload)))
    return sent


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as c:
        yield c


def ticket(session_id=None, secret=SECRET, audience="stream", ttl=60):
    now = int(time.time())
    return jwt.encode({"sub": session_id or str(uuid.uuid4()), "jti": str(uuid.uuid4()), "aud": [audience],
                       "iat": now, "exp": now + ttl}, secret, algorithm="HS256")


def jpeg(image: Image.Image | None = None, quality=80) -> bytes:
    buf = io.BytesIO()
    (image or Image.open(BUS).convert("RGB").resize((480, 640))).save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def send_frame(ws, frame_id, data):
    ws.send_text(json.dumps({"type": "frame", "frameId": frame_id, "capturedAt": "2026-12-21T10:00:00Z"}))
    ws.send_bytes(data)


def wait_for_final(sent, timeout=5):
    """Le résumé final part après la fermeture : le client ne l'attend pas."""
    end = time.monotonic() + timeout
    while not any(p["status"] == "TERMINEE" for _, p in sent) and time.monotonic() < end:
        time.sleep(0.02)


def closed_with(client, code, first=None):
    with client.websocket_connect("/ws/detect") as ws:
        if first is not None:
            ws.send_text(first)
        with pytest.raises(WebSocketDisconnect) as err:
            ws.receive_text()
    assert err.value.code == code


def test_flux_complet_alertes_confirmees_et_resume(client, configured):
    sid = str(uuid.uuid4())
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "auth", "ticket": ticket(sid)}))
        assert ws.receive_json() == {"type": "ready", "modelVersion": settings.model_version}
        results = []
        for i in range(3):
            send_frame(ws, i, jpeg())
            results.append(ws.receive_json())
        time.sleep(0.5)
    wait_for_final(configured)
    first, second, third = results
    assert [r["frameId"] for r in results] == [0, 1, 2]
    assert first["type"] == "result" and first["capturedAt"] == "2026-12-21T10:00:00Z"
    assert (first["imageWidth"], first["imageHeight"]) == (480, 640)
    assert first["visibility"] == "BONNE"
    assert first["alert"] is None                              # confirmation sur deux images
    assert second["alert"]["message"] == "Bus, devant"
    assert third["alert"] is None or third["alert"]["message"] != "Bus, devant"  # pas de répétition
    bus = next(d for d in first["detections"] if d["class"] == "bus")
    assert bus["trackId"] == next(d for d in third["detections"] if d["class"] == "bus")["trackId"]

    final = [p for s, p in configured if p["status"] == "TERMINEE"]
    assert len(final) == 1 and all(s == sid for s, _ in configured)
    reported = [d for _, p in configured for d in p["detections"]]
    assert {d["class"] for d in reported} >= {"bus", "personne"}
    alerts = [a for _, p in configured for a in p["alerts"]]
    assert [a["message"] for a in alerts].count("Bus, devant") == 1    # chaque alerte envoyée une fois


def test_resume_final_envoye_meme_si_la_connexion_est_annulee(configured):
    sid = str(uuid.uuid4())

    class Socket:
        """Envoie le ticket, puis plus rien."""
        first = True

        async def accept(self): pass
        async def send_json(self, data): pass
        async def close(self, *args): pass

        async def receive(self):
            if self.first:
                self.first = False
                return {"type": "websocket.receive", "text": json.dumps({"type": "auth", "ticket": ticket(sid)})}
            await asyncio.sleep(60)

    async def scenario():
        with anyio.move_on_after(0.1):      # annule la tâche pendant le direct
            await main.live.handle(Socket(), object())
        await main.live.drain()

    asyncio.run(scenario())
    assert [(s, p["status"]) for s, p in configured] == [(sid, "TERMINEE")]
    assert main.live.active == 0


def test_ticket_refuse(client):
    closed_with(client, 4401, json.dumps({"type": "auth", "ticket": ticket(secret="autre-secret-autre-secret-0123456")}))
    closed_with(client, 4401, json.dumps({"type": "auth", "ticket": ticket(audience="api")}))
    closed_with(client, 4401, json.dumps({"type": "auth", "ticket": ticket(ttl=-30)}))
    closed_with(client, 4401, "pas du json")
    closed_with(client, 4401, json.dumps({"type": "frame"}))


def test_ticket_a_usage_unique(client):
    t = ticket()
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "auth", "ticket": t}))
        assert ws.receive_json()["type"] == "ready"
    closed_with(client, 4401, json.dumps({"type": "auth", "ticket": t}))


def test_sans_ticket_dans_les_5_secondes(client, monkeypatch):
    monkeypatch.setattr(live_module, "AUTH_TIMEOUT_S", 0.2)
    closed_with(client, 4408)


def test_image_trop_volumineuse(client):
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "auth", "ticket": ticket()}))
        ws.receive_json()
        send_frame(ws, 1, b"\xff\xd8" + bytes(1024 * 1024))
        with pytest.raises(WebSocketDisconnect) as err:
            ws.receive_json()
    assert err.value.code == 4413


def test_image_illisible_signalee_sans_couper(client):
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "auth", "ticket": ticket()}))
        ws.receive_json()
        send_frame(ws, 1, b"pas une image")
        assert ws.receive_json()["code"] == "CORRUPTED_IMAGE"
        send_frame(ws, 2, jpeg())
        assert ws.receive_json()["type"] == "result"


def test_trop_de_flux_simultanes(client, monkeypatch):
    monkeypatch.setattr(live_module, "settings", dataclasses.replace(live_module.settings, max_live_streams=1))
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "auth", "ticket": ticket()}))
        ws.receive_json()
        closed_with(client, 1013)


def test_image_peu_visible():
    bus = Image.open(BUS).convert("RGB")
    assert live_module.visibility(bus) == "BONNE"
    assert live_module.visibility(bus.point(lambda v: v // 10)) == "SOMBRE"
    assert live_module.visibility(bus.filter(ImageFilter.GaussianBlur(12))) == "FLOUE"
    assert live_module.visibility(Image.new("RGB", (640, 480), (90, 80, 70))) == "FLOUE"   # objectif masqué


def test_une_seule_image_en_attente(client):
    """Trois images envoyées d'un coup : la plus ancienne en attente est remplacée."""
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "auth", "ticket": ticket()}))
        ws.receive_json()
        data = jpeg()
        for i in range(4):
            send_frame(ws, i, data)
        got = [ws.receive_json()["frameId"]]
        while got[-1] != 3:
            got.append(ws.receive_json()["frameId"])
    assert got[0] == 0 and got[-1] == 3 and len(got) < 4


def test_le_direct_utilise_la_petite_image_et_les_photos_la_grande(client, monkeypatch):
    detector, sizes = main.app.state.detector, []
    real = detector.detect
    monkeypatch.setattr(detector, "detect", lambda *a: sizes.append(a[4] if len(a) > 4 else detector.size) or real(*a))
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "auth", "ticket": ticket()}))
        ws.receive_json()
        send_frame(ws, 1, jpeg())
        assert any(d["class"] == "bus" for d in ws.receive_json()["detections"])
    assert client.post("/detect", files={"file": ("x.jpg", jpeg(), "image/jpeg")}).status_code == 200
    assert sizes == [512, 640]
