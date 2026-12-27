"""Mesures lues par Prometheus sur GET /metrics. Aucune donnée personnelle : ni session, ni image."""
from prometheus_client import Counter, Gauge, Histogram

INFERENCE = Histogram(
    "smartvision_inference_seconds", "Durée d'analyse d'une image par le modèle", ["source"],
    buckets=(.05, .1, .15, .2, .25, .3, .4, .5, .75, 1, 2, 5))
HTTP = Histogram(
    "smartvision_http_seconds", "Durée des requêtes HTTP", ["route", "status"],
    buckets=(.1, .25, .5, 1, 2, 3, 5, 10, 30, 60))
MODEL_LOADED = Gauge("smartvision_model_loaded", "1 si le modèle est chargé, sinon 0", ["version"])

LIVE_STREAMS = Gauge("smartvision_live_streams", "Directs ouverts")
LIVE_FRAMES = Counter("smartvision_live_frames", "Images reçues en direct, selon leur sort", ["outcome"])
LIVE_LATENCY = Histogram(
    "smartvision_live_latency_seconds", "Direct : de la réception d'une image à l'envoi du résultat, attente comprise",
    buckets=(.1, .15, .2, .25, .3, .4, .5, .75, 1, 1.5, 2, 5))
LIVE_REFUSED = Counter("smartvision_live_refused", "Directs refusés : nombre maximal atteint")

VIDEOS = Counter("smartvision_videos", "Vidéos terminées", ["status"])
VIDEOS_PENDING = Gauge("smartvision_videos_pending", "Vidéos en attente ou en cours")

# Séries présentes à zéro dès le démarrage : Prometheus voit ainsi la première erreur
for source in ("photo", "video", "direct"):
    INFERENCE.labels(source)
for outcome in ("analysee", "remplacee", "illisible"):
    LIVE_FRAMES.labels(outcome)
for status in ("TERMINEE", "ECHEC"):
    VIDEOS.labels(status)
