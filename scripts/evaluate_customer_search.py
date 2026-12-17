"""Comparer les classements sur les pools ESCI annotés de validation et test."""
import argparse
import json
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
import torch
from sentence_transformers import SentenceTransformer

from train_customer_baselines import ROOT, load_b1, SEED
from backend.customer.search import SearchIndex, METHODS, ranks

K_VALUES = (5, 10)
GAINS = {"E": 2, "S": 1, "C": 0, "I": 0}


def ranking_metrics(labels, order, k):
    gains = np.array([GAINS[label] for label in labels])
    top = gains[order[:k]]
    recall = float((top > 0).sum() / (gains > 0).sum())
    discounts = np.log2(np.arange(2, len(top) + 2))
    dcg = np.sum((2 ** top - 1) / discounts)
    ideal = np.sort(gains)[::-1][:k]
    idcg = np.sum((2 ** ideal - 1) / discounts)
    return {"recall": recall, "ndcg": float(dcg / idcg)}


def evaluate_split(frame, vectorizer, encoder):
    # Index propre au split : seules les métadonnées des candidats sont indexées.
    # Le vocabulaire TF-IDF reste celui appris sur train.
    catalog = frame[["product_id", "title", "description"]].drop_duplicates("product_id")
    start = perf_counter()
    index = SearchIndex(catalog, vectorizer, encoder)
    index_seconds = perf_counter() - start
    groups = list(frame.groupby("query_id", sort=True))
    queries = [group["query"].iloc[0] for _, group in groups]
    embeddings = index.encode_queries(queries)
    records = {method: [] for method in METHODS}
    skipped = 0
    for (_, group), query, embedding in zip(groups, queries, embeddings):
        labels = group["label"].tolist()
        # Recall et nDCG non définis lorsque le pool ne contient aucun E/S.
        if not any(label in ("E", "S") for label in labels):
            skipped += 1
            continue
        ids = group["product_id"].astype(str).tolist()
        scores = index.scores(query, ids, embedding)
        for method, values in scores.items():
            order = ranks(values, ids)
            row = {}
            for k in K_VALUES:
                metrics = ranking_metrics(labels, order, k)
                row.update({f"recall@{k}": metrics["recall"],
                            f"ndcg@{k}": metrics["ndcg"]})
            records[method].append(row)

    assert len(groups) > skipped
    return {
        "queries": len(groups), "evaluated_queries": len(groups) - skipped,
        "skipped_no_relevant": skipped, "indexed_products": len(catalog),
        "index_seconds": index_seconds,
        "candidate_counts": frame.groupby("query_id").size().describe().to_dict(),
        "methods": {method: pd.DataFrame(rows).mean().to_dict()
                    for method, rows in records.items()}
    }


def main(go_ref):
    data, digest = load_b1()
    baseline = joblib.load(ROOT / "models/customer/tfidf_baseline.joblib")
    assert baseline["b1_sha256"] == digest
    device = "cuda" if torch.cuda.is_available() else "cpu"
    encoder = SentenceTransformer(
        str(ROOT / "models/customer/sbert_encoder"), device=device,
        local_files_only=True, trust_remote_code=False
    )
    encoder.max_seq_length = 128
    print("SBERT device :", device, flush=True)

    print("=== Validation ===", flush=True)
    validation = evaluate_split(data[data["split"] == "val"], baseline["vectorizer"], encoder)
    selected = max(METHODS, key=lambda m: validation["methods"][m]["ndcg@10"])
    print(pd.DataFrame(validation["methods"]).T.round(4), flush=True)
    print("Méthode sélectionnée sur validation :", selected, flush=True)

    print("=== Test (sans ajustement) ===", flush=True)
    test = evaluate_split(data[data["split"] == "test"], baseline["vectorizer"], encoder)
    print(pd.DataFrame(test["methods"]).T.round(4), flush=True)
    report = {
        "go_reference": go_ref, "b1_sha256": digest, "seed": SEED,
        "scope": "B1, classement limité aux candidats annotés de chaque requête",
        "gains": GAINS, "k": list(K_VALUES), "rrf_k": 60,
        "hybrid": "RRF(BM25, SBERT)",
        "selection_metric": "ndcg@10", "selected_by_validation": selected,
        "validation": validation, "test": test,
        "limitations": [
            "Pas de mesure de rappel sur l'ensemble du catalogue A.",
            "Les pools sans E/S sont exclus et comptés.",
            "BM25 utilise les statistiques des métadonnées indexées par split, sans labels.",
            "Le TF-IDF est celui ajusté sur train B1."
        ]
    }
    path = ROOT / "reports/customer_search.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Rapport :", path, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--go-ref", required=True)
    args = parser.parse_args()
    main(args.go_ref)
