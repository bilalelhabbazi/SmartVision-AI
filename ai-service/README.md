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
| Mesures pour Prometheus (`/metrics`) | `app/metrics.py` |

## Classes

`models/smartvision-v2-s.onnx` (YOLO11s, entraîné par l'équipe : [`training/`](../training/README.md)) reconnaît
26 des 27 classes du projet, toutes sauf « arbre ». Liste : [`docs/classes.md`](../docs/classes.md).

Mesures au seuil de 0,25 (« proche » : au moins 5 % de l'image). Les images de trottoir viennent des mêmes lieux
que l'entraînement : ces scores sont optimistes.

| Images de test | Classe | AP50 | Précision | Rappel | Objets proches trouvés |
|---|---|---|---|---|---|
| Jeu v1 | Escalier | 0,89 | 0,89 | 0,85 | 392 / 430 |
| Jeu v1 | Poubelle | 0,89 | 0,81 | 0,88 | 109 / 116 |
| Jeu v1 | Porte | 0,54 | 0,65 | 0,49 | 77 / 141 |
| Jeu v1 | Poteau | 0,41 | 0,63 | 0,40 | 57 / 77 |
| Trottoirs | Barrière | 0,86 | 0,76 | 0,89 | 38 / 38 |
| Trottoirs | Trou ou plaque | 0,79 | 0,77 | 0,80 | 65 / 73 |
| Trottoirs | Bordure | 0,63 | 0,59 | 0,64 | 52 / 64 |
| COCO | Personne | 0,83 | 0,83 | 0,77 | 309 / 334 |
| COCO | Voiture | 0,73 | 0,78 | 0,67 | 41 / 46 |

Les cônes (AP50 de 0,47 sur 52 objets) restent mal reconnus. YOLO11s remplace les deux modèles précédents
(YOLO11n COCO et v1) : précision égale ou meilleure, mais environ 1,5 fois plus lent. OpenVINO sur le
processeur a été essayé, sans gain. La version v1 reste dans l'historique Git.

## Vidéos

`POST /videos` accepte une vidéo MP4 ou WebM (100 Mo et 2 minutes au maximum) et répond
aussitôt. L'analyse se fait en arrière-plan, une vidéo à la fois :

1. 5 images par seconde sont analysées.
2. Chaque objet est suivi d'une image à l'autre (suivi par recouvrement, version
   simplifiée de ByteTrack). Un objet qui grossit de plus de 20 % en une seconde
   « s'approche » et monte d'un niveau de risque.
3. Les règles d'alerte du § 5.4 sont appliquées : confirmation sur deux images, un seul message
   pour un groupe, 1,5 seconde entre deux alertes. Un même message (classe et zone) attend 10 secondes
   avant d'être redit, 5 si un danger élevé s'approche. Un danger plus grave passe aussitôt.
4. Le résultat donne, pour chaque objet suivi, son moment le plus risqué, et la liste
   chronologique des alertes.

`GET /videos/{sessionId}` donne la progression puis le résultat. Si `BACKEND_URL` est
renseigné, le résultat est aussi envoyé au backend (`POST /internal/sessions/{id}/results`).

## Caméra en direct

`/ws/detect` reçoit les images de la caméra du téléphone, une à la fois, avec le même suivi
et les mêmes règles d'alerte que les vidéos. Il vérifie aussi si l'image est trop sombre ou
floue. Protocole, codes d'erreur et reprise : [`docs/api/websocket.md`](../docs/api/websocket.md).

Le modèle reçoit une image de 512 pixels de côté en direct, contre 640 pour les photos et les vidéos. Mesures du
27 décembre 2026 sur 1 750 images de test, au seuil de 0,25 :

| Côté de l'image | 640 | 512 | 416 |
|---|---|---|---|
| Temps du modèle, 4 cœurs | 121 ms | 69 ms | 49 ms |
| Objets proches trouvés (plus de 5 % de l'image) | 83 % | 83 % | 81 % |
| Objets moyens (1 à 5 %) | 65 % | 62 % | 59 % |
| Petits objets (moins de 1 %) | 48 % | 40 % | 33 % |

Direct de 15 minutes en 512, sur le PC de démonstration sur batterie, sans réseau mobile : 8,4 images par seconde en
moyenne, 8,0 dans la minute la plus lente (cible : 5). De l'envoi au résultat : médiane 230 ms, 95e centile 299 ms.
Mémoire : 288 Mo.

En 512, les motos (AP50 de 0,76 à 0,64), les vélos (0,55 à 0,45) et les voitures (0,73 à 0,68) éloignés sont moins
bien vus. Réduire seulement les marges de l'image (640 × 384) a été essayé : aussi rapide que 512, mais environ
2 % d'objets proches en moins. Pour revenir à 640 : `AI_LIVE_IMAGE_SIZE=640` dans `.env`, puis
`docker compose up -d ai-service`.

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
| `IMAGE_SIZE`, `LIVE_IMAGE_SIZE` | 640, 512 | Côté de l'image donnée au modèle : photos et vidéos, puis direct. Multiple de 32 |
| `ORT_THREADS` | 4 | Cœurs utilisés par le modèle |
| `MODEL_PATH`, `MODEL_VERSION` | modèle intégré | Modèle à charger |

## Mesures (PC de démonstration, CPU)

Mesures du 20 décembre 2026 avec le premier modèle (YOLO11n), service lancé avec Docker Compose :

| Mesure | Résultat |
|---|---|
| Image 810 × 1080, requête complète (30 essais) | médiane 83 ms, 95e centile 93 ms |
| Vidéo de 20 s en 540 × 720 (100 images analysées) | 11,4 s, soit 77 ms par image |
| Mémoire maximale pendant la vidéo | environ 185 Mo |
