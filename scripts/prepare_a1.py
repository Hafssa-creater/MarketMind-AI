"""Préparer les requêtes A1 sans mélanger test technique et données réelles."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--smoke", action="store_true", help="Requêtes synthétiques de test")
parser.add_argument("--category", help="Catégorie confirmée du catalogue commun")
args = parser.parse_args()

if not args.smoke and not args.category:
    parser.error("Indiquer la catégorie confirmée avec --category.")

raw = ROOT / "data/raw/a1"
processed = ROOT / "data/processed"
source = raw / ("queries_smoke.txt" if args.smoke else "queries.txt")
destination = processed / ("queries_A1_smoke.parquet" if args.smoke else "queries_A1.parquet")

# Lire les recherches et normaliser uniquement pour les comparaisons
queries = pd.DataFrame({"query": source.read_text(encoding="utf-8-sig").splitlines()})
queries["query"] = queries["query"].str.strip()
queries = queries[queries["query"].ne("")].copy()
queries["normalized"] = queries["query"].str.lower().str.split().str.join(" ")
received = len(queries)
queries = queries.drop_duplicates("normalized")
duplicates = received - len(queries)

# Vérifier le recouvrement avec B1, sans utiliser ses labels
b1 = pd.read_parquet(processed / "relevance_B1.parquet", columns=["query"])
known = set(b1["query"].str.lower().str.split().str.join(" "))
overlap = queries["normalized"].isin(known)
overlap_count = int(overlap.sum())
queries = queries.loc[~overlap, ["query"]].reset_index(drop=True)

if not len(queries):
    raise SystemExit("Aucune requête admissible : vérifier la collecte.")

prefix = "smoke" if args.smoke else "a1"
queries.insert(0, "query_id", [f"{prefix}_{i:04d}" for i in range(1, len(queries) + 1)])
processed.mkdir(parents=True, exist_ok=True)
queries.to_parquet(destination, index=False)
assert pd.read_parquet(destination).equals(queries)

print("Mode :", "SYNTHETIQUE - test technique uniquement" if args.smoke else "Collecte volontaire déclarée")
print("Requêtes reçues :", received)
print("Doublons retirés :", duplicates)
print("Requêtes communes avec B1 retirées :", overlap_count)
print("Requêtes exportées :", len(queries))
print("Fichier :", destination.name)

# Ne pas inscrire le smoke test comme corpus A1 académique
if not args.smoke:
    manifest_path = ROOT / "data/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["A1"] = {
        "source": "Requêtes de volontaires, provenance déclarée par le binôme",
        "category": args.category,
        "path": destination.relative_to(ROOT).as_posix(),
        "rows": len(queries),
        "received": received,
        "duplicates_removed": duplicates,
        "B1_overlaps_removed": overlap_count,
        "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        "size_bytes": destination.stat().st_size,
        "status": "Requêtes préparées; catalogue, audit A/B et jugements indépendants à valider",
        "usage": "Évaluation indépendante uniquement; aucun réglage"
    }
    manifest_path.write_text(json.dumps(manifest, indent=4, ensure_ascii=False), encoding="utf-8")
