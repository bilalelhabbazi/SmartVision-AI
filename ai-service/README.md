# ai-service

Service FastAPI qui détecte les obstacles sur une image ou une vidéo, calcule leur zone
et leur risque, et choisit les alertes vocales. Contrat :
[`docs/api/ai-service.openapi.yaml`](../docs/api/ai-service.openapi.yaml).

## Fonctionnement

| Étape | Fichier |
|---|---|
| Lecture et contrôle des fichiers, API | `app/main.py` |
| Inférence YOLO avec ONNX Runtime, sans PyTorch | `app/detector.py` |
| Classes du projet et correspondance avec le modèle | `app/classes.py` |
| Zone, score de risque, niveau, message (cahier des charges, § 5) | `app/analysis.py` |
| Suivi d'objets et règles d'alerte dans le temps | `app/tracking.py` |
| Analyse d'une vidéo | `app/video.py` |
| Caméra en direct (WebSocket `/ws/detect`) | `app/live.py` |

## Classes

Le modèle actuel est **YOLO11n préentraîné sur COCO**. Il reconnaît 14 des 23 classes
du projet : véhicules, vélo, personne, chien, banc, chaise, table, valise, plante,
borne d'incendie et horodateur. Escalier, poteau, bordure de trottoir, porte et les
autres arriveront avec le modèle réentraîné. Liste complète : [`docs/classes.md`](../docs/classes.md).

## Vidéos

`POST /videos` accepte une vidéo MP4 ou WebM (100 Mo et 2 minutes au maximum) et répond
aussitôt. L'analyse se fait en arrière-plan, une vidéo à la fois :

1. 5 images par seconde sont analysées.
2. Chaque objet est suivi d'une image à l'autre (suivi par recouvrement, version
   simplifiée de ByteTrack). Un objet qui grossit de plus de 20 % en une seconde
   « s'approche » et monte d'un niveau de risque.
3. Les règles d'alerte du § 5.4 sont appliquées : confirmation sur deux images, pas de
   répétition avant 5 secondes sauf aggravation, un seul message pour un groupe.
4. Le résultat donne, pour chaque objet suivi, son moment le plus risqué, et la liste
   chronologique des alertes.

`GET /videos/{sessionId}` donne la progression puis le résultat. Si `BACKEND_URL` est
renseigné, le résultat est aussi envoyé au backend (`POST /internal/sessions/{id}/results`).

## Caméra en direct

`/ws/detect` reçoit les images de la caméra du téléphone, une à la fois, avec le même suivi
et les mêmes règles d'alerte que les vidéos. Il vérifie aussi si l'image est trop sombre ou
floue. Protocole, codes d'erreur et reprise : [`docs/api/websocket.md`](../docs/api/websocket.md).

## Commandes

Depuis la racine du dépôt :

| Besoin | Commande |
|---|---|
| Lancer le service | `docker compose up -d --wait ai-service` |
| Tester dans le navigateur | http://127.0.0.1:8000/docs |
| Lancer les tests | `docker build --target test -t smartvision/ai-service:test ai-service` puis `docker run --rm smartvision/ai-service:test` |

## Réglages

| Variable | Défaut | Rôle |
|---|---|---|
| `CONF_THRESHOLD` | 0.25 | Confiance minimale d'une détection |
| `IOU_THRESHOLD` | 0.45 | Recouvrement maximal entre deux boîtes de même classe |
| `MAX_UPLOAD_MB` | 10 | Taille maximale d'une image |
| `MAX_VIDEO_MB`, `MAX_VIDEO_SECONDS` | 100, 120 | Taille et durée maximales d'une vidéo |
| `VIDEO_SAMPLE_FPS` | 5 | Images analysées par seconde de vidéo |
| `MAX_PENDING_VIDEOS` | 3 | Vidéos en attente ou en cours avant de refuser |
| `BACKEND_URL`, `INTERNAL_API_KEY` | vides | Envoi des résultats vidéo au backend |
| `STREAM_TICKET_SECRET` | vide | Vérifie les tickets du direct (même valeur que le backend) |
| `MAX_LIVE_STREAMS`, `LIVE_REPORT_SECONDS` | 2, 5 | Flux en direct simultanés, résumé envoyé au backend |
| `ORT_THREADS` | 4 | Cœurs utilisés par une inférence |
| `MODEL_PATH`, `MODEL_VERSION` | modèle intégré | Modèle à charger |

## Mesures (PC de démonstration, CPU)

Mesures du 20 décembre 2026, service lancé avec Docker Compose :

| Mesure | Résultat |
|---|---|
| Image 810 × 1080, requête complète (30 essais) | médiane 83 ms, 95e centile 93 ms |
| Vidéo de 20 s en 540 × 720 (100 images analysées) | 11,4 s, soit 77 ms par image |
| Mémoire maximale pendant la vidéo | environ 185 Mo |
