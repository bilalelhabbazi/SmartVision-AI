# SmartVision AI

Plateforme d'assistance à la mobilité des personnes malvoyantes : détection d'obstacles
et alertes vocales. Prototype académique ; il ne remplace ni la canne blanche, ni le
chien guide, ni un accompagnateur.

## Prérequis

Docker Desktop et Git. Aucun autre outil n'est nécessaire sur le PC.

## Démarrage

1. Copier `.env.example` vers `.env` et remplacer chaque `changeme`. Les secrets du
   backend demandent 32 caractères au minimum ; la commande pour en générer est dans le fichier.
2. Lancer les services :

| Besoin | Commande |
|---|---|
| Services de base | `docker compose up -d --wait` |
| Avec MLflow | `docker compose --profile mlops up -d --wait` |
| Arrêter MLflow seul | `docker compose stop mlflow` |
| Tout arrêter | `docker compose --profile mlops down` |

`docker compose down -v` supprime aussi les données.

| Service | Adresse sur le PC | Adresse entre conteneurs |
|---|---|---|
| PostgreSQL | `127.0.0.1:5433` | `postgres:5432` |
| **Application** | http://localhost:5173 | `http://frontend:8080` |
| Backend | http://127.0.0.1:8080/swagger-ui.html | `http://backend:8080` |
| Service IA | http://127.0.0.1:8000/docs | `http://ai-service:8000` |
| MLflow | http://127.0.0.1:5000 | `http://mlflow:5000` |

Utiliser `127.0.0.1` plutôt que `localhost` dans les scripts : sous Windows, `localhost`
essaie d'abord IPv6, ce qui ajoute environ 2 secondes à chaque requête.

Les bases et leurs mots de passe sont créés au premier démarrage. Modifier ensuite `.env`
ne change pas les mots de passe déjà enregistrés dans PostgreSQL.

## Organisation

| Dossier | Contenu |
|---|---|
| `frontend/` | React : comptes, analyse, voix, historique |
| `backend/` | Spring Boot : comptes, sessions, historique |
| `ai-service/` | FastAPI et YOLO |
| `training/` | Données, entraînement, évaluation |
| `dashboard-mlops/` | Streamlit |
| `infra/` | Configuration des services |
| `docs/api/` | Contrats d'API, à modifier avant le code |

Vérifier les contrats :

```
docker run --rm -v "${PWD}:/spec" redocly/cli:2.97.0 lint docs/api/backend.openapi.yaml docs/api/ai-service.openapi.yaml
```
