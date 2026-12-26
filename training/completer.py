"""Ajoute les objets visibles mais non annotés, avec un grand modèle.

Usage : python completer.py <jeu>                       objets COCO, avec yolo11x
        python completer.py <jeu> --maitre best.pt      nos classes, avec le modèle maître
Chaque jeu public n'annote que ses propres classes : une bordure dans une photo de poubelle n'y est pas
marquée. Sans cette étape, le modèle apprendrait à l'ignorer.
Les annotations existantes ne changent pas ; relancer la commande n'ajoute pas de doublon.
Le maître ne touche qu'à l'entraînement : val et test gardent des annotations humaines pour nos classes.
"""
import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "data"))
from classes_v2 import CLASSES, COCO_NAMES

MIN_CONF = 0.5
SAME_OBJECT_IOU = 0.5


def iou(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    inter = max(0.0, w) * max(0.0, h)
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


def read(path: Path) -> list[tuple]:
    out = []
    for line in path.read_text().splitlines():
        x, y, w, h = map(float, line.split()[1:])
        out.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
    return out


def additions(existing: list[tuple], found: list[tuple[str, tuple]]) -> list[tuple[str, tuple]]:
    """Objets trouvés qui ne recouvrent aucune annotation, humaine ou déjà ajoutée."""
    kept, seen = [], list(existing)
    for cls, box in found:
        if all(iou(box, other) < SAME_OBJECT_IOU for other in seen):
            kept.append((cls, box))
            seen.append(box)
    return kept


def images_for(dataset: Path, master: bool) -> list[Path]:
    if master:
        return sorted(dataset.glob("images/train/*.jpg"))
    # Les images COCO sont déjà annotées entièrement pour ces classes
    return sorted(p for p in dataset.glob("images/*/*.jpg") if not p.name.startswith("coco_"))


def main() -> None:
    from ultralytics import YOLO

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("jeu", type=Path)
    parser.add_argument("--modele", default="yolo11x.pt")
    parser.add_argument("--maitre", type=Path)
    parser.add_argument("--lot", type=int, default=16)
    args = parser.parse_args()
    images = images_for(args.jeu, bool(args.maitre))
    model = YOLO(args.maitre or args.modele)
    if args.maitre:
        names = {i: n for i, n in model.names.items() if n in CLASSES and n not in COCO_NAMES.values()}
    else:
        names = {i: COCO_NAMES[n] for i, n in model.names.items() if n in COCO_NAMES}
    added = collections.Counter()
    for start in range(0, len(images), args.lot):
        batch = images[start:start + args.lot]
        for path, r in zip(batch, model.predict([str(p) for p in batch], conf=MIN_CONF, classes=list(names), verbose=False)):
            label = args.jeu / "labels" / path.parent.name / f"{path.stem}.txt"
            found = [(names[int(c)], tuple(b)) for c, b in zip(r.boxes.cls.tolist(), r.boxes.xyxyn.tolist())]
            new = additions(read(label), found)
            with label.open("a") as f:
                for cls, (x1, y1, x2, y2) in new:
                    f.write(f"{CLASSES.index(cls)} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}\n")
                    added[cls] += 1
        if start // args.lot % 50 == 0:
            print(f"  {start + len(batch)} / {len(images)}", flush=True)
    for cache in args.jeu.glob("labels/*.cache"):       # index d'Ultralytics, périmé
        cache.unlink()
    print("objets ajoutés :", dict(added.most_common()))


if __name__ == "__main__":
    main()
