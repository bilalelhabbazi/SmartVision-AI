# Supervision

Prometheus lit les mesures des services toutes les 10 secondes et les garde 15 jours. Grafana les affiche.

| Besoin | Commande ou adresse |
|---|---|
| Démarrer | `docker compose --profile supervision up -d --wait` |
| Tableau de bord | http://127.0.0.1:3001 (lecture seule, sans compte) |
| Alertes et leur état | http://127.0.0.1:9091/alerts |
| Arrêter | `docker compose stop grafana prometheus` |

Les deux ports ne sont ouverts que sur le PC : le tunnel et le mode téléphone n'y donnent pas accès.

## Ce qui est mesuré

| Exigence (§ 9.4) | Mesure |
|---|---|
| Disponibilité | Frontend, backend, service IA, PostgreSQL, modèle chargé |
| Latence, médiane et 95e centile | Photo, direct, temps du modèle par image |
| Erreurs | Pannes (5xx), demandes refusées (4xx), vidéos en échec |
| Images abandonnées | Direct : images remplacées ou illisibles |
| Ressources | Processeur et mémoire du backend et du service IA, connexions à PostgreSQL |

Aucune mesure ne contient d'e-mail, d'identifiant ou d'image.

Limites :

- La durée du direct est mesurée **sur le serveur**. Le réseau et la voix du téléphone s'y ajoutent : ce n'est pas
  encore la latence totale demandée (1 seconde de la capture à l'alerte, critère CA-02).
- Le processeur et la mémoire de PostgreSQL et du frontend ne sont pas suivis.
- Les alertes sont affichées, pas envoyées par e-mail.

## Modifier

| Fichier | Rôle |
|---|---|
| `prometheus/prometheus.yml` | Services lus |
| `prometheus/alertes.yml`, `alertes.test.yml` | Règles d'alerte et leurs tests |
| `grafana/dashboards/smartvision.json` | Tableau de bord |

Après une modification des règles :

```powershell
docker run --rm --entrypoint promtool -v "${PWD}/infra/prometheus:/etc/prometheus:ro" prom/prometheus:v3.17.0 test rules /etc/prometheus/alertes.test.yml
```

Puis `docker compose restart prometheus`. Grafana relit son tableau toutes les 30 secondes.
