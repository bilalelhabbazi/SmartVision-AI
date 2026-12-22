"""Écrit credits.csv : auteur, licence et page d'origine de chaque image choisie.

Usage : python open_images_credits.py <dossier>    (après open_images_images.py)
La licence CC BY 2.0 demande de nommer l'auteur de chaque image utilisée ou montrée.
"""
import csv
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from open_images_annotations import BASE, EDGE, PART, read

FILES = {
    "train": "2018_04/train/train-images-boxable-with-rotation.csv",
    "validation": "2018_04/validation/validation-images-with-rotation.csv",
    "test": "2018_04/test/test-images-with-rotation.csv",
}
COLUMNS = ["image", "split", "auteur", "licence", "page"]


def part(url: str, start: int, size: int, wanted: set[bytes]) -> list[list[str]]:
    before = 1 if start else 0
    data = read(url, start - before, min(start + PART + EDGE, size) - 1)
    pos, rows = data.index(b"\n") + 1, []
    while pos < min(PART + before, len(data)):
        end = data.find(b"\n", pos)
        end = len(data) if end < 0 else end
        if data[pos:pos + 16] in wanted and data[pos + 16:pos + 17] == b",":
            # Le titre peut contenir un retour à la ligne ; les colonnes utiles sont avant lui
            r = next(csv.reader([data[pos:end].decode("utf-8", "replace")]))
            rows.append([r[0], r[1], r[6], r[4], r[3]])
        pos = end + 1
    return rows


if __name__ == "__main__":
    root = Path(sys.argv[1])
    with (root / "selection.csv").open(encoding="utf-8") as f:
        selection = list(csv.DictReader(f))
    credits = {}
    for split, path in FILES.items():
        wanted = {s["image"].encode() for s in selection if s["split"] == split}
        url = BASE + path
        size = int(urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30).headers["Content-Length"])
        with ThreadPoolExecutor(3) as pool:
            for rows in pool.map(lambda s: part(url, s, size, wanted), range(0, size, PART)):
                credits |= {(split, r[0]): r for r in rows}
        print(f"{split} : terminé", flush=True)
    with (root / "credits.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([COLUMNS, *(credits[k] for k in sorted(credits))])
    missing = [s for s in selection if (s["split"], s["image"]) not in credits]
    print(f"{len(credits)} auteurs trouvés, {len(missing)} manquant(s)")
    print("licences :", {r[3] for r in credits.values()})
    sys.exit(bool(missing))
