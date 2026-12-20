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
   `"type": "result"`, `frameId` et `capturedAt`.

Une seule image est en traitement et une seule en attente : une nouvelle image remplace
celle qui attend. Une image remplacée ne reçoit pas de réponse.

| Code de fermeture | Signification |
|---|---|
| 1000 | Fin normale |
| 4401 | Ticket absent, expiré ou déjà utilisé |
| 4408 | Aucun ticket reçu dans les 5 secondes |
| 4413 | Image trop volumineuse |
| 1011 | Erreur interne |
