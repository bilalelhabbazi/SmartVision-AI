"""Lit les annotations d'Open Images et garde les boîtes des classes utiles au projet.

Usage : python open_images_annotations.py <dossier de sortie>
Le fichier d'entraînement dépasse 2 Go : il est lu en morceaux parallèles et jamais enregistré entier.
"""
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://storage.googleapis.com/openimages/"
FILES = {
    "train": "v6/oidv6-train-annotations-bbox.csv",
    "validation": "v5/validation-annotations-bbox.csv",
    "test": "v5/test-annotations-bbox.csv",
}
LABELS = ["/m/01lynh", "/m/02dgv", "/m/033rq4", "/m/07j7r", "/m/0bjyj5"]  # Stairs, Door, Street light, Tree, Waste container
LINE = re.compile(rb"^[0-9a-f]{16},[^,\n]*,(?:" + b"|".join(l.encode() for l in LABELS) + rb"),[^\n]*$", re.M)
PART = 64 * 1024 * 1024
EDGE = 4096     # dépasse la fin du morceau, pour finir la dernière ligne


def read(url: str, start: int, end: int) -> bytes:
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
            data = urllib.request.urlopen(req, timeout=60).read()
            if len(data) == end - start + 1:
                return data
        except OSError as e:
            print("  nouvelle tentative :", e, flush=True)
        time.sleep(2 * (attempt + 1))
    raise SystemExit(f"Lecture impossible à {start}")


def part(url: str, start: int, size: int) -> list[bytes]:
    """Lignes utiles qui commencent dans [start, start + PART)."""
    before = 1 if start else 0
    data = read(url, start - before, min(start + PART + EDGE, size) - 1)
    first = data.index(b"\n") + 1       # saute l'en-tête, ou la fin de la ligne précédente
    limit = PART + before
    return [m.group() for m in LINE.finditer(data, first) if m.start() < limit]


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for split, path in FILES.items():
        url = BASE + path
        head = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30)
        size = int(head.headers["Content-Length"])
        header = read(url, 0, 1000).split(b"\n")[0]
        with ThreadPoolExecutor(4) as pool:
            parts = list(pool.map(lambda s: part(url, s, size), range(0, size, PART)))
        rows = [r for p in parts for r in p]
        (out / f"boites_{split}.csv").write_bytes(b"\n".join([header, *rows]) + b"\n")
        print(f"{split} : {size / 1e6:.0f} Mo lus, {len(rows)} boîtes gardées", flush=True)
