"""Mesure une version du modèle sur les images de test de la v1, communes à toutes les versions.

Usage : python comparer.py <jeu v1> <dossier resultats> <nom>
Résultat : <dossier resultats>/<nom>/test_commun_par_classe.csv

Seules escalier, poteau, porte et poubelle comptent : les autres classes ne sont pas annotées partout dans ce jeu.
"""
import csv
import sys
import tempfile
from pathlib import Path

CLASSES = ("escalier", "poteau", "porte", "poubelle")


def main(jeu: Path, run: Path) -> None:
    from ultralytics import YOLO

    model = YOLO(run / "weights/best.pt")
    ids = [i for i, name in model.names.items() if name in CLASSES]
    # Les images « obstacles », d'origine non confirmée, ne sont plus utilisées
    images = [p for p in sorted((jeu / "images/test").glob("*.jpg")) if not p.name.startswith("obstacles_")]
    with tempfile.TemporaryDirectory() as tmp:
        liste, data = Path(tmp) / "test.txt", Path(tmp) / "data.yaml"
        liste.write_text("\n".join(map(str, images)))
        noms = "\n".join(f"  {i}: {n}" for i, n in model.names.items())
        data.write_text(f"train: {liste}\nval: {liste}\ntest: {liste}\nnames:\n{noms}\n", encoding="utf-8")
        m = model.val(data=str(data), split="test", imgsz=640, batch=8, workers=0, classes=ids, plots=False, project=tmp)
    rows = [(model.names[int(c)], int(m.nt_per_class[int(c)]), *(round(float(v), 3) for v in m.box.class_result(k)))
            for k, c in enumerate(m.box.ap_class_index)]
    assert {r[0] for r in rows} == set(CLASSES), rows
    with (run / "test_commun_par_classe.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("classe", "objets", "precision", "rappel", "mAP50", "mAP50-95"), *rows])
    print(run.name, len(images), "images", rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) / sys.argv[3])
