# Flux de détection en direct : `WSS /ws/detect`

1. Le navigateur crée une session `LIVE` (`POST /api/sessions`) et reçoit un `streamTicket`.
2. Il ouvre la connexion, puis envoie le ticket dans le **premier message**, jamais dans l'URL :

   ```json
   { "type": "auth", "ticket": "..." }
   ```

3. Le service IA répond `{ "type": "ready", "modelVersion": "..." }`.
4. Pour chaque image, le navigateur envoie deux messages consécutifs :
   - texte : `{ "type": "frame", "frameId": 128, "capturedAt": "2026-12-20T10:15:00.123Z" }`
   - binaire : l'image JPEG redimensionnée, 1 Mo au maximum
5. Le service IA répond par un objet `DetectionResult` (voir `schemas.yaml`), complété par
   `"type": "result"`, `frameId`, `capturedAt` et `visibility` (`BONNE`, `SOMBRE` ou `FLOUE` :
   au-delà de `BONNE`, l'application dit « Image peu visible », au plus toutes les 5 secondes).
   `alert` n'est rempli que pour un obstacle confirmé sur deux images, selon les règles du § 5.4.
6. Une image illisible reçoit `{ "type": "error", "frameId": ..., "code": "CORRUPTED_IMAGE" }`
   sans couper la connexion.

L'application garde au plus deux images en route, espacées d'un demi aller-retour (10 images
par seconde au plus) : sur un réseau lent, elle n'attend pas chaque réponse pour envoyer la suivante.
Sans réponse pendant 2 secondes, elle considère l'analyse comme interrompue.

## Coupure et reprise

Chaque ticket ne sert qu'une fois. Après une coupure, l'application demande un nouveau ticket
pour la même session (`POST /api/sessions/{id}/ticket`), attend 1 seconde, puis se reconnecte.
Après 3 échecs, elle dit « Service indisponible, utilisez votre aide habituelle. »

## Résumé enregistré

Pendant le direct, le service IA envoie au backend un résumé toutes les 5 secondes, seulement
s'il a changé (`POST /internal/sessions/{id}/results`, statut `EN_COURS`), puis un dernier avec
`TERMINEE` à la fermeture. Le résumé garde une ligne par objet suivi, à son niveau de risque le
plus élevé, et chaque alerte une seule fois. Les images ne sont jamais enregistrées.

Une seule image est en traitement et une seule en attente : une nouvelle image remplace
celle qui attend. Une image remplacée ne reçoit pas de réponse.

| Code de fermeture | Signification |
|---|---|
| 1000 | Fin normale, ou aucune image reçue pendant 30 secondes |
| 4401 | Ticket absent, expiré ou déjà utilisé |
| 4408 | Aucun ticket reçu dans les 5 secondes |
| 4413 | Image trop volumineuse |
| 1013 | Trop de flux en direct en même temps (`MAX_LIVE_STREAMS`, 2 par défaut) |
| 1011 | Erreur interne |
