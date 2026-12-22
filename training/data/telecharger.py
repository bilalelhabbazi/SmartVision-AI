"""Télécharge les jeux de données publics de sources.json et vérifie chaque fichier.

Usage : python telecharger.py <dossier de sortie> [identifiant ...]
Un jeu déjà vérifié est ignoré. Aucune bibliothèque à installer.
"""
import hashlib
import json
import shutil
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

API = "https://data.mendeley.com/public-api"
SOURCES = json.loads((Path(__file__).parent / "sources.json").read_text(encoding="utf-8"))


def fetch(url: str, timeout: int = 120):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-urllib"}), timeout=timeout)


def retry(action, attempts: int = 4):
    for i in range(attempts):
        try:
            return action()
        except OSError as e:
            if i == attempts - 1:
                raise
            print(f"  nouvelle tentative après : {e}", flush=True)
            time.sleep(3 * (i + 1))


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(source: dict, out: Path) -> None:
    target = out / source["dossier"]
    done = target / "VERIFIE.json"
    if done.exists():
        print(f"{source['dossier']} : déjà présent")
        return
    print(f"{source['dossier']} : {source['nom']}", flush=True)
    info = retry(lambda: json.load(fetch(f"{API}/datasets/{source['id']}")))
    licence = info["data_licence"]["short_name"]
    if licence != source["licence"] or info["version"] != source["version"]:
        raise SystemExit(f"Licence ou version inattendue : {licence}, version {info['version']}")
    expected = [f["content_details"]["sha256_hash"] for f in info["files"]]

    archive = out / f"{source['id']}.zip"

    def get():
        with fetch(f"{API}/zip/{source['id']}/download/{source['version']}") as r, archive.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        if not zipfile.is_zipfile(archive):
            raise OSError("archive incomplète")

    retry(get)
    print(f"  archive : {archive.stat().st_size / 1e6:.0f} Mo", flush=True)

    root = target.resolve()
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():     # refuse un chemin qui sortirait du dossier
            if not (root / member.filename).resolve().is_relative_to(root):
                raise SystemExit(f"Chemin suspect dans l'archive : {member.filename}")
        z.extractall(target)
    found = {sha256(p) for p in target.rglob("*") if p.is_file()}
    missing = [h for h in expected if h not in found]
    if missing:
        raise SystemExit(f"  {len(missing)} fichier(s) absent(s) ou abîmé(s) sur {len(expected)}")
    done.write_text(json.dumps(source | {"fichiers": len(expected)}, ensure_ascii=False, indent=2), encoding="utf-8")
    archive.unlink()
    print(f"  {len(expected)} fichiers vérifiés", flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    wanted = set(sys.argv[2:])
    for s in SOURCES:
        if not wanted or s["id"] in wanted:
            download(s, Path(sys.argv[1]))
