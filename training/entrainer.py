"""Entraîne le modèle, mesure chaque classe sur le jeu de test et exporte en ONNX.

Usage : python entrainer.py <jeu> <sortie> [--nom v1] [--epoques 60]
Si Colab coupe la session, relancer la même commande : l'entraînement reprend où il s'est arrêté,
à condition que <sortie> soit sur Google Drive.
"""
import argparse
import csv
import json
import shutil
from pathlib import Path


def train(args, data: Path, run: Path) -> Path:
    from ultralytics import YOLO

    best, last, finished = run / "weights" / "best.pt", run / "weights" / "last.pt", run / "termine.json"
    if finished.exists():
        print("Entraînement déjà terminé.")
        return best
    if last.exists():
        print("Reprise de l'entraînement.")
        YOLO(last).train(resume=True)
    else:
        YOLO(args.modele).train(
            data=str(data), epochs=args.epoques, imgsz=args.taille, batch=args.lot, patience=15,
            project=str(run.parent), name=run.name, exist_ok=True, seed=0, workers=args.workers, plots=args.graphiques)
    finished.write_text(json.dumps({k: str(v) for k, v in vars(args).items()}, ensure_ascii=False, indent=2))
    return best


def evaluate(weights: Path, data: Path, args, run: Path, name: str = "test") -> None:
    from ultralytics import YOLO

    m = YOLO(weights).val(data=str(data), split="test", imgsz=args.taille, batch=max(1, args.lot), workers=args.workers,
                          project=str(run), name=name, exist_ok=True, plots=args.graphiques)
    rows = []
    for k, c in enumerate(m.box.ap_class_index):
        p, r, ap50, ap = m.box.class_result(k)
        rows.append((m.names[int(c)], int(m.nt_per_class[int(c)]), *(round(float(v), 3) for v in (p, r, ap50, ap))))
    with (run / f"{name}_par_classe.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("classe", "objets", "precision", "rappel", "mAP50", "mAP50-95"), *rows])
    print(f"\n--- {name} ---\n{'classe':16}{'objets':>8}{'précision':>11}{'rappel':>8}{'mAP50':>8}")
    for name, n, p, r, ap50, _ in rows:
        print(f"{name:16}{n:8}{p:11.3f}{r:8.3f}{ap50:8.3f}")
    print(f"mAP50 moyenne : {m.box.map50:.3f}")


def main() -> None:
    from ultralytics import YOLO

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("jeu", type=Path)
    parser.add_argument("sortie", type=Path)
    parser.add_argument("--nom", default="v1")
    parser.add_argument("--modele", default="yolo11n.pt")
    parser.add_argument("--epoques", type=int, default=60)
    parser.add_argument("--taille", type=int, default=640)
    parser.add_argument("--lot", type=int, default=32)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--graphiques", action=argparse.BooleanOptionalAction, default=True)
    args = parser.parse_args()

    run = (args.sortie / args.nom).resolve()
    run.mkdir(parents=True, exist_ok=True)
    # Ultralytics lit « path » : l'écrire ici évite de dépendre du dossier courant
    data = run / "data.yaml"
    data.write_text(f"path: {args.jeu.resolve().as_posix()}\n" + (args.jeu / "data.yaml").read_text(encoding="utf-8"),
                    encoding="utf-8")
    best = train(args, data, run)
    evaluate(best, data, args, run)
    # Photos prises à pied dans la rue : le résultat le plus proche de l'usage réel
    street = sorted(p for s in ("oaodd", "macao") for p in (args.jeu / "images/test").resolve().glob(f"{s}_*.jpg"))
    if street:
        (run / "test_rue.txt").write_text("\n".join(map(str, street)))
        lines = [f"test: {(run / 'test_rue.txt').as_posix()}" if line.startswith("test:") else line
                 for line in data.read_text(encoding="utf-8").splitlines()]
        (run / "data_rue.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        evaluate(best, run / "data_rue.yaml", args, run, "test_rue")
    # Taille libre : le service IA analyse les photos en 640 et le direct en 512 avec le même fichier
    onnx = YOLO(best).export(format="onnx", imgsz=args.taille, dynamic=True, opset=17, simplify=True)
    shutil.copy(onnx, run / f"smartvision-{args.nom}.onnx")
    print("Modèle prêt :", run / f"smartvision-{args.nom}.onnx")


if __name__ == "__main__":
    main()
