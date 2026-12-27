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

## Jeu v2 : 26 classes, environ 41 000 images

La v1 (ci-dessus) sert de base ; ses 236 photos « obstacles », d'origine non confirmée, sont retirées.

| Source | Images | Apport | Licence |
|---|---|---|---|
| [OAODD](https://zenodo.org/records/21629902), Dana Bo'arat, 2026 | 2 662 | Bordures, trous et plaques, sols carrelés sans escalier | CC BY 4.0 |
| [Macao](https://zenodo.org/records/7542910), Teng Lai Wong, 2023 | 436 | Potelets (296), barrières de trottoir (1 242) | CC BY 4.0 |
| [Visual Genome](https://homes.cs.washington.edu/~ranjay/visualgenome/), Krishna et al., 2017 | 3 978, et 758 communes avec COCO | Bordures, cônes, barrières, poubelles, poteaux | Annotations CC BY 4.0, photos Flickr Creative Commons |
| [COCO 2017](https://cocodataset.org) | 22 288 | Les 18 classes COCO, dont tram, canapé, lit, chat | Photos sous licence libre seulement |

Boîtes des nouvelles classes, toutes parties réunies : barrière 4 012, bordure 2 764, trou 886, cône 829.

Limites : les photos OAODD viennent du même campus et celles de Macao du même quartier, donc les scores
`test_rue` sont optimistes. « trou » compte aussi les plaques d'égout fermées. Les potelets restent peu
nombreux. Les photos de l'équipe restent nécessaires pour juger le modèle.

### Reconstruire les ajouts

Placer dans `data/v2-sources` : `OAODD.zip`, `macao.zip` (`fence_dataset_share.zip` renommé),
`vg_objects.json.zip` et `vg_image_data.json.zip` (`objects.json.zip` et `image_data.json.zip` de Visual Genome). Puis :

```powershell
docker run --rm -v "${PWD}/data:/data" smartvision/training python data/visual_genome.py /data/v2-sources /data/v2-sources/vg_selection.json
```
```powershell
docker run --rm --memory 5g -v "${PWD}/data:/data" smartvision/training python data/rues.py /data
```
```powershell
docker run --rm -v "${PWD}/data:/data" smartvision/training python data/archiver.py /data
```

## Entraîner sur Colab

1. Déposer `data/smartvision-ajouts-v2.zip` (487 Mo) dans le dossier `SmartVision` de Google Drive, où se trouve déjà l'archive v1.
2. Ouvrir `colab_v2.ipynb`, choisir un GPU A100 ou L4 et tout exécuter.

Un grand modèle « maître » (YOLO11x) apprend d'abord le jeu, puis annote les objets oubliés dans les images
d'entraînement. YOLO11s et YOLO11m apprennent ensuite sur ce jeu complété ; le choix se fera selon leur
précision et leur vitesse sur le PC. Les images de test ne sont jamais annotées par le maître.

Essai sans GPU : `docker build --target entrainement -t smartvision/training:cpu training`.

## Suivi des entraînements avec MLflow

Copier le dossier de résultats de Drive (`resultats/<nom>`) dans `data/resultats`, puis, depuis la racine du dépôt :

1. Mesurer la version sur les images de test communes (quelques minutes sans GPU) :

```powershell
docker run --rm --shm-size 256m -v "${PWD}/data/prepare:/jeu:ro" -v "${PWD}/data/resultats:/r" smartvision/training:cpu python comparer.py /jeu /r v2-s
```

2. Démarrer MLflow et enregistrer les nouveaux entraînements terminés :

```powershell
docker compose --profile mlops up -d --wait mlflow
```
```powershell
docker compose --profile mlops run --rm --no-deps -e MLFLOW_TRACKING_URI=http://mlflow:5000 -e GIT_PYTHON_REFRESH=quiet -v "${PWD}/data/resultats:/resultats:ro" -v "${PWD}/training:/training:ro" mlflow python /training/enregistrer.py /resultats --production v2-s
```

Ouvrir ensuite http://127.0.0.1:5000, choisir « Model training » en haut à gauche, puis l’expérience `smartvision-detection`. L'alias `production` du modèle `smartvision`
désigne la version utilisée par l'application ; il ne la déploie pas.

**Pour comparer deux versions, utiliser seulement les mesures `test_commun/`.** Les mesures `test_jeu_v1/` et
`test_jeu_v2/` viennent d'images différentes.

| mAP50, 1 388 objets communs | v1 (YOLO11n) | v2-s (YOLO11s) |
|---|---|---|
| Escalier | 0,877 | **0,900** |
| Poubelle | 0,873 | **0,902** |
| Porte | 0,536 | 0,538 |
| Poteau | 0,388 | **0,417** |

Le fichier ONNX de v2-s dans `ai-service/models` accepte plusieurs tailles d'image ; celui de MLflow est fixé à 640.
Les poids sont les mêmes et les résultats en 640 identiques. `entrainer.py` exporte désormais la version à taille libre.

Les données de MLflow restent dans les volumes Docker de ce PC : chaque membre de l'équipe relance la commande sur
le sien. Le jeu et les résultats ne sont pas dans Git.
