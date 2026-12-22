# training

Préparation des données, entraînement, évaluation et export (partie 3).

## Télécharger les données publiques

Depuis la racine du dépôt (PowerShell), environ 0,9 Go :

```powershell
docker run --rm -v "${PWD}/training/data:/s:ro" -v "${PWD}/data/brut:/out" python:3.11-slim python /s/telecharger.py /out
```

Open Images (environ 2,3 Go), dans cet ordre :

```powershell
docker run --rm -v "${PWD}/training/data:/s:ro" -v "${PWD}/data/open-images:/out" python:3.11-slim python /s/open_images_annotations.py /out
```
```powershell
docker run --rm -v "${PWD}/training/data:/s:ro" -v "${PWD}/data/open-images:/out" python:3.11-slim python /s/open_images_images.py /out
```
```powershell
docker run --rm -v "${PWD}/training/data:/s:ro" -v "${PWD}/data/open-images:/out" python:3.11-slim python /s/open_images_credits.py /out
```

Une commande interrompue peut être relancée : les images déjà vérifiées sont gardées.
`credits.csv` donne l'auteur de chaque image (CC BY 2.0) : le nommer si l'image est montrée.

Pour Mendeley, le script vérifie la licence, la version et l'empreinte SHA-256 de chaque fichier. Les images
restent dans `data/`, hors de Git. Sources Mendeley, auteurs (DOI) et licences : `data/sources.json`.
La licence CC BY 4.0 demande de citer ces sources dans le rapport.

## Ce que contiennent ces jeux (contrôle du 22 décembre 2026)

| Jeu | Utile pour | Limites constatées |
|---|---|---|
| `escaliers` | `escalier` : 3 094 images | Lignes de marches, à convertir en une boîte par volée |
| `obstacles` | `barriere`, `bordure`, `trou`, `poteau` (peu d'images après le tri) | Images tournées ou répétées ; 51 images de validation sur 250 presque identiques à l'entraînement ; `hole` contient des fissures ; `bump` mélange bordures et dalles soulevées |
| `navigation` | `poteau` (environ 745 boîtes sans les copies) | Entraînement en 3 copies modifiées ; objets lointains ; des poteaux visibles ne sont pas annotés ; très peu de poubelles, cônes et arbres |
| `open-images` | `porte`, `poubelle`, `poteau` (lampadaires), `escalier` | `arbre` écarté : boîtes sur le feuillage et non sur le tronc (`docs/classes.md`) ; tous les objets visibles ne sont pas annotés |

Ne pas réutiliser les découpages d'origine : refaire train / validation / test par groupe
d'images proches, et garder les photos de l'équipe pour le test.

## Préparer le jeu d'entraînement

```powershell
docker build --target donnees -t smartvision/training training
```
```powershell
docker run --rm smartvision/training
```
```powershell
docker run --rm -v "${PWD}/data:/data" smartvision/training python data/preparer.py /data
```

La deuxième commande lance les tests. Le résultat, au format YOLO, est dans `data/prepare/`
(environ 1,2 Go) ; `origine.csv` donne la source de chaque image.

| Classe | Boîtes train | val | test | État |
|---|---|---|---|---|
| `escalier` | 3 979 | 500 | 495 | Suffisant |
| `poteau` | 5 195 | 445 | 486 | Suffisant, surtout des poteaux hauts |
| `porte` | 1 811 | 272 | 237 | Suffisant |
| `poubelle` | 1 583 | 158 | 186 | Suffisant |
| `bordure` | 113 | 2 | 0 | Photos de l'équipe nécessaires |
| `barriere` | 97 | 20 | 17 | Photos de l'équipe nécessaires |
| `cone` | 150 | 0 | 0 | Photos de l'équipe nécessaires (mêmes cônes répétés) |
| `trou` | 34 | 1 | 8 | Photos de l'équipe nécessaires |

Dans `obstacles`, les images venant de recherches sur internet sont écartées : plusieurs portent
la marque de banques d'images payantes, malgré la licence CC BY annoncée. Le tri des bordures et
des trous, fait à l'œil, est dans `data/tri_obstacles.json`.

Les quatre dernières classes sont reportées à la version 2 : la version 1 apprend 18 classes.

## Entraîner sur Colab

1. Créer l'archive : `docker run --rm -v "${PWD}/data:/data" smartvision/training python data/archiver.py /data`
2. La déposer dans un dossier `SmartVision` de Google Drive (environ 1,2 Go).
3. Ouvrir `colab.ipynb` sur https://colab.research.google.com, choisir un GPU T4 et tout exécuter.
4. Récupérer `smartvision-v1.onnx` et `test_par_classe.csv`.

Le notebook ajoute des images COCO sous licence libre (`coco.csv` donne leur origine), puis fait annoter
par YOLO11x les personnes et véhicules oubliés. Ces annotations automatiques contiennent des erreurs :
juger le modèle final sur les photos de l'équipe. Les images COCO n'annotent pas les escaliers, poteaux,
portes et poubelles, ce qui peut baisser un peu le rappel de ces classes.

Essai sans GPU : `docker build --target entrainement -t smartvision/training:cpu training`.
