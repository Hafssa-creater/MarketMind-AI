"""Recherche lexicale, sémantique et hybride sur un catalogue indexé."""
import numpy as np
from rank_bm25 import BM25Okapi

from backend.customer.text import lexical_text


METHODS = ("BM25", "TF-IDF", "SBERT", "Hybrid")


def ranks(scores, ids):
    # Départager les égalités par identifiant pour rendre le classement stable.
    return np.lexsort((np.asarray(ids, dtype=str), -np.asarray(scores)))


def reciprocal_rank_fusion(score_a, score_b, ids, k=60):
    fusion = np.zeros(len(ids), dtype=np.float64)
    for scores in (score_a, score_b):
        order = ranks(scores, ids)
        fusion[order] += 1 / (k + np.arange(1, len(ids) + 1))
    return fusion


class SearchIndex:
    def __init__(self, catalog, vectorizer, encoder):
        # Index local sans labels, construit à partir des titres et descriptions.
        self.catalog = catalog.reset_index(drop=True).copy()
        self.ids = self.catalog["product_id"].astype(str).tolist()
        if len(self.ids) == 0 or len(set(self.ids)) != len(self.ids):
            raise ValueError("Le catalogue doit contenir des identifiants uniques.")
        self.positions = {pid: i for i, pid in enumerate(self.ids)}
        self.vectorizer = vectorizer
        self.encoder = encoder
        texts = (self.catalog["title"].fillna("") + " " +
                 self.catalog["description"].fillna("")).tolist()
        lexical = [lexical_text(text) for text in texts]
        tokens = [text.split() for text in lexical]
        if not any(tokens):
            raise ValueError("Catalogue sans texte indexable.")
        self.bm25 = BM25Okapi(tokens)
        self.tfidf = vectorizer.transform(lexical)
        self.embeddings = encoder.encode(
            texts, batch_size=32, normalize_embeddings=True,
            convert_to_numpy=True, show_progress_bar=True
        )

    def encode_queries(self, queries):
        return self.encoder.encode(
            list(queries), batch_size=32, normalize_embeddings=True,
            convert_to_numpy=True, show_progress_bar=False
        )

    def scores(self, query, candidate_ids=None, query_embedding=None):
        # Si aucun pool n'est fourni, la recherche couvre tout le catalogue.
        ids = self.ids if candidate_ids is None else [str(pid) for pid in candidate_ids]
        indices = [self.positions[pid] for pid in ids]
        if not indices:
            return {method: np.array([]) for method in METHODS}
        lexical = lexical_text(query)
        bm25 = np.asarray(self.bm25.get_batch_scores(lexical.split(), indices))
        q_tfidf = self.vectorizer.transform([lexical])
        tfidf = (self.tfidf[indices] @ q_tfidf.T).toarray().ravel()
        if query_embedding is None:
            query_embedding = self.encode_queries([query])[0]
        semantic = self.embeddings[indices] @ query_embedding
        return {
            "BM25": bm25, "TF-IDF": tfidf, "SBERT": semantic,
            "Hybrid": reciprocal_rank_fusion(bm25, semantic, ids)
        }
