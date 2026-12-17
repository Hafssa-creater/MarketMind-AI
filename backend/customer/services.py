"""Services Customer : recommandations, comparaison et avis réels."""
import hashlib
import json
from functools import lru_cache

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer

from backend.common.catalog import ROOT, DATA


def recommend(index, favorite_ids, limit):
    # Profil utilisateur = moyenne des vecteurs normalisés des favoris.
    positions = [index.positions[pid] for pid in favorite_ids if pid in index.positions]
    if not positions:
        return [], "Ajoutez des favoris pour obtenir des recommandations."
    profile = index.embeddings[positions].mean(axis=0)
    norm = np.linalg.norm(profile)
    if norm == 0:
        return [], "Profil sémantique indisponible."
    scores = index.embeddings @ (profile / norm)
    order = np.lexsort((np.asarray(index.ids), -scores))
    excluded = set(positions)
    return [(index.ids[i], float(scores[i])) for i in order if i not in excluded][:limit], None


@lru_cache(maxsize=1)
def reviews_frame():
    path = DATA / "reviews_A.parquet"
    manifest = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))
    expected = manifest["datafiniti_fallback"]["exports"][path.name]["sha256"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Empreinte des avis A2 incorrecte.")
    return pd.read_parquet(path)


def keywords(texts, limit=6):
    # Fréquence documentaire : nombre d'avis mentionnant chaque terme.
    if len(texts) < 2:
        return []
    vectorizer = CountVectorizer(stop_words="english", ngram_range=(1, 2),
                                 min_df=2, binary=True, max_features=3000)
    try:
        matrix = vectorizer.fit_transform(texts)
    except ValueError:
        return []
    counts = np.asarray(matrix.sum(axis=0)).ravel()
    names = vectorizer.get_feature_names_out()
    order = np.lexsort((names, -counts))[:limit]
    return [{"term": str(names[i]), "review_count": int(counts[i])} for i in order]


def insights(product_id):
    # Priorité à l'artefact commun du module Seller, lorsqu'il existe.
    path = DATA / "product_insights.parquet"
    if path.exists():
        frame = pd.read_parquet(path)
        rows = frame[frame["product_id"] == product_id]
        if len(rows) > 1:
            raise ValueError("Insights Seller dupliqués.")
        if len(rows) == 1:
            row = rows.iloc[0]
            result = {"product_id": product_id, "review_count": int(row["review_count"]),
                      "source": "seller", "method": "Insights Seller"}
            for key in ("sentiment_counts", "positive_aspects", "negative_aspects", "keywords", "evidence"):
                value = row[key]
                result[key] = json.loads(value) if isinstance(value, str) else value
            return result

    # Repli transparent : les groupes sont dérivés des notes, pas d'un modèle NLP de sentiment.
    frame = reviews_frame()
    subset = frame[frame["product_id"] == product_id]
    positive = subset[subset["rating"] >= 4]
    negative = subset[subset["rating"] <= 2]
    neutral = subset[subset["rating"] == 3]
    return {
        "product_id": product_id, "review_count": len(subset),
        "source": "rating_based_fallback",
        "method": "Statistiques de notes et termes fréquents ; pas de prédiction Seller",
        "sentiment_counts": {"positive": len(positive), "neutral": len(neutral), "negative": len(negative)},
        "positive_aspects": keywords(positive["text"].tolist()),
        "negative_aspects": keywords(negative["text"].tolist()),
        "keywords": keywords(subset["text"].tolist()),
        "evidence": [],
        "warning": "Les termes fréquents ne sont pas des qualités ou défauts validés ; groupes définis par les notes."
    }
