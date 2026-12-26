"""Prépare les ajouts du jeu v2 : photos de trottoirs OAODD et Macao, et cônes laissés de côté dans la v1.

Usage : python data/rues.py <dossier data>      Résultat : <dossier data>/ajouts-v2
Attend dans <dossier data>/v2-sources les deux archives Zenodo et vg_selection.json (visual_genome.py).
"""
import collections
import csv
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from classes_v2 import CLASSES
from preparer import NAVIGATION, Item, assign, clip, fingerprint, group_items, write, yolo_box

MD5 = {"OAODD.zip": "2b71b9dc2324a24f5bca13be501cfc79", "macao.zip": "333cbca91964a1ff2277b6a37efd8136"}
# D'après les images : « chair » montre des bancs, « sidewalk » entoure la bordure, « hole » compte aussi les
# plaques d'égout. « obstacle » mélange murets, grilles et poteaux, « tree » n'est que du feuillage : ignorés.
OAODD_NAMES = ["car", "chair", "hole", "obstacle", "person", "sidewalk", "stairs", "trash", "tree"]
OAODD = {"car": "voiture", "chair": "banc", "hole": "trou", "person": "personne", "sidewalk": "bordure",
         "stairs": "escalier", "trash": "poubelle"}
MACAO = {"pillar": "poteau", "fence_short": "barriere", "fence_long": "barriere"}


def series_of(name: str) -> str:
    """Images d'une même vidéo ou d'un même envoi : à garder dans la même partie."""
    if photo := re.match(r"photo_(\d+)", name):
        return f"photo_{int(photo[1]) // 10}"
    if "frame" in name:
        video = re.search(r"\((\d+)\)", name)
        return re.sub(r"\d+", "", re.sub(r"\(\d+\)", "", name)) + (video[1] if video else "")
    return name


def load_oaodd(root: Path):
    images = {(p.parent.parent.name, p.stem): p for p in root.glob("OAODD/*/images/*")}
    seen = set()
    for label in sorted(root.glob("OAODD/*/labels/*.txt")):
        name = label.stem.split(".rf.")[0]
        if name in seen:
            continue
        seen.add(name)
        rows = [line.split() for line in label.read_text().splitlines() if line.strip()]
        boxes = [yolo_box(OAODD[OAODD_NAMES[int(r[0])]], list(map(float, r[1:]))) for r in rows
                 if OAODD_NAMES[int(r[0])] in OAODD]
        # Sans boîte, l'image reste utile : elle apprend qu'un sol carrelé n'est pas un escalier
        yield Item(images[label.parent.parent.name, label.stem], "oaodd", series_of(name), [b for b in boxes if b])


def load_macao(root: Path):
    for label in sorted(root.glob("*/labels/*.xml")):
        tree = ET.parse(label)
        w, h = (float(tree.findtext(f"size/{k}")) for k in ("width", "height"))
        boxes = []
        for o in tree.iter("object"):
            x1, y1, x2, y2 = (float(o.findtext(f"bndbox/{k}")) for k in ("xmin", "ymin", "xmax", "ymax"))
            boxes.append(clip(MACAO[o.findtext("name")], x1 / w, y1 / h, x2 / w, y2 / h))
        number = int(re.search(r"\d+", label.stem)[0])
        yield Item(label.parent.parent / "images" / f"{label.stem}.jpeg", "macao", f"{number // 10}", [b for b in boxes if b])


def cones_v1(data: Path) -> dict:
    """La v1 a retiré les cônes des images « navigation » : les remettre."""
    text = next((data / "brut/navigation").rglob("data.yaml")).read_text(encoding="utf-8")
    names = re.findall(r"'([^']+)'", text[text.index("names"):])
    out = {}
    with (data / "prepare/origine.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["source"] != "navigation":
                continue
            image = data / r["fichier"]
            rows = [line.split() for line in (image.parent.parent / "labels" / f"{image.stem}.txt").read_text().splitlines()]
            boxes = [yolo_box("cone", list(map(float, q[1:]))) for q in rows
                     if q and NAVIGATION.get(names[int(q[0])]) == "cone"]
            if boxes := [b for b in boxes if b]:
                out[r["image"]] = boxes
    return out


def main(data: Path) -> None:
    source, out = data / "v2-sources", data / "ajouts-v2"
    if out.exists():
        raise SystemExit(f"{out} existe déjà : le supprimer pour reconstruire les ajouts.")
    with tempfile.TemporaryDirectory() as tmp:
        for name, md5 in MD5.items():
            content = (source / name).read_bytes()
            if hashlib.md5(content).hexdigest() != md5:
                raise SystemExit(f"{name} est incomplet ou modifié : le télécharger à nouveau.")
            zipfile.ZipFile(io.BytesIO(content)).extractall(tmp)
        items = [*load_oaodd(Path(tmp)), *load_macao(Path(tmp))]
        for part in ("train", "val", "test"):
            (out / "images" / part).mkdir(parents=True)
            (out / "labels" / part).mkdir(parents=True)
        with ProcessPoolExecutor(6) as pool:
            groups = group_items(items, np.stack(list(pool.map(fingerprint, [i.path for i in items], chunksize=32))))
            parts = assign(items, groups)
            jobs, counts = [], collections.defaultdict(collections.Counter)
            for n, (item, part) in enumerate(zip(items, parts)):
                name = f"{item.source}_{n:05d}"
                jobs.append((item.path, out / "images" / part / f"{name}.jpg", out / "labels" / part / f"{name}.txt", item.boxes))
                counts[item.source, part].update(["images", *(b[0] for b in item.boxes)])
            list(pool.map(write, jobs, chunksize=16))
    cones = cones_v1(data)
    (out / "cones_v1.json").write_text(json.dumps(cones))
    shutil.copy(source / "vg_selection.json", out)
    print("groupes :", len(set(groups)), "| le plus grand :", max(collections.Counter(groups).values()))
    print("cônes retrouvés :", sum(map(len, cones.values())), "dans", len(cones), "images")
    for key in sorted(counts):
        print(*key, {c: counts[key][c] for c in ["images", *CLASSES] if counts[key][c]})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
