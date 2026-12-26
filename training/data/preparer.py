"""Construit le jeu d'entraînement au format YOLO à partir des données téléchargées.

Usage : python data/preparer.py <dossier data>      Résultat : <dossier data>/prepare
Le résultat est toujours le même. Le dossier de sortie ne doit pas déjà exister.

Règles :
- une image d'origine n'apparaît qu'une fois, même si le jeu public en contient des copies modifiées ;
- les images proches (même lieu, même série) restent toutes dans la même partie train, val ou test ;
- les classes reportées sont retirées, avec les images qui ne contiennent qu'elles ;
- les images prises sur des sites payants sont écartées (jeu « obstacles »).
"""
import collections
import csv
import hashlib
import json
import random
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from classes_v2 import CLASSES as NUMBERS

# Les 14 premières viennent de COCO ; identifiants de docs/classes.md
CLASSES = ["voiture", "bus", "camion", "moto", "velo", "borne_incendie", "horodateur", "personne", "chien", "banc",
           "chaise", "table", "valise", "plante",
           "escalier", "poteau", "porte", "poubelle"]
# Trop peu d'images pour la première version : à remettre dans CLASSES avec les photos de l'équipe
REPORTEES = ["bordure", "barriere", "cone", "trou"]
MAX_SIDE = 800
MIN_BOX = 0.0004        # part de l'image : 16 x 16 pixels sur 640 x 640
SAME_IMAGE_BITS = 10    # différence maximale entre deux empreintes de 256 bits

NAVIGATION = {"Bin": "poubelle", "Bus": "bus", "Car": "voiture", "Van": "voiture", "Cycle": "velo",
              "Electric Pole": "poteau", "Motorcycle": "moto", "Parking Cone": "cone", "Person": "personne",
              "Pickup": "camion", "Truck": "camion", "Stairs": "escalier"}
OBSTACLES = {"0": "bordure", "1": "barriere", "2": "trou", "3": "poteau"}
OPEN_IMAGES = {"/m/01lynh": "escalier", "/m/02dgv": "porte", "/m/033rq4": "poteau", "/m/0bjyj5": "poubelle"}
# Noms donnés par un téléphone ou un outil de collecte ; les autres viennent de recherches sur internet
OBSTACLES_PHOTO = re.compile(r"^(-_-_\d+_\d+|\d+(_\d+){7}|\d+_\d+_[0-9a-f-]{36})_jpe?g$")


@dataclass
class Item:
    path: Path
    source: str
    series: str                 # images à ne jamais séparer
    boxes: list = field(default_factory=list)       # (classe, x1, y1, x2, y2) entre 0 et 1
    train_only: bool = False


def original_name(path: Path) -> str:
    """Roboflow ajoute « .rf.<empreinte> » à chaque copie modifiée d'une image."""
    return path.stem.split(".rf.")[0]


def clip(cls: str, x1: float, y1: float, x2: float, y2: float):
    x1, y1, x2, y2 = (min(1.0, max(0.0, v)) for v in (x1, y1, x2, y2))
    return (cls, x1, y1, x2, y2) if (x2 - x1) * (y2 - y1) >= MIN_BOX else None


def stair_box(lines: list[str], width: int, height: int):
    """Une boîte autour de toutes les arêtes de marches ; None sous 3 arêtes (simple rebord)."""
    pts = [tuple(map(float, line.split()[1:5])) for line in lines if line.strip()]
    if len(pts) < 3:
        return None
    xs, ys = [v for p in pts for v in (p[0], p[2])], [v for p in pts for v in (p[1], p[3])]
    return clip("escalier", min(xs) / width, min(ys) / height, max(xs) / width, max(ys) / height)


def yolo_box(cls: str, values: list[float]):
    """Boîte YOLO (4 valeurs) ou contour de segmentation (davantage)."""
    if len(values) == 4:
        x, y, w, h = values
        return clip(cls, x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    return clip(cls, min(values[::2]), min(values[1::2]), max(values[::2]), max(values[1::2]))


def labels(root: Path):
    for p in sorted(root.rglob("*.txt")):
        if p.parent.name == "labels":
            yield p, p.parent.parent / "images" / f"{p.stem}.jpg", p.read_text().splitlines()


def load_stairs(root: Path):
    for p, image, lines in labels(root):
        with Image.open(image) as im:
            box = stair_box(lines, *im.size)
        if box:
            yield Item(image, "escaliers", p.stem, [box])


def load_obstacles(root: Path, kept: dict[str, list[str]]):
    seen = set()
    for p, image, lines in labels(root):
        name = original_name(p)
        rows = [line.split() for line in lines if line.strip()]
        found = {OBSTACLES[r[0]] for r in rows}
        sorted_ok = all(name in kept[c] for c in found & kept.keys())
        photo = OBSTACLES_PHOTO.match(name) or any(name in names for names in kept.values())
        if name in seen or not photo or not sorted_ok:
            continue
        seen.add(name)
        boxes = [yolo_box(OBSTACLES[r[0]], list(map(float, r[1:]))) for r in rows]
        series = re.match(r"^(IMG_HOLE_\d+|IMG_BATCH_\d+|-_-_\d+|photo_)", name)
        yield Item(image, "obstacles", series[0] if series else name, [b for b in boxes if b])


def load_navigation(root: Path, rng: random.Random):
    """Entraînement seulement : des images d'une même vidéo se trouvent dans les trois parties d'origine."""
    text = next(root.rglob("data.yaml")).read_text(encoding="utf-8")
    names = [a or b for a, b in re.findall(r"'([^']*)'|\"([^\"]*)\"", re.search(r"names:\s*\[(.*?)\]", text, re.S)[1])]
    groups = collections.defaultdict(list)
    for entry in labels(root):
        groups[(entry[0].parent.parent.name, original_name(entry[0]))].append(entry)
    for (part, _), entries in sorted(groups.items()):
        if part == "train":         # trois copies modifiées par image d'origine
            entries = rng.sample(entries, -(-len(entries) // 3))
        for _, image, lines in entries:
            rows = [line.split() for line in lines if line.strip()]
            boxes = [yolo_box(NAVIGATION[names[int(r[0])]], list(map(float, r[1:])))
                     for r in rows if names[int(r[0])] in NAVIGATION]
            if boxes := [b for b in boxes if b]:
                yield Item(image, "navigation", "navigation", boxes, train_only=True)


def load_open_images(root: Path):
    with (root / "selection.csv").open(encoding="utf-8") as f:
        wanted = {(r["split"], r["image"]) for r in csv.DictReader(f)}
    boxes, groups = collections.defaultdict(list), set()
    for split in ("train", "validation", "test"):
        with (root / f"boites_{split}.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                key = (split, r["ImageID"])
                if key not in wanted or r["LabelName"] not in OPEN_IMAGES:
                    continue
                if r["IsGroupOf"] == "1" or r["IsDepiction"] == "1":
                    groups.add(key)
                elif box := clip(OPEN_IMAGES[r["LabelName"]], *(float(r[c]) for c in ("XMin", "YMin", "XMax", "YMax"))):
                    boxes[key].append(box)
    for split, image in sorted(boxes.keys() - groups):
        yield Item(root / "images" / split / f"{image}.jpg", "open-images", image, boxes[(split, image)])


def fingerprint(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        im.draft("L", (68, 64))
        g = np.asarray(im.convert("L").resize((17, 16)), dtype=np.int16)
    return np.packbits(g[:, 1:] > g[:, :-1])


def group_items(items: list[Item], prints: np.ndarray) -> list[int]:
    """Réunit les images d'une même série et celles qui se ressemblent presque entièrement."""
    parent = list(range(len(items)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first = {}
    for i, item in enumerate(items):
        parent[root(i)] = root(first.setdefault((item.source, item.series), i))
    words = np.ascontiguousarray(prints).view(np.uint64)
    for i in range(len(items)):
        distance = np.bitwise_count(words[i + 1:] ^ words[i]).sum(axis=1)
        for j in np.nonzero(distance <= SAME_IMAGE_BITS)[0]:
            parent[root(i + 1 + int(j))] = root(i)
    return [root(i) for i in range(len(items))]


def assign(items: list[Item], groups: list[int]) -> list[str]:
    """80 % train, 10 % val, 10 % test, par groupe. Un groupe qui touche une source réservée va en train."""
    train_only = {g for g, item in zip(groups, items) if item.train_only}
    names = {}
    for g, item in zip(groups, items):
        names[g] = min(names.get(g, "~"), f"{item.source}/{item.series}")
    parts = {}
    for g, name in names.items():
        n = int(hashlib.sha256(name.encode()).hexdigest(), 16) % 10
        parts[g] = "train" if g in train_only or n > 1 else ("val", "test")[n]
    return [parts[g] for g in groups]


def write(job) -> None:
    source, image, label, boxes = job
    with Image.open(source) as im:
        im = im.convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        im.save(image, quality=90)
    label.write_text("".join(
        f"{NUMBERS.index(c)} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}\n"
        for c, x1, y1, x2, y2 in boxes))


def main(data: Path) -> None:
    out = data / "prepare"
    if out.exists():
        raise SystemExit(f"{out} existe déjà : le supprimer pour reconstruire le jeu.")
    kept = json.loads((Path(__file__).parent / "tri_obstacles.json").read_text(encoding="utf-8"))
    kept = {c: names for c, names in kept.items() if not c.startswith("_")}
    raw = data / "brut"
    items = [*load_stairs(raw / "escaliers"), *load_obstacles(raw / "obstacles", kept),
             *load_navigation(raw / "navigation", random.Random(1)), *load_open_images(data / "open-images")]
    for item in items:
        item.boxes = [b for b in item.boxes if b[0] in CLASSES]
    items = [item for item in items if item.boxes]
    print(f"{len(items)} images retenues", flush=True)
    with ProcessPoolExecutor(6) as pool:
        prints = np.stack(list(pool.map(fingerprint, [i.path for i in items], chunksize=64)))
        groups = group_items(items, prints)
        parts = assign(items, groups)
        for part in ("train", "val", "test"):
            (out / "images" / part).mkdir(parents=True)
            (out / "labels" / part).mkdir(parents=True)
        jobs, rows = [], []
        counts = {p: collections.Counter() for p in ("train", "val", "test")}
        for n, (item, group, part) in enumerate(zip(items, groups, parts)):
            name = f"{item.source}_{n:05d}"
            jobs.append((item.path, out / "images" / part / f"{name}.jpg", out / "labels" / part / f"{name}.txt", item.boxes))
            rows.append((name, part, group, item.source, item.path.relative_to(data).as_posix()))
            counts[part].update(b[0] for b in item.boxes)
        list(pool.map(write, jobs, chunksize=32))
    with (out / "origine.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("image", "partie", "groupe", "source", "fichier"), *rows])
    (out / "data.yaml").write_text(
        "train: images/train\nval: images/val\ntest: images/test\nnames:\n"
        + "".join(f"  {i}: {c}\n" for i, c in enumerate(CLASSES)), encoding="utf-8")
    print("images :", dict(collections.Counter(parts)), "| groupes :", len(set(groups)))
    print(f"{'classe':16}{'train':>8}{'val':>8}{'test':>8}")
    for c in CLASSES:
        print(f"{c:16}" + "".join(f"{counts[p][c]:8}" for p in counts))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
