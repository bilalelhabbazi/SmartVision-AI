# backend

API métier Spring Boot : comptes, préférences, sessions d'analyse, médias et historique.
Contrat : [`docs/api/backend.openapi.yaml`](../docs/api/backend.openapi.yaml).

## Organisation du code (`src/main/java/com/smartvision`)

| Paquet | Rôle |
|---|---|
| `auth` | Inscription, connexion, jetons, limite de tentatives |
| `user` | Profil, préférences, suppression du compte |
| `session` | Sessions, résultats, historique, route interne, tâches planifiées |
| `media` | Contrôle du type réel, stockage des fichiers |
| `ai` | Appels au service IA |
| `admin` | Comptes, statistiques anonymes, état des services (rôle ADMIN) |
| `config` | Sécurité et réglages |
| `common` | Erreurs `{code, message}` |

Le schéma de la base est dans `src/main/resources/db/migration`. Ne jamais modifier une
migration déjà partagée : ajouter `V2__….sql`, puis `V3__….sql`.

## Commandes

Depuis la racine du dépôt :

| Besoin | Commande |
|---|---|
| Lancer | `docker compose up -d --build --wait` |
| Essayer dans le navigateur | http://127.0.0.1:8080/swagger-ui.html |
| Lancer les tests (base jetable) | `docker compose -f backend/compose.test.yml run --build --rm tests` |

Dans Swagger : appeler `/api/auth/register`, puis `/api/auth/login`, copier `accessToken`
dans le bouton **Authorize**.

## Premier administrateur

L'application ne peut pas donner ce rôle : il faut un accès au PC. Créer d'abord le compte dans l'application, puis :

```powershell
docker compose exec postgres sh /scripts/role.sh adresse@exemple.com ADMIN
```

Recharger la page : le menu « Administration » apparaît. `USER` à la place de `ADMIN` retire le rôle.

## Règles appliquées

- **Administration :** les comptes et des totaux anonymes seulement, jamais les analyses ni les médias. Un compte
  désactivé est déconnecté aussitôt ; un direct déjà ouvert continue jusqu'à sa fermeture. Le compte d'un
  administrateur ne peut pas être désactivé depuis l'application.
- **Jetons :** accès valable 15 minutes ; renouvellement valable 7 jours, dans un cookie
  HttpOnly, remplacé à chaque utilisation. Un ancien jeton réutilisé ferme toutes les connexions.
- **Connexion :** 5 échecs au maximum par e-mail en 15 minutes. Le compteur est en
  mémoire : il repart de zéro au redémarrage.
- **Isolement :** la session d'un autre utilisateur répond 404.
- **Fichiers :** type vérifié d'après le contenu, nom remplacé, effacement après 30 jours
  ou à la suppression de la session ou du compte.
- **Image :** réponse directe. Si le service IA est en panne, la session peut être réutilisée.
- **Vidéo :** le service IA envoie le résultat à `/internal/sessions/{id}/results`.
  `GET /api/sessions/{id}` lui demande aussi la progression, ce qui rattrape un envoi perdu.
- **Direct :** la création d'une session `LIVE` délivre le ticket de 60 secondes. Le
  WebSocket qui le vérifie sera ajouté au service IA.

## Écarts avec le schéma du cahier des charges (§ 7)

Ajouts : table `refresh_tokens` ; colonnes `enabled`, `progress`, `error_message`,
`updated_at`, dimensions de l'image et `time_ms`. Non repris : `file_name` (le nom
d'origine peut contenir une donnée personnelle) et `latency_ms` des alertes, à ajouter
avec le direct s'il est mesuré.

## Mesures (PC de démonstration, 21 décembre 2026)

| Mesure | Résultat |
|---|---|
| Image 810 × 1080, envoi, analyse et enregistrement (10 essais) | médiane 156 ms |
| Vidéo de 10 s, de l'envoi au résultat enregistré | 4,7 s |
| Mémoire du backend | environ 320 Mo |
