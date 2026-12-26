# Classes d'obstacles

Cette liste remplace celle du cahier des charges (§ 5.1). Les identifiants sont ceux
de l'API et du fichier `ai-service/app/classes.py`.

Le poids de danger C entre dans le score de risque (§ 5.3) : 1,0 pour un danger grave
(chute, choc violent), 0,5 pour un obstacle gênant mais peu dangereux.

Le modèle v2 reconnaît les 26 classes ci-dessous. Scores : `ai-service/README.md`.

## Classes communes avec COCO

| Identifiant | Annonce | Poids | Classe critique |
|---|---|---|---|
| `voiture` | Voiture | 1,0 | Oui |
| `bus` | Bus | 1,0 | Oui |
| `tram` | Tram ou train | 1,0 | Oui |
| `camion` | Camion | 1,0 | Oui |
| `moto` | Moto | 1,0 | Oui |
| `velo` | Vélo | 0,8 | Oui |
| `borne_incendie` | Borne d'incendie | 0,7 | Non |
| `horodateur` | Horodateur | 0,7 | Non |
| `personne` | Personne | 0,6 | Oui |
| `chien` | Chien | 0,6 | Non |
| `banc` | Banc | 0,6 | Non |
| `chaise` | Chaise | 0,5 | Non |
| `table` | Table | 0,5 | Non |
| `valise` | Valise | 0,5 | Non |
| `plante` | Plante (en pot) | 0,5 | Non |
| `canape` | Canapé | 0,5 | Non |
| `lit` | Lit | 0,5 | Non |
| `chat` | Chat | 0,5 | Non |

## Ajoutées par le projet

Les poteaux, les portes, les bordures et les cônes sont encore souvent manqués.

Ces classes n'existent pas dans COCO. Elles demandent des images annotées : en partie
dans Open Images, en partie dans d'autres jeux publics, et surtout dans les photos de
l'équipe. Vérifier la licence de chaque jeu avant de l'utiliser.

| Identifiant | Annonce | Poids | Priorité | Consignes d'annotation |
|---|---|---|---|---|
| `escalier` | Escalier | 1,0 | Must | Une boîte par volée de marches, montantes ou descendantes |
| `poteau` | Poteau | 0,8 | Must | Tout objet vertical fin : lampadaires, poteaux de panneau, **potelets et bornes basses** |
| `bordure` | Bordure de trottoir | 0,9 | Must | Le bord du trottoir dans les 3 à 4 m devant la caméra, une boîte par segment visible |
| `porte` | Porte | 0,5 | Should | Porte ouverte ou fermée, cadre compris |
| `poubelle` | Poubelle | 0,6 | Should | Poubelles de rue et conteneurs |
| `barriere` | Barrière | 0,8 | Should | Barrières de chantier ou de sécurité |
| `cone` | Cône | 0,6 | Should | Cônes et plots de chantier |
| `trou` | Trou ou plaque | 1,0 | Could | Trous, affaissements et plaques d'égout, même fermées : les données publiques ne les séparent pas |

### Points d'attention

- **Bordure de trottoir :** une boîte décrit mal une bordure, qui est longue et fine.
  Elle suffit pour annoncer « Bordure de trottoir, devant », mais une segmentation du
  trottoir serait plus précise (perspective du projet).
- **Petits poteaux :** ils occupent peu de pixels. Il faut beaucoup de photos prises de
  près (1 à 3 m), car c'est à cette distance qu'ils sont dangereux.
- **Volume :** viser au moins 300 boîtes par classe « Must », et équilibrer jour,
  faible lumière, intérieur et extérieur.
- Chaque classe ajoutée demande des données : retirer une classe « Could » plutôt que
  de garder une classe mal apprise.

## Reportée

`arbre` (poids 0,7) n'est pas dans la première version entraînée : les boîtes publiques
entourent le feuillage ou une forêt entière, alors que le danger est le **tronc**. La classe
pourra revenir avec des photos de troncs prises par l'équipe. L'identifiant reste dans l'API.

## Exclues

Feux de circulation et panneaux : annoncer un feu sans garantir sa couleur pourrait
conduire à une décision dangereuse (cahier des charges, § 5.1).
