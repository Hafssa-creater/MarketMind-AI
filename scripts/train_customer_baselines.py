"""Baselines TF-IDF pour la classification ESCI (Customer Intelligence)."""
import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import hstack
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.customer.text import lexical_text

SEED = 42
LABELS = ["E", "S", "C", "I"]


def load_b1():
    path = ROOT / "data/processed/relevance_B1.parquet"
    manifest = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))
    reference = manifest["B1"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != reference["sha256"]:
        raise ValueError("Empreinte B1 différente du manifeste.")
    data = pd.read_parquet(path)
    assert len(data) == reference["rows"]
    required = ["query_id", "query", "product_id", "product_locale", "title", "label", "split"]
    assert data[required].notna().all().all()
    assert set(data["split"]) == {"train", "val", "test"}
    assert set(data["label"]) == set(LABELS)
    assert not data.duplicated(["query_id", "product_locale", "product_id"]).any()
    groups = {}
    for split in ["train", "val", "test"]:
        part = data[data["split"] == split]
        assert set(part["label"]) == set(LABELS)
        groups[split] = set(part["query"].str.lower().str.split().str.join(" "))
    assert not groups["train"] & groups["val"]
    assert not groups["train"] & groups["test"]
    assert not groups["val"] & groups["test"]
    return data, digest


def pair_texts(frame):
    # Le titre reste disponible même lorsque la description manque.
    queries = frame["query"].map(lexical_text)
    products = (frame["title"] + " " + frame["description"].fillna("")).map(lexical_text)
    return queries, products


def make_vectorizer():
    """Configuration commune au test technique et au futur entraînement."""
    return TfidfVectorizer(
        tokenizer=str.split, token_pattern=None, lowercase=False,
        ngram_range=(1, 2), min_df=2, max_features=3000, dtype=np.float32
    )


def pair_features(vectorizer, queries, products):
    # Même vocabulaire pour comparer requête et produit.
    q = vectorizer.transform(queries)
    p = vectorizer.transform(products)
    # Intersection lexicale pondérée par les scores TF-IDF.
    return hstack([q, p, q.multiply(p)], format="csr")


def smoke_features():
    """Exemples artificiels : vérifier les dimensions sans entraîner de classifieur."""
    examples = pd.DataFrame({
        "query": ["usb c charger", "wireless headphones", "usb c cable"],
        "title": ["usb c fast charger", "wireless headphones", "usb c cable"],
        "description": [None, "wireless headphones", None]
    })
    queries, products = pair_texts(examples)
    vectorizer = make_vectorizer()
    vectorizer.fit(pd.concat([queries, products], ignore_index=True))
    dimension = len(vectorizer.vocabulary_)
    features = pair_features(vectorizer, queries, products)
    assert features.shape == (3, 3 * dimension)
    assert np.isfinite(features.data).all()
    assert features[:, 2 * dimension:].nnz > 0

    # Une transformation ultérieure ne doit pas modifier le vocabulaire.
    vocabulary = dict(vectorizer.vocabulary_)
    unseen = pair_features(vectorizer, ["zzunseenword"], ["usb c charger"])
    assert unseen.shape == (1, 3 * dimension)
    assert unseen[:, :dimension].nnz == 0
    assert vectorizer.vocabulary_ == vocabulary

    # Rechargement temporaire du vectoriseur uniquement.
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "vectorizer.joblib"
        joblib.dump(vectorizer, path)
        restored = joblib.load(path)
        assert (pair_features(restored, queries, products) != features).nnz == 0

    print("Vocabulaire synthétique :", dimension)
    print("Matrice des paires :", features.shape)
    print("Descriptions manquantes et croisement lexical : OK")
    print("Mot inconnu et vocabulaire inchangé : OK")
    print("Sauvegarde/rechargement TF-IDF : OK")
    print("Aucun classifieur entraîné, aucun résultat académique produit.")


def evaluate(model, X, y):
    predicted = model.predict(X)
    return {
        "accuracy": float(accuracy_score(y, predicted)),
        "macro_f1": float(f1_score(y, predicted, labels=LABELS, average="macro", zero_division=0)),
        "classification_report": classification_report(
            y, predicted, labels=LABELS, output_dict=True, zero_division=0
        ),
        "confusion_matrix": confusion_matrix(y, predicted, labels=LABELS).tolist()
    }


def train_baselines(data, digest, go_ref):
    train = data[data["split"] == "train"]
    val = data[data["split"] == "val"]
    test = data[data["split"] == "test"]

    q_train, p_train = pair_texts(train)
    q_val, p_val = pair_texts(val)

    # Le vocabulaire et les poids IDF sont appris uniquement sur train.
    vectorizer = make_vectorizer()
    vectorizer.fit(pd.concat([q_train, p_train], ignore_index=True))
    X_train = pair_features(vectorizer, q_train, p_train)
    X_val = pair_features(vectorizer, q_val, p_val)
    print("Dimensions train :", X_train.shape, flush=True)

    models = {
        "LR": LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED),
        "SVM": LinearSVC(class_weight="balanced", random_state=SEED),
        "RF": RandomForestClassifier(
            n_estimators=60, max_depth=20, class_weight="balanced",
            random_state=SEED, n_jobs=2
        )
    }
    results = {}
    for name, model in models.items():
        print("Entraînement :", name, flush=True)
        start = perf_counter()
        model.fit(X_train, train["label"])
        duration = perf_counter() - start
        results[name] = {"fit_seconds": duration,
                         "validation": evaluate(model, X_val, val["label"])}
        print("Macro-F1 validation :", results[name]["validation"]["macro_f1"], flush=True)

    # Fixer le choix avant toute mesure sur le test.
    selected = max(results, key=lambda name: results[name]["validation"]["macro_f1"])
    print("Baseline sélectionnée sur validation :", selected, flush=True)
    q_test, p_test = pair_texts(test)
    X_test = pair_features(vectorizer, q_test, p_test)
    for name, model in models.items():
        results[name]["test"] = evaluate(model, X_test, test["label"])

    model_dir = ROOT / "models/customer"
    model_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = model_dir / "tfidf_baseline.joblib"
    joblib.dump({"vectorizer": vectorizer, "classifier": models[selected],
                 "labels": LABELS, "preprocessing": "lexical_text_default",
                 "feature_layout": ["query", "product", "intersection"],
                 "b1_sha256": digest}, artifact_path)
    restored = joblib.load(artifact_path)
    assert np.array_equal(restored["classifier"].predict(X_val[:10]),
                          models[selected].predict(X_val[:10]))

    report = {
        "go_reference": go_ref, "seed": SEED, "b1_sha256": digest,
        "labels": LABELS, "vocabulary_size": len(vectorizer.vocabulary_),
        "shapes": {"train": list(X_train.shape), "val": list(X_val.shape),
                   "test": list(X_test.shape)},
        "selected_by_validation": selected, "models": results,
        "artifact": artifact_path.relative_to(ROOT).as_posix(),
        "reload_test": "OK"
    }
    report_path = ROOT / "reports/customer_baselines.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Rapport :", report_path, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--train", action="store_true", help="Après validation du périmètre B1")
    mode.add_argument("--smoke", action="store_true", help="Test TF-IDF sur exemples artificiels")
    parser.add_argument("--go-ref", help="Référence de la décision GO applicable au corpus B1")
    args = parser.parse_args()
    if args.train and not args.go_ref:
        parser.error("Entraînement interdit sans référence à une décision GO documentée.")
    if args.smoke:
        smoke_features()
        sys.exit(0)
    data, digest = load_b1()
    print("B1 et empreinte : OK")
    print(data["split"].value_counts())
    print("Contrôles des requêtes et labels : OK")
    if args.train:
        train_baselines(data, digest, args.go_ref)
    else:
        example = data[data["split"] == "train"].iloc[0]["query"]
        print("Texte normalisé :", lexical_text(example))
        print("Variante stopwords :", lexical_text(example, remove_stopwords=True))
        print("Variante stemming :", lexical_text(example, stem=True))
        print("Préparation uniquement : aucun entraînement lancé.")
