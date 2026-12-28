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
| Avec la supervision (Prometheus et Grafana) | `docker compose --profile supervision up -d --wait` |
| Arrêter la supervision seule | `docker compose stop grafana prometheus` |
| Arrêter MLflow seul | `docker compose stop mlflow` |
| Tout arrêter | `docker compose --profile mlops --profile supervision down` |

`docker compose down -v` supprime aussi les données.

| Service | Adresse sur le PC | Adresse entre conteneurs |
|---|---|---|
| PostgreSQL | `127.0.0.1:5433` | `postgres:5432` |
| **Application** | http://localhost:5173 | `http://frontend:8080` |
| Backend | http://127.0.0.1:8080/swagger-ui.html | `http://backend:8080` |
| Service IA | http://127.0.0.1:8000/docs | `http://ai-service:8000` |
| MLflow | http://127.0.0.1:5000 | `http://mlflow:5000` |
| Grafana (supervision) | http://127.0.0.1:3001 | `http://grafana:3000` |
| Prometheus | http://127.0.0.1:9091/alerts | `http://prometheus:9090` |

Utiliser `127.0.0.1` plutôt que `localhost` dans les scripts : sous Windows, `localhost`
essaie d'abord IPv6, ce qui ajoute environ 2 secondes à chaque requête.

### Démonstration sur téléphone

La caméra du téléphone ne fonctionne qu'en HTTPS. Le profil `telephone` ouvre l'application
au réseau Wi-Fi local, avec un certificat créé sur le PC :

1. Relever l'adresse IPv4 du PC sur le Wi-Fi avec `ipconfig`, puis la mettre dans `PHONE_HOST`
   du fichier `.env`.
2. `docker compose --profile telephone up -d --wait`
3. Sur le téléphone, connecté au même Wi-Fi, ouvrir `https://<adresse>:8443`. Accepter
   l'avertissement de sécurité une fois : le certificat n'est pas signé par une autorité publique.
4. Arrêter après la démonstration : `docker compose stop telephone`.

Si le téléphone n'arrive pas à se connecter, le pare-feu de Windows bloque peut-être le
port 8443 sur les réseaux publics : passer le Wi-Fi en réseau privé.

### Démonstration par internet

1. Créer un compte gratuit sur ngrok.com et copier son « Authtoken » dans `NGROK_AUTHTOKEN` du fichier `.env`.
2. `docker compose --profile ngrok up -d ngrok`
3. Lire l'adresse : `docker compose logs ngrok | Select-String "url="`. Sur le téléphone, choisir « Visit Site ».
4. Arrêter après la démonstration : `docker compose --profile ngrok stop ngrok`. Tant qu'il est en marche, toute
   personne qui a le lien peut ouvrir l'application.

Le compte gratuit est limité à 1 Go par mois. Le profil `tunnel` (Cloudflare, sans compte) est une autre solution ;
le 28 décembre 2026, ses nouvelles adresses ne fonctionnaient pas.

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
| `infra/` | Configuration des services, supervision : [`infra/README.md`](infra/README.md) |
| `docs/api/` | Contrats d'API, à modifier avant le code |

Vérifier les contrats :

```
docker run --rm -v "${PWD}:/spec" redocly/cli:2.97.0 lint docs/api/backend.openapi.yaml docs/api/ai-service.openapi.yaml
```
