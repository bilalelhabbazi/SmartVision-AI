"""Ajoute des images COCO 2017 au jeu préparé, pour que le modèle garde ses 14 classes actuelles.

Usage : python data/coco.py <jeu> [--par-classe 1000] [--partie train val]
À lancer sur Colab, après preparer.py. Seules les images sous licence libre sont prises :
CC BY, CC BY-SA, sans droits connus, gouvernement américain. Origine : coco.csv.
"""
import argparse
import collections
import csv
import io
import json
import random
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from preparer import CLASSES, clip

SITE = "http://images.cocodataset.org"
LICENCES = {4: "CC BY 2.0", 5: "CC BY-SA 2.0", 7: "Sans droits connus", 8: "Gouvernement américain"}
NAMES = {"car": "voiture", "bus": "bus", "truck": "camion", "motorcycle": "moto", "bicycle": "velo",
         "fire hydrant": "borne_incendie", "parking meter": "horodateur", "person": "personne", "dog": "chien",
         "bench": "banc", "chair": "chaise", "dining table": "table", "suitcase": "valise", "potted plant": "plante"}


def fetch(url: str, headers: dict | None = None) -> bytes:
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=60) as r:
                data = r.read()
                if int(r.headers["Content-Length"]) == len(data):
                    return data
        except OSError as e:
            if attempt == 4:
                raise
            print("  nouvelle tentative :", e, flush=True)
        time.sleep(1 + 2 * attempt)
    raise OSError(f"Lecture incomplète : {url}")


class RemoteFile(io.RawIOBase):
    """Fichier distant lu par morceaux : évite de télécharger toute l'archive d'annotations."""

    def __init__(self, url: str):
        self.url, self.pos = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            self.size = int(r.headers["Content-Length"])

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buffer):
        n = min(len(buffer), self.size - self.pos)
        if n <= 0:
            return 0
        buffer[:n] = fetch(self.url, {"Range": f"bytes={self.pos}-{self.pos + n - 1}"})
        self.pos += n
        return n


def annotations(split: str) -> dict:
    remote = io.BufferedReader(RemoteFile(f"{SITE}/annotations/annotations_trainval2017.zip"), 8 << 20)
    with zipfile.ZipFile(remote) as z, z.open(f"annotations/instances_{split}2017.json") as f:
        return json.load(f)


def usable(data: dict) -> dict[int, tuple[dict, list]]:
    """Images sous licence libre, avec toutes leurs boîtes utiles. Écarte celles annotées par foule."""
    ids = {c["id"]: NAMES[c["name"]] for c in data["categories"] if c["name"] in NAMES}
    images = {i["id"]: i for i in data["images"] if i["license"] in LICENCES}
    boxes, crowds = collections.defaultdict(list), set()
    for a in data["annotations"]:
        image = images.get(a["image_id"])
        if image is None or a["category_id"] not in ids:
            continue
        if a["iscrowd"]:
            crowds.add(a["image_id"])
            continue
        x, y, w, h = a["bbox"]
        if box := clip(ids[a["category_id"]], x / image["width"], y / image["height"],
                       (x + w) / image["width"], (y + h) / image["height"]):
            boxes[a["image_id"]].append(box)
    return {i: (images[i], b) for i, b in boxes.items() if i not in crowds}


def choose(images: dict, per_class: int) -> list[int]:
    """Commence par les classes rares ; une image compte pour toutes les classes qu'elle montre."""
    by_class = collections.defaultdict(list)
    for i, (_, boxes) in sorted(images.items()):
        for c in {b[0] for b in boxes}:
            by_class[c].append(i)
    rng, chosen = random.Random(1), set()
    for c in sorted(by_class, key=lambda c: (len(by_class[c]), c)):
        rest = [i for i in by_class[c] if i not in chosen]
        missing = per_class - (len(by_class[c]) - len(rest))
        chosen.update(rng.sample(rest, max(0, min(missing, len(rest)))))
    return sorted(chosen)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("jeu", type=Path)
    parser.add_argument("--par-classe", type=int, default=1000)
    parser.add_argument("--partie", nargs="+", choices=("train", "val"), default=["train", "val"])
    args = parser.parse_args()
    rows = []
    for split in args.partie:
        images = usable(annotations(split))
        # val2017 sert à la validation et au test : le modèle de départ ne l'a jamais vu
        chosen = choose(images, args.par_classe if split == "train" else max(1, args.par_classe // 5))
        counts = collections.Counter(b[0] for i in chosen for b in images[i][1])
        print(f"{split} : {len(chosen)} images sur {len(images)} libres |", dict(counts.most_common()), flush=True)

        def save(i: int) -> tuple:
            info, boxes = images[i]
            part = "train" if split == "train" else ("val", "test")[i % 2]
            name = f"coco_{i:012d}"
            target = args.jeu / "images" / part / f"{name}.jpg"
            if not target.exists():
                tmp = target.with_suffix(".part")
                tmp.write_bytes(fetch(f"{SITE}/{split}2017/{info['file_name']}"))
                tmp.replace(target)
            (args.jeu / "labels" / part / f"{name}.txt").write_text("".join(
                f"{CLASSES.index(c)} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}\n"
                for c, x1, y1, x2, y2 in boxes))
            return name, part, LICENCES[info["license"]], info["flickr_url"]

        with ThreadPoolExecutor(16) as pool:
            rows += pool.map(save, chosen)
    with (args.jeu / "coco.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("image", "partie", "licence", "page"), *rows])


if __name__ == "__main__":
    sys.exit(main())
