"""Regroupe les ajouts v2 et les scripts dans une archive à déposer sur Google Drive.

Usage : python data/archiver.py <dossier data>      Résultat : <dossier data>/smartvision-ajouts-v2.zip
"""
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPTS = ["data/classes_v2.py", "data/preparer.py", "data/coco.py", "data/assembler_v2.py",
           "completer.py", "entrainer.py", "requirements.txt"]

if __name__ == "__main__":
    data, code = Path(sys.argv[1]), Path(__file__).parents[1]
    target = data / "smartvision-ajouts-v2.zip"
    tmp = target.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:      # les JPEG ne se compressent plus
        for name in SCRIPTS:
            z.write(code / name, Path("training") / name)
        files = sorted(p for p in (data / "ajouts-v2").rglob("*.*") if p.is_file())
        with ThreadPoolExecutor(24) as pool:        # lecture parallèle : beaucoup de petits fichiers
            for start in range(0, len(files), 500):
                part = files[start:start + 500]
                for p, content in zip(part, pool.map(Path.read_bytes, part)):
                    z.writestr((Path("ajouts-v2") / p.relative_to(data / "ajouts-v2")).as_posix(), content)
    size = tmp.stat().st_size       # avant de renommer : un volume Windows affiche le nouveau nom avec retard
    tmp.replace(target)
    print(f"{target.name} : {size / 1e6:.0f} Mo")
