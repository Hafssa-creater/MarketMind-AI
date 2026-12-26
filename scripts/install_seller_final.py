"""Installer les deux fichiers Seller ensemble, uniquement après validation locale."""
import argparse
from datetime import datetime
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.common.seller_delivery import NAMES, digest, json_file, require, validate_release, verify_file


def install(archive=None, root=ROOT):
    data = root / "data/processed"
    release = json_file(root / "reports/day2/final_delivery.json")
    # Réexécutable : ne pas réinstaller si les fichiers correspondent déjà.
    if all((data / n).is_file() and digest(data / n) == release["sha256"][n] for n in NAMES):
        print("Livraison déjà installée ; contrôle des sources locales.", flush=True)
        return validate_release(root)
    if archive is None:
        name = "MarketMind_Seller_Aspects_Final.zip"
        candidates = [root / name, Path.home() / "Downloads" / name,
                      Path.home() / "Téléchargements" / name]
        archive = next((p for p in candidates if p.is_file()), None)
    if archive is None:
        raise ValueError("ZIP final introuvable : indiquer --seller-zip ou placer le ZIP à la racine du projet.")
    archive = Path(archive)
    verify_file(archive, release["archive_sha256"])
    # On n'extrait que les deux noms exacts prévus, sans extractall().
    with tempfile.TemporaryDirectory(prefix="seller-final-", dir=data) as directory:
        staging = Path(directory)
        with ZipFile(archive) as zip_file:
            require(sorted(zip_file.namelist()) == sorted(NAMES), "Contenu du ZIP inattendu.")
            for name in NAMES:
                with zip_file.open(name) as src, (staging / name).open("wb") as dst:
                    shutil.copyfileobj(src, dst)
        result = validate_release(root, staging)
        backup = data / ("seller_backup_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
        backup.mkdir()
        existed = {name for name in NAMES if (data / name).is_file()}
        for name in existed:
            shutil.copy2(data / name, backup / name)
        installed = []
        try:
            for name in NAMES:
                (staging / name).replace(data / name)
                installed.append(name)
            validate_release(root)
        except Exception:
            for name in installed:
                if name in existed:
                    shutil.copy2(backup / name, data / name)
                else:
                    (data / name).unlink(missing_ok=True)
            raise
        print(f"Livraison finale installée. Sauvegarde des anciens fichiers : {backup}", flush=True)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seller-zip", type=Path, help="Chemin de l'archive reçue de Seller.")
    args = parser.parse_args()
    try:
        result = install(args.seller_zip)
        print("CONTRÔLE SELLER OK :", result)
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"Installation interrompue : {exc}") from exc
