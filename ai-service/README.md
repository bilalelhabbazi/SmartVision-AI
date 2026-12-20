# ai-service

Service FastAPI qui détecte les obstacles, calcule leur zone et leur risque, et choisit
l'alerte vocale. Contrat : [`docs/api/ai-service.openapi.yaml`](../docs/api/ai-service.openapi.yaml).

## Fonctionnement

| Étape | Fichier |
|---|---|
| Lecture et contrôle de l'image (type réel, taille, orientation EXIF) | `app/main.py` |
| Inférence YOLO avec ONNX Runtime, sans PyTorch | `app/detector.py` |
| Correspondance entre les classes du modèle et celles du projet | `app/classes.py` |
| Zone, score de risque, niveau et alerte (cahier des charges, § 5) | `app/analysis.py` |

Le modèle actuel est **YOLO11n préentraîné sur COCO**. Il reconnaît voiture, bus, camion,
moto, vélo, personne, chien et chaise, mais pas encore escalier, poteau et porte : ces
classes arriveront avec le modèle réentraîné.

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
| `ORT_THREADS` | 4 | Cœurs utilisés par une inférence |
| `MODEL_PATH`, `MODEL_VERSION` | modèle intégré | Modèle à charger |

## Mesures (PC de démonstration, CPU)

Mesures du 20 décembre 2026, sur une photo de 810 × 1080 et 30 requêtes :

| Mesure | Médiane | 95e centile |
|---|---|---|
| Inférence et analyse | 72 ms | — |
| Requête HTTP complète | 83 ms | 93 ms |

Mémoire utilisée : environ 155 Mo. Image Docker sans PyTorch.
