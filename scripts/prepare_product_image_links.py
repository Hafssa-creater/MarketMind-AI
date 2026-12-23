"""Extraire les références d'images d'origine, sans copier les photos.

Ce fichier applicatif ne modifie ni les corpus Parquet, ni leurs empreintes.
Les liens ne constituent pas une preuve de licence des photographies.
"""
import hashlib
import ipaddress
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/datafiniti/DatafinitiElectronicsProductData.csv"
CATALOG = ROOT / "data/processed/catalog_A.parquet"
MANIFEST = ROOT / "data/manifest.json"
OUTPUT = ROOT / "frontend/public/product-image-links.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value):
    return " ".join(str(value or "").split()).casefold()


def image_urls(field):
    """Conserver les URL originales (HTTPS d'abord), sans requête réseau."""
    found = []
    for candidate in re.split(r",\s*(?=[\"']?https?://)", str(field or "")):
        candidate = candidate.strip().strip("[]\"' ")
        try:
            url = urlsplit(candidate)
            host = url.hostname or ""
            if url.scheme not in ("http", "https") or not host or "." not in host:
                continue
            if url.username or url.password or any(ch.isspace() for ch in candidate):
                continue
            if host.lower().endswith((".local", ".localhost", ".internal", ".test")):
                continue
            try:
                ipaddress.ip_address(host)
            except ValueError:
                pass
            else:
                continue  # Les sources commerciales attendues ont des noms DNS.
            if candidate not in found:
                found.append(candidate)
        except ValueError:
            continue
    return sorted(found, key=lambda s: 0 if s.startswith("https://") else 1)


def collect(raw, catalog):
    titles = dict(zip(catalog["product_id"], catalog["title"]))
    links = {pid: [] for pid in titles}
    for row in raw.itertuples(index=False):
        pid = "df:" + str(row.id).strip()
        if pid not in titles or norm(row.name) != norm(titles[pid]):
            continue
        for url in image_urls(row.imageURLs):
            if url not in links[pid]:
                links[pid].append(url)
    result = {}
    for pid, urls in links.items():
        urls.sort(key=lambda s: 0 if s.startswith("https://") else 1)
        if urls:
            result[pid] = {
                "title": titles[pid],
                "urls": urls,
                "source": "Datafiniti — colonne imageURLs du produit d'origine",
                "rights_status": "not_verified"
            }
    return result


def main():
    metadata = json.loads(MANIFEST.read_text(encoding="utf-8"))["datafiniti_fallback"]
    if digest(RAW) != metadata["source_sha256"]:
        raise SystemExit("CSV différent du manifeste : aucun lien exporté.")
    if digest(CATALOG) != metadata["exports"]["catalog_A.parquet"]["sha256"]:
        raise SystemExit("Catalogue différent du manifeste : aucun lien exporté.")
    raw = pd.read_csv(RAW, usecols=["id", "name", "imageURLs"], dtype=str,
                      keep_default_na=False)
    catalog = pd.read_parquet(CATALOG, columns=["product_id", "title"])
    if not catalog["product_id"].is_unique:
        raise SystemExit("Identifiants catalogue non uniques : aucun lien exporté.")
    result = collect(raw, catalog)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    domains = Counter(urlsplit(url).hostname for entry in result.values()
                      for url in entry["urls"])
    print("Produits associés à au moins une URL :", len(result), "/", len(catalog))
    print("Références uniques par produit :", sum(len(e["urls"]) for e in result.values()))
    print("Domaines des références :", dict(domains))
    print("Export local :", OUTPUT.relative_to(ROOT))
    print("Aucune photo téléchargée ; disponibilité et droits des images non vérifiés.")


if __name__ == "__main__":
    main()
