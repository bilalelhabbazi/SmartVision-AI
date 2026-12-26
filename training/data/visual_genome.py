"""Choisit dans Visual Genome les images de rue qui montrent bordures, cônes, barrières, trous, poubelles et poteaux.

Usage : python data/visual_genome.py <dossier v2-sources> <sortie.json>
Visual Genome (annotations CC BY 4.0) nomme les objets en texte libre : on ne garde que des noms sûrs,
et les noms ambigus (« cone », « fence », « pole »…) seulement si l'image montre une rue.
"""
import collections
import json
import re
import sys
import zipfile
from pathlib import Path

from preparer import clip

STREET = re.compile(r"\b(street|road|sidewalk|side walk|pavement|crosswalk|curb|asphalt|parking lot|traffic light)\b")
# classe -> (noms sûrs, noms acceptés seulement dans une rue)
NAMES = {
    "bordure": (r"(\w+ )?(curb|kerb|curbside)", None),
    "cone": (r"(orange |red )?(traffic|safety|construction|caution|street|road) cone|orange cone", r"cone"),
    "barriere": (r"(\w+ )?(barricade|guard ?rail)|(metal|road|traffic|concrete|street|safety) barrier",
                 r"barrier|(metal |iron |white |black )?(fence|railing)"),
    "trou": (r"pot ?hole|(sewer )?man ?hole( cover| lid)?", None),
    "poubelle": (r"(\w+ )?(trash|garbage|recycling|waste) ?(can|bin|container)|dumpster|wheelie bin", r"bin"),
    "poteau": (r"bollard|(lamp|light|street|sign) ?(post|pole)|street ?light|(utility|telephone|electric) pole",
               r"(metal |wooden |yellow |concrete |black |white )?(pole|post|pylon)"),
    "escalier": (r"(\w+ )?(stairs|staircase|stairway)|stair case|(concrete|stone|front) steps", r"steps"),
}
RULES = {c: tuple(re.compile(p) if p else None for p in ps) for c, ps in NAMES.items()}
WANTED = {"bordure", "cone", "trou", "poubelle", "barriere"}     # au moins une de ces classes par image
SAME_OBJECT_IOU = 0.5


def class_of(name: str, street: bool) -> str | None:
    for cls, (sure, in_street) in RULES.items():
        if sure.fullmatch(name) or (street and in_street and in_street.fullmatch(name)):
            return cls
    return None


def iou(a, b) -> float:
    w, h = min(a[3], b[3]) - max(a[1], b[1]), min(a[4], b[4]) - max(a[2], b[2])
    inter = max(0.0, w) * max(0.0, h)
    return inter / ((a[3] - a[1]) * (a[4] - a[2]) + (b[3] - b[1]) * (b[4] - b[2]) - inter + 1e-9)


def boxes_of(objects: list, width: int, height: int) -> list:
    """Boîtes utiles d'une image ; plusieurs personnes ont parfois annoté le même objet."""
    named = [(" ".join(o["names"]).lower().strip(), o) for o in objects]
    street = any(STREET.search(n) for n, _ in named)
    out = []
    for name, o in named:
        cls = class_of(name, street)
        box = cls and clip(cls, o["x"] / width, o["y"] / height, (o["x"] + o["w"]) / width, (o["y"] + o["h"]) / height)
        if box and all(b[0] != cls or iou(b, box) < SAME_OBJECT_IOU for b in out):
            out.append(box)
    return out


def load(path: Path):
    with zipfile.ZipFile(path) as z, z.open(z.namelist()[0]) as f:
        return json.load(f)


def main(source: Path, target: Path) -> None:
    info = {i["image_id"]: i for i in load(source / "vg_image_data.json.zip")}
    rows, counts, images = [], collections.Counter(), collections.Counter()
    for image in load(source / "vg_objects.json.zip"):
        i = info[image["image_id"]]
        boxes = boxes_of(image["objects"], i["width"], i["height"])
        if not WANTED & {b[0] for b in boxes}:
            continue
        rows.append({"id": i["image_id"], "url": i["url"], "coco": i["coco_id"],
                     "boxes": [[b[0], *(round(v, 5) for v in b[1:])] for b in boxes]})
        counts.update(b[0] for b in boxes)
        images.update({b[0] for b in boxes})
    target.write_text(json.dumps(rows), encoding="utf-8")
    print(len(rows), "images, dont", sum(r["coco"] is not None for r in rows), "aussi dans COCO")
    for c in NAMES:
        print(f"{c:10} {counts[c]:6} boîtes, {images[c]:6} images")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
