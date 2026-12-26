"""Contrôles d'intégrité de la livraison Seller finale, sans réécriture de l'audit historique."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

import pandas as pd

NAMES = ("product_insights.parquet", "aspect_evidence.parquet")
LABELS = {"positive", "neutral", "negative"}
KEYS = ["product_id", "review_id"]
EVIDENCE_KEYS = KEYS + ["aspect", "polarity", "excerpt"]


def require(condition, message):
    # Contrairement à assert, ce contrôle reste actif avec python -O.
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_file(path, expected):
    require(Path(path).is_file(), f"Fichier absent : {path}")
    require(digest(path) == expected, f"SHA-256 incorrect : {Path(path).name}")


def json_file(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_pair(info, evidence):
    """Valider les deux exports ensemble ; retourner seulement des agrégats."""
    require(set(["product_id", "review_count", "sentiment_counts", "keywords",
                 "evidence", "positive_aspects", "negative_aspects"]) <= set(info.columns),
            "Colonnes insights manquantes.")
    require(set(EVIDENCE_KEYS) <= set(evidence.columns), "Colonnes preuves manquantes.")
    require(not info.empty and info.product_id.notna().all() and info.product_id.is_unique,
            "Identifiants insights invalides.")
    require(not evidence.empty and evidence[EVIDENCE_KEYS].notna().all().all() and
            not evidence.duplicated(KEYS + ["aspect", "polarity"]).any(),
            "Preuves vides, nulles ou dupliquées.")
    require(evidence.polarity.isin(["positive", "negative"]).all() and
            set(evidence.product_id) <= set(info.product_id), "Preuves hors périmètre.")
    require(evidence.groupby("review_id").product_id.nunique().max() == 1,
            "Un avis est associé à plusieurs produits.")
    require(evidence.excerpt.map(lambda value: isinstance(value, str) and bool(value.strip())).all(),
            "Extrait vide ou invalide.")
    proof = set(evidence[EVIDENCE_KEYS].itertuples(index=False, name=None))
    group_counts = evidence.groupby(["product_id", "aspect", "polarity"]).review_id.nunique().to_dict()
    actual_groups = {}
    selected = set()
    sentiments = Counter()
    for row in info.itertuples(index=False):
        total = row.review_count
        require(total > 0 and int(total) == total, "Nombre d'avis invalide.")
        counts = json.loads(row.sentiment_counts)
        require(set(counts) == LABELS and all(type(n) is int and n >= 0 for n in counts.values())
                and sum(counts.values()) == total, "Compteurs de sentiment incohérents.")
        sentiments.update(counts)
        require(isinstance(json.loads(row.keywords), list), "Mots-clés invalides.")
        for polarity in ("positive", "negative"):
            for aspect in json.loads(getattr(row, polarity + "_aspects")):
                key = (row.product_id, aspect["aspect"], polarity)
                n = aspect["review_count"]
                require(key not in actual_groups and type(n) is int and 0 < n <= total and
                        aspect["total"] == total and
                        math.isclose(aspect["proportion"], n / total, rel_tol=0, abs_tol=1e-6),
                        "Agrégat d'aspect invalide.")
                actual_groups[key] = n
        for entry in json.loads(row.evidence):
            key = tuple([row.product_id] + [entry[k] for k in EVIDENCE_KEYS[1:]])
            require(key in proof and key not in selected, "Extrait absent ou dupliqué dans les preuves.")
            selected.add(key)
    require(actual_groups == group_counts, "Les compteurs d'aspects diffèrent des preuves.")
    return {"products": len(info), "reviews": int(info.review_count.sum()),
            "sentiments": dict(sentiments), "aspect_rows": len(evidence),
            "aspect_reviews": int(evidence.review_id.nunique()),
            "aspect_products": int(evidence.product_id.nunique()),
            "selected_excerpts": len(selected), "aspect_groups": len(actual_groups)}


def validate_sources(info, evidence, cat, reviews, pred):
    """Rapprocher les fichiers définitifs des sources privées, avis par avis."""
    require(cat.product_id.is_unique and cat.product_id.notna().all() and
            set(cat.product_id) == set(info.product_id), "Catalogue/insights non concordants.")
    for table in (reviews, pred):
        require(table[KEYS].notna().all().all() and table.review_id.is_unique,
                "Identifiants des avis ou prédictions invalides.")
    require(pred.sentiment.isin(LABELS).all(), "Sentiment inconnu.")
    merged = reviews[KEYS + ["timestamp"]].merge(
        pred[KEYS + ["timestamp", "sentiment"]], on=KEYS, how="outer",
        validate="one_to_one", indicator=True, suffixes=("_review", "_pred"))
    require(merged["_merge"].eq("both").all(), "Les prédictions ne correspondent pas aux avis A2.")
    left = pd.to_datetime(merged.timestamp_review, utc=True)
    right = pd.to_datetime(merged.timestamp_pred, utc=True)
    require((left.eq(right) | (left.isna() & right.isna())).all(), "Dates des prédictions non concordantes.")
    known = set(reviews[KEYS].itertuples(index=False, name=None))
    require(set(evidence[KEYS].itertuples(index=False, name=None)) <= known,
            "Preuves associées à un avis absent d'A2.")
    counts = pred.groupby("product_id").sentiment.value_counts().to_dict()
    ratings = cat.set_index("product_id").rating_number.to_dict()
    for row in info.itertuples(index=False):
        require(ratings[row.product_id] == row.review_count, "Nombre d'avis catalogue différent.")
        require(json.loads(row.sentiment_counts) ==
                {label: counts.get((row.product_id, label), 0) for label in LABELS},
                "Sentiments par produit différents des prédictions.")
    require(len(reviews) == int(info.review_count.sum()), "Nombre total d'avis différent.")


def validate_release(root, pair_dir=None):
    """Vérifier les empreintes gelées et le contenu des cinq Parquet locaux."""
    root = Path(root)
    data = root / "data/processed"
    pair_dir = Path(pair_dir) if pair_dir is not None else data
    manifest = json_file(root / "data/manifest.json")["datafiniti_fallback"]["exports"]
    historical = json_file(root / "reports/day2/audit.json")
    release = json_file(root / "reports/day2/final_delivery.json")
    require(historical["catalog_sha256"] == manifest["catalog_A.parquet"]["sha256"],
            "Audit Seller associé à un autre catalogue.")
    for name in ("catalog_A.parquet", "reviews_A.parquet"):
        verify_file(data / name, manifest[name]["sha256"])
    verify_file(data / "sentiment_A2_predictions.parquet",
                historical["sha256"]["sentiment_A2_predictions.parquet"])
    for name in NAMES:
        verify_file(pair_dir / name, release["sha256"][name])
    info, evidence = (pd.read_parquet(pair_dir / n) for n in NAMES)
    report = validate_pair(info, evidence)
    require(all(report[k] == release["archive_checks"][k] for k in report),
            "Agrégats de la livraison différents de la référence.")
    cat, reviews, pred = (pd.read_parquet(data / name) for name in
                          ("catalog_A.parquet", "reviews_A.parquet", "sentiment_A2_predictions.parquet"))
    validate_sources(info, evidence, cat, reviews, pred)
    return report
