"""Comparer FastText, Doc2Vec et SBERT sur les mêmes paires ESCI que TF-IDF."""
import argparse
import hashlib
import json
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from gensim.models import FastText
from gensim.models.doc2vec import Doc2Vec, TaggedDocument
from sklearn.linear_model import LogisticRegression

from train_customer_baselines import ROOT, SEED, LABELS, load_b1, pair_texts, evaluate

DIMENSION = 100
SBERT_ID = "sentence-transformers/all-MiniLM-L6-v2"


def unique_texts(queries, products):
    # Une représentation par texte distinct, sans utiliser les labels.
    return list(dict.fromkeys([*queries, *products]))


def encode_pairs(encode, queries, products):
    texts = unique_texts(queries, products)
    vectors = np.asarray(encode(texts), dtype=np.float32)
    assert vectors.ndim == 2 and len(vectors) == len(texts)
    assert np.isfinite(vectors).all()
    positions = {text: i for i, text in enumerate(texts)}
    q = vectors[[positions[text] for text in queries]]
    p = vectors[[positions[text] for text in products]]
    # Même structure de paire que pour TF-IDF : requête, produit, croisement.
    return np.concatenate([q, p, q * p], axis=1)


def raw_pair_texts(frame):
    # Le Transformer utilise le texte original, sans stemming ni stopwords.
    return frame["query"].tolist(), (
        frame["title"] + " " + frame["description"].fillna("")
    ).tolist()


def fit_encoder(name, train_texts):
    if name == "FastText":
        sentences = [text.split() for text in train_texts if text.strip()]
        model = FastText(
            sentences=sentences, vector_size=DIMENSION, window=5,
            min_count=2, workers=1, sg=1, epochs=10, seed=SEED, bucket=50000
        )

        def encode(texts):
            vectors = []
            for text in texts:
                words = text.split()
                # FastText sait aussi construire des vecteurs hors vocabulaire.
                vector = (np.mean([model.wv[word] for word in words], axis=0)
                          if words else np.zeros(DIMENSION, dtype=np.float32))
                vectors.append(vector)
            return vectors

    elif name == "Doc2Vec":
        documents = [TaggedDocument(text.split(), [i])
                     for i, text in enumerate(train_texts) if text.strip()]
        model = Doc2Vec(
            documents=documents, vector_size=DIMENSION, window=5,
            min_count=2, workers=1, epochs=20, seed=SEED, dm=1
        )

        def encode(texts):
            vectors = []
            for text in texts:
                words = text.split()
                if not words:
                    vectors.append(np.zeros(DIMENSION, dtype=np.float32))
                    continue
                # Fixer une graine par texte pour rendre l'inférence reproductible.
                seed = int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "little")
                model.random.seed(seed)
                vectors.append(model.infer_vector(words, epochs=15))
            return vectors

    else:
        import torch
        from sentence_transformers import SentenceTransformer
        device = "cuda" if torch.cuda.is_available() else "cpu"
        print("SBERT device :", device, flush=True)
        model = SentenceTransformer(SBERT_ID, device=device,
                                    local_files_only=True, trust_remote_code=False)
        model.max_seq_length = 128

        def encode(texts):
            return model.encode(texts, batch_size=16, normalize_embeddings=True,
                                convert_to_numpy=True, show_progress_bar=True)

    return model, encode


def run(go_ref):
    data, digest = load_b1()
    train = data[data["split"] == "train"]
    val = data[data["split"] == "val"]
    test = data[data["split"] == "test"]
    output = ROOT / "models/customer"
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    fitted = {}

    # Configurations fixées avant lecture des résultats de test de C4.
    for name in ["FastText", "Doc2Vec", "SBERT"]:
        print("\n=== " + name + " ===", flush=True)
        text_function = raw_pair_texts if name == "SBERT" else pair_texts
        q_train, p_train = text_function(train)
        q_val, p_val = text_function(val)
        start = perf_counter()
        encoder, encode = fit_encoder(name, unique_texts(q_train, p_train))
        X_train = encode_pairs(encode, q_train, p_train)
        X_val = encode_pairs(encode, q_val, p_val)
        encoding_seconds = perf_counter() - start
        classifier = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED)
        start = perf_counter()
        classifier.fit(X_train, train["label"])
        fit_seconds = perf_counter() - start
        validation = evaluate(classifier, X_val, val["label"])
        print("Dimensions :", X_train.shape, X_val.shape, flush=True)
        print("Macro-F1 validation :", validation["macro_f1"], flush=True)

        # Sauvegarder les encodeurs appris et les classifieurs pour F03.
        key = name.lower()
        encoder_path = output / (key + ".model")
        if name != "SBERT":
            encoder.save(str(encoder_path))
        else:
            encoder_path = output / "sbert_encoder"
            encoder.save(str(encoder_path))
        classifier_path = output / (key + "_lr.joblib")
        joblib.dump(classifier, classifier_path)
        restored = joblib.load(classifier_path)
        assert np.array_equal(restored.predict(X_val[:10]), classifier.predict(X_val[:10]))

        results[name] = {
            "model": "LR", "dimension": int(X_train.shape[1] // 3),
            "shapes": {"train": list(X_train.shape), "val": list(X_val.shape)},
            "encoding_train_val_seconds": encoding_seconds,
            "fit_seconds": fit_seconds, "validation": validation,
            "encoder": encoder_path.relative_to(ROOT).as_posix(),
            "classifier": classifier_path.relative_to(ROOT).as_posix(),
            "classifier_reload": "OK"
        }
        fitted[name] = (encoder, encode, classifier, text_function)
        del X_train, X_val

    # La sélection entre les trois représentations ne dépend pas du test.
    selected = max(results, key=lambda name: results[name]["validation"]["macro_f1"])
    print("\nReprésentation retenue sur validation (C4 embeddings) :", selected, flush=True)
    for name, (encoder, encode, classifier, text_function) in fitted.items():
        q_test, p_test = text_function(test)
        start = perf_counter()
        X_test = encode_pairs(encode, q_test, p_test)
        results[name]["encoding_test_seconds"] = perf_counter() - start
        results[name]["shapes"]["test"] = list(X_test.shape)
        results[name]["test"] = evaluate(classifier, X_test, test["label"])
        print(name, "Macro-F1 test :", results[name]["test"]["macro_f1"], flush=True)
        del X_test

    report = {
        "go_reference": go_ref, "seed": SEED, "b1_sha256": digest,
        "labels": LABELS, "selected_by_validation": selected,
        "configuration": {
            "FastText": {"dimension": 100, "epochs": 10, "window": 5, "min_count": 2},
            "Doc2Vec": {"dimension": 100, "epochs": 20, "infer_epochs": 15, "min_count": 2},
            "SBERT": {"id": SBERT_ID, "max_seq_length": 128, "batch_size": 16, "frozen": True}
        },
        "models": results
    }
    path = ROOT / "reports/customer_embeddings.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Rapport :", path, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--go-ref", required=True)
    args = parser.parse_args()
    run(args.go_ref)
