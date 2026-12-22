"""Choisit des images d'Open Images, les télécharge et vérifie leur empreinte MD5.

Usage : python open_images_images.py <dossier>    (après open_images_annotations.py)
Le choix est toujours le même (graine fixe). Une image déjà vérifiée n'est pas reprise.
"""
import collections
import csv
import hashlib
import random
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BUCKET = "https://s3.amazonaws.com/open-images-dataset/"
# Tree (/m/07j7r) est écarté : ses boîtes entourent le feuillage, pas le tronc (docs/classes.md)
CLASSES = {"/m/01lynh": "escalier", "/m/02dgv": "porte", "/m/033rq4": "poteau", "/m/0bjyj5": "poubelle"}
MAX_PER_CLASS = 1500
MIN_AREA = 0.01         # part de l'image : plus petit, l'objet est trop loin pour être utile


def choose(folder: Path) -> list[tuple[str, str, str]]:
    images, rejected = collections.defaultdict(set), collections.defaultdict(set)
    for split in ("train", "validation", "test"):
        with (folder / f"boites_{split}.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["LabelName"] not in CLASSES:
                    continue
                name, image = CLASSES[r["LabelName"]], (split, r["ImageID"])
                area = (float(r["XMax"]) - float(r["XMin"])) * (float(r["YMax"]) - float(r["YMin"]))
                if r["IsGroupOf"] == "1" or r["IsDepiction"] == "1":
                    rejected[name].add(image)       # boîte autour d'un groupe, ou dessin
                elif area >= MIN_AREA:
                    images[name].add(image)
    rng, wanted = random.Random(1), collections.defaultdict(list)
    for name in CLASSES.values():
        good = sorted(images[name] - rejected[name])
        for image in rng.sample(good, min(MAX_PER_CLASS, len(good))):
            wanted[image].append(name)
    return [(split, image, " ".join(names)) for (split, image), names in sorted(wanted.items())]


def get(folder: Path, split: str, image: str) -> str | None:
    """Renvoie None si l'image est bonne, sinon la raison de l'échec."""
    path = folder / "images" / split / f"{image}.jpg"
    if path.exists():
        return None
    error = ""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{BUCKET}{split}/{image}.jpg", timeout=60) as r:
                data, etag = r.read(), r.headers["ETag"].strip('"')
            if "-" not in etag and hashlib.md5(data).hexdigest() != etag:
                raise OSError("empreinte différente")
            tmp = path.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(path)       # une image présente est toujours complète
            return None
        except OSError as e:
            error = str(e)
            time.sleep(1 + 2 * attempt)
    return f"{split}/{image} : {error}"


if __name__ == "__main__":
    root = Path(sys.argv[1])
    selection = choose(root)
    with (root / "selection.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("split", "image", "classes"), *selection])
    for split in ("train", "validation", "test"):
        (root / "images" / split).mkdir(parents=True, exist_ok=True)
    print(f"{len(selection)} images choisies", flush=True)
    failed = []
    with ThreadPoolExecutor(16) as pool:
        for n, problem in enumerate(pool.map(lambda s: get(root, s[0], s[1]), selection), 1):
            if problem:
                failed.append(problem)
            if n % 1000 == 0:
                print(f"  {n} traitées", flush=True)
    print(f"{len(selection) - len(failed)} images vérifiées, {len(failed)} échec(s)")
    print("\n".join(failed[:10]))
    sys.exit(bool(failed))
