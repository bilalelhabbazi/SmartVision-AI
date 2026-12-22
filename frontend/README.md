# frontend

Application React + TypeScript : comptes, caméra en direct, analyse d'une photo ou d'une
vidéo, annonces vocales, historique et réglages.

## Commandes

Depuis la racine du dépôt :

| Besoin | Commande |
|---|---|
| Lancer l'application | `docker compose up -d --build --wait`, puis http://localhost:5173 |
| Développer avec mise à jour automatique | `docker compose --profile dev up -d --build`, puis http://localhost:5174 |
| Lancer les tests | `docker build --target test -t smartvision/frontend:test frontend` puis `docker run --rm smartvision/frontend:test` |

En développement, une modification dans `frontend/src` apparaît sans rien relancer.
Après un changement de `package.json`, reconstruire l'image.

## Organisation (`src/`)

| Fichier | Rôle |
|---|---|
| `api.ts` | Appels au backend, renouvellement du jeton |
| `live.ts` | Connexion au service IA pour la caméra en direct |
| `speech.ts` | Voix et règles d'alerte (cahier des charges, § 5.4) |
| `results.ts` | Noms des classes, regroupement, phrase prononcée |
| `state.tsx` | Utilisateur, réglages, annonces |
| `pages/`, `components/` | Écrans et éléments partagés |
| `styles.css` | Couleurs et mise en page, modes sombre et clair |

Nginx sert l'application, transmet `/api` au backend et `/ws` au service IA : même
adresse, donc pas de CORS.

## Caméra en direct

- Fonctionne seulement en HTTPS (ou sur `localhost`) : voir « Démonstration sur téléphone »
  dans le README principal.
- Les images sont réduites à 640 pixels et envoyées une à la fois. Elles ne sont jamais
  enregistrées : seul le résumé de la session l'est.
- L'analyse s'arrête quand l'écran se verrouille ou que l'application passe en arrière-plan.
  L'écran reste allumé pendant l'analyse quand le navigateur le permet.

## Accessibilité

- **Une seule voix :** `announce()` utilise la voix de l'application, ou le lecteur
  d'écran si l'utilisateur a désactivé les annonces. Ne jamais utiliser les deux.
- Le niveau de danger a toujours une forme, un texte et une couleur.
- Les boîtes sur l'image sont masquées au lecteur d'écran ; la liste dit la même chose.
- Le titre de chaque page reçoit le focus à l'ouverture.
- Les tests contrôlent chaque écran avec axe. Contraste minimal calculé du texte : 6,7:1.
- **Reste à faire à la main :** parcours complet avec TalkBack et VoiceOver, et la caméra
  en direct dans la rue avec un vrai téléphone.

## À savoir

- Le message de bienvenue (`WelcomePage.tsx`) dit que les escaliers, les poteaux et les
  bordures ne sont pas reconnus. Le modifier quand le modèle réentraîné sera activé.
- La voix est en français seulement : les messages ne sont pas encore traduits.
