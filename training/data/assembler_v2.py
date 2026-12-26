"""Assemble le jeu v2 sur Colab : jeu v1 complété + ajouts préparés + COCO + Visual Genome.

Usage : python data/assembler_v2.py <jeu v1> <ajouts v2>       Le jeu v1 est modifié sur place.
"""
import argparse
import collections
import csv
import hashlib
import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import coco
from classes_v2 import CLASSES

PARTS = ("train", "val", "test")
REPEAT_BOLLARDS = 4     # peu d'images de potelets vus de près : elles comptent plusieurs fois
MAX_FAILED = 0.02       # part d'images Visual Genome qui peuvent manquer


def part_of(image_id: int) -> str:
    n = int(hashlib.sha256(f"vg/{image_id}".encode()).hexdigest(), 16) % 10
    return ("val", "test")[n] if n < 2 else "train"


def lines_of(boxes: list) -> str:
    return "".join(f"{CLASSES.index(c)} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}\n"
                   for c, x1, y1, x2, y2 in boxes)


def remove(dataset: Path, prefix: str) -> int:
    images = list(dataset.glob(f"images/*/{prefix}_*.jpg"))
    for p in images:
        p.unlink()
        (dataset / "labels" / p.parent.name / f"{p.stem}.txt").unlink()
    return len(images)


def add_prepared(dataset: Path, extra: Path) -> None:
    for part in PARTS:
        for image in sorted((extra / "images" / part).glob("*.jpg")):
            label = extra / "labels" / part / f"{image.stem}.txt"
            copies = REPEAT_BOLLARDS if part == "train" and image.name.startswith("macao_") else 1
            for n in range(copies):
                name = f"{image.stem}_{n}" if copies > 1 else image.stem
                shutil.copy(image, dataset / "images" / part / f"{name}.jpg")
                shutil.copy(label, dataset / "labels" / part / f"{name}.txt")
    # Cônes laissés de côté dans le jeu v1
    for name, boxes in json.loads((extra / "cones_v1.json").read_text()).items():
        label = dataset / "labels/train" / f"{name}.txt"
        if label.exists() and (new := lines_of(boxes)) not in (old := label.read_text()):
            label.write_text(old + new)


def add_visual_genome(dataset: Path, rows: list) -> None:
    """Une image présente aussi dans COCO reçoit les boîtes en plus ; les autres sont téléchargées."""
    known = {p.stem: p.parent.name for p in dataset.glob("images/*/coco_*.jpg")}
    merged, wanted = 0, []
    for r in rows:
        if r["coco"] is None:
            wanted.append(r)
        elif part := known.get(f"coco_{r['coco']:012d}"):
            with (dataset / "labels" / part / f"coco_{r['coco']:012d}.txt").open("a") as f:
                f.write(lines_of(r["boxes"]))
            merged += 1
        # Sinon l'image n'est pas sous licence libre dans COCO : on ne la prend pas

    def save(r: dict):
        part, name = part_of(r["id"]), f"vg_{r['id']}"
        image = dataset / "images" / part / f"{name}.jpg"
        try:
            content = coco.fetch(r["url"].replace("http://", "https://"))
        except OSError:
            return None
        image.write_bytes(content)
        (dataset / "labels" / part / f"{name}.txt").write_text(lines_of(r["boxes"]))
        return name, part, "Visual Genome", r["url"]

    with ThreadPoolExecutor(12) as pool:
        saved = [s for s in pool.map(save, wanted) if s]
    if len(saved) < (1 - MAX_FAILED) * len(wanted):
        raise SystemExit(f"Visual Genome : seulement {len(saved)} images sur {len(wanted)}. Relancer plus tard.")
    with (dataset / "visual_genome.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("image", "partie", "source", "page"), *saved])
    print(f"Visual Genome : {len(saved)} images ajoutées, {merged} images COCO enrichies", flush=True)


def summary(dataset: Path) -> None:
    counts = {p: collections.Counter() for p in PARTS}
    for part in PARTS:
        images = {p.stem for p in (dataset / "images" / part).glob("*.jpg")}
        labels = {p.stem: p for p in (dataset / "labels" / part).glob("*.txt")}
        if images != labels.keys():
            raise SystemExit(f"{part} : {len(images ^ labels.keys())} images sans annotation ou l'inverse.")
        for p in labels.values():
            counts[part].update(int(line.split()[0]) for line in p.read_text().splitlines())
        print(part, len(images), "images")
    print(f"{'classe':16}" + "".join(f"{p:>8}" for p in PARTS))
    for i, c in enumerate(CLASSES):
        print(f"{c:16}" + "".join(f"{counts[p][i]:8}" for p in PARTS))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("jeu", type=Path)
    parser.add_argument("ajouts", type=Path)
    parser.add_argument("--par-classe", type=int, default=100_000, help="images COCO par classe (essais)")
    parser.add_argument("--vg", type=int, help="nombre d'images Visual Genome (essais)")
    parser.add_argument("--partie", nargs="+", default=["train", "val"])
    args = parser.parse_args()
    # « obstacles » : origine des photos non confirmée ; « coco » : remplacé par toutes les images libres
    print("retirées :", {s: remove(args.jeu, s) for s in ("obstacles", "coco", "vg", "oaodd", "macao")}, flush=True)
    add_prepared(args.jeu, args.ajouts)
    coco.main([str(args.jeu), "--par-classe", str(args.par_classe), "--partie", *args.partie])
    add_visual_genome(args.jeu, json.loads((args.ajouts / "vg_selection.json").read_text())[:args.vg])
    (args.jeu / "data.yaml").write_text(
        "train: images/train\nval: images/val\ntest: images/test\nnames:\n"
        + "".join(f"  {i}: {c}\n" for i, c in enumerate(CLASSES)), encoding="utf-8")
    summary(args.jeu)


if __name__ == "__main__":
    main()
