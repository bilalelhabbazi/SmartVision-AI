"""Enregistre les entraînements terminés dans MLflow : réglages, courbes, scores par classe et modèle.

Usage : python enregistrer.py <dossier resultats> [--production NOM]
Un entraînement déjà enregistré est ignoré : la commande peut être relancée sans créer de doublon.
"""
import argparse
import csv
import json
import re
from pathlib import Path

EXPERIENCE = "smartvision-detection"
MODELE = "smartvision"
REGLAGES = ("model", "epochs", "batch", "imgsz", "optimizer", "patience", "close_mosaic", "seed")
# Le test final d'un entraînement dépend de son jeu : le nom de la mesure le dit, pour ne pas comparer
# deux jeux différents. Seul « test_commun » (comparer.py) permet de comparer toutes les versions.
TESTS = {"test_par_classe.csv": "test_jeu_{jeu}", "test_rue_par_classe.csv": "test_rue_{jeu}",
         "test_commun_par_classe.csv": "test_commun"}
MESURES = ("precision", "rappel", "mAP50", "mAP50-95")


def lire_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [{k.strip(): v.strip() for k, v in row.items()} for row in csv.DictReader(f)]


def reglages(run: Path) -> dict[str, str]:
    lignes = (li.split(": ", 1) for li in (run / "args.yaml").read_text(encoding="utf-8").splitlines() if ": " in li)
    valeurs = {k: v.strip().strip('"') for k, v in lignes}
    # Après une reprise, args.yaml cite last.pt : le modèle de départ est dans termine.json
    valeurs["model"] = json.loads((run / "termine.json").read_text(encoding="utf-8"))["modele"]
    return {k: valeurs[k] for k in REGLAGES if k in valeurs}


def courbes(run: Path) -> list[tuple[str, float, int]]:
    """(mesure, valeur, époque). MLflow refuse les parenthèses de « metrics/mAP50(B) »."""
    return [(re.sub(r"\(B\)", "", k).replace("metrics/", "val/"), float(v), int(row["epoch"]))
            for row in lire_csv(run / "results.csv") for k, v in row.items()
            if k.startswith(("train/", "val/", "metrics/"))]


def scores(run: Path, jeu: str) -> dict[str, float]:
    out = {}
    for fichier, prefixe in TESTS.items():
        if not (run / fichier).exists():
            continue
        rows, prefixe = lire_csv(run / fichier), prefixe.format(jeu=jeu)
        for m in MESURES:
            out |= {f"{prefixe}/{m}/{r['classe']}": float(r[m]) for r in rows}
            out[f"{prefixe}/{m}/moyenne"] = sum(float(r[m]) for r in rows) / len(rows)
    return out


def termines(resultats: Path) -> list[Path]:
    """Un entraînement arrêté en route n'a pas de fichier termine.json."""
    return sorted(p.parent for p in resultats.glob("*/termine.json"))


def enregistrer(client, experience: str, run: Path) -> None:
    import mlflow
    from mlflow.entities import Metric, Param, RunTag

    jeu = run.name.split("-")[0]                    # v2-s : modèle « s » entraîné sur le jeu v2
    mesures = courbes(run)
    epoques = max(e for *_, e in mesures)
    classes = sum(bool(re.match(r"\s+\d+: ", li)) for li in (run / "data.yaml").read_text(encoding="utf-8").splitlines())
    with mlflow.start_run(experiment_id=experience, run_name=run.name) as r:
        id_ = r.info.run_id
        params = reglages(run) | {"jeu": jeu, "classes": classes, "epoques_faites": epoques}
        client.log_batch(id_, params=[Param(k, str(v)) for k, v in params.items()], tags=[RunTag("jeu", jeu)])
        tout = [Metric(k, v, 0, e) for k, v, e in mesures] + [Metric(k, v, 0, 0) for k, v in scores(run, jeu).items()]
        for i in range(0, len(tout), 1000):
            client.log_batch(id_, metrics=tout[i:i + 1000])
        # Les aperçus .jpg montrent des photos du jeu : ils restent dans le dossier des résultats
        for f in sorted(p for p in run.rglob("*") if p.suffix in {".csv", ".svg", ".yaml"} or p == run / "termine.json"):
            mlflow.log_artifact(str(f), f.parent.relative_to(run).as_posix() if f.parent != run else None)
        for f in (run / "weights/best.pt", run / f"smartvision-{run.name}.onnx"):
            mlflow.log_artifact(str(f), "modele")
        version = client.create_model_version(MODELE, f"{r.info.artifact_uri}/modele", id_, tags={"nom": run.name})
    print(f"{run.name} : {len(tout)} mesures, {MODELE} version {version.version}")


def main() -> None:
    import mlflow
    from mlflow.exceptions import MlflowException

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("resultats", type=Path)
    ap.add_argument("--production", help="nom de l'entraînement utilisé par l'application")
    args = ap.parse_args()

    client = mlflow.MlflowClient()                  # adresse lue dans MLFLOW_TRACKING_URI
    experience = mlflow.set_experiment(EXPERIENCE).experiment_id
    try:
        client.get_registered_model(MODELE)
    except MlflowException:
        client.create_registered_model(MODELE, description="Détection d'obstacles SmartVision")
    faits = {v.tags.get("nom"): v.version for v in client.search_model_versions(f"name='{MODELE}'")}
    for run in termines(args.resultats):
        if run.name in faits:
            print(f"{run.name} : déjà enregistré (version {faits[run.name]})")
        else:
            enregistrer(client, experience, run)
    if args.production:
        faits = {v.tags.get("nom"): v.version for v in client.search_model_versions(f"name='{MODELE}'")}
        client.set_registered_model_alias(MODELE, "production", faits[args.production])
        print(f"production : {args.production} (version {faits[args.production]})")


if __name__ == "__main__":
    main()
