"""C4 : tests techniques des représentations, sans apprentissage sur B1."""
import argparse
import time

import numpy as np
from gensim.models import FastText
from gensim.models.doc2vec import Doc2Vec, TaggedDocument

SEED = 42
# Exemples artificiels réservés au test des bibliothèques.
TEXTS = [
    "wireless headphones for running",
    "wireless headphones with bluetooth",
    "usb c cable for charging",
    "usb c charger with cable",
]


def check_vector(vector, dimension):
    assert vector.shape == (dimension,)
    assert np.isfinite(vector).all()


def check_gensim():
    sentences = [text.split() for text in TEXTS]
    start = time.perf_counter()

    # Mini-apprentissage synthétique : aucun corpus B1 utilisé.
    fasttext = FastText(
        sentences=sentences, vector_size=32, window=3, min_count=1,
        workers=1, sg=1, epochs=5, seed=SEED, bucket=2000,
    )
    known = fasttext.wv["headphones"]
    unknown = fasttext.wv["headphonesxyz"]
    check_vector(known, 32)
    check_vector(unknown, 32)
    assert "headphonesxyz" not in fasttext.wv.key_to_index
    print("FastText : mot connu et mot hors vocabulaire ->", known.shape, "OK")

    documents = [TaggedDocument(words, [i]) for i, words in enumerate(sentences)]
    doc2vec = Doc2Vec(
        documents=documents, vector_size=32, min_count=1,
        workers=1, epochs=5, seed=SEED,
    )
    vector = doc2vec.infer_vector("wireless cable".split(), epochs=10)
    check_vector(vector, 32)
    print("Doc2Vec : nouveau texte ->", vector.shape, "OK")
    print("Durée test Gensim :", round(time.perf_counter() - start, 2), "s")
    print("Ces vecteurs synthétiques ne sont ni sauvegardés ni évalués sur B1.")


def check_pretrained(download):
    import torch
    from sentence_transformers import SentenceTransformer
    from transformers import AutoModel, AutoTokenizer

    print("CUDA disponible :", torch.cuda.is_available(), flush=True)

    # Modèles publics préentraînés : aucun fine-tuning.
    start = time.perf_counter()
    sbert_id = "sentence-transformers/all-MiniLM-L6-v2"
    sbert = SentenceTransformer(sbert_id, device="cpu",
                               local_files_only=not download, trust_remote_code=False)
    vectors = sbert.encode(TEXTS[:2], normalize_embeddings=True,
                           convert_to_numpy=True)
    assert vectors.shape == (2, 384)
    assert np.isfinite(vectors).all()
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
    print("SBERT :", sbert_id, vectors.shape, "OK", flush=True)
    print("Durée chargement + encodage SBERT :", round(time.perf_counter() - start, 2), "s")
    del sbert

    start = time.perf_counter()
    bert_id = "distilbert/distilbert-base-uncased"
    tokenizer = AutoTokenizer.from_pretrained(
        bert_id, local_files_only=not download, trust_remote_code=False
    )
    model = AutoModel.from_pretrained(
        bert_id, local_files_only=not download, trust_remote_code=False
    )
    model.eval()
    inputs = tokenizer(TEXTS[0], TEXTS[1], return_tensors="pt",
                       truncation=True, max_length=128)
    with torch.inference_mode():
        hidden = model(**inputs).last_hidden_state
    assert hidden.ndim == 3 and hidden.shape[0] == 1 and hidden.shape[2] == 768
    assert torch.isfinite(hidden).all()
    print("DistilBERT : états contextuels", tuple(hidden.shape), "OK")
    print("Durée chargement + inférence DistilBERT :", round(time.perf_counter() - start, 2), "s")
    print("Aucun fine-tuning ni classifieur entraîné.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pretrained", action="store_true",
                        help="Tester aussi les modèles préentraînés Hugging Face")
    parser.add_argument("--download", action="store_true",
                        help="Autoriser le téléchargement des poids manquants")
    args = parser.parse_args()
    if args.download and not args.pretrained:
        parser.error("--download nécessite --pretrained")
    check_gensim()
    if args.pretrained:
        check_pretrained(args.download)
    else:
        print("SBERT et DistilBERT : non testés (utiliser --pretrained).")
    print("Aucune métrique académique produite.")
