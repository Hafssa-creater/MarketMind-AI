"""Routes Customer : catalogue réel et recherche hybride avec classification ESCI."""
from contextlib import closing
from threading import Lock
import logging

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from backend.common.catalog import ROOT, catalog_frame, connect_catalog
from backend.customer.search import SearchIndex, ranks, METHODS

router = APIRouter(prefix="/api", tags=["Customer"])
logger = logging.getLogger(__name__)
_model_lock = Lock()
_models = None


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=100)
    method: str = "Hybrid"

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("La requête ne peut pas être vide.")
        return value

    @field_validator("method")
    @classmethod
    def validate_method(cls, value: str) -> str:
        if value not in METHODS:
            raise ValueError("Méthode attendue : " + ", ".join(METHODS))
        return value


def get_connection():
    try:
        return connect_catalog()
    except Exception as exc:
        logger.exception("Catalogue indisponible")
        raise HTTPException(503, "Catalogue indisponible : vérifier les données locales et le manifeste.") from exc


@router.get("/products")
def products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: str | None = None,
):
    with closing(get_connection()) as db:
        condition = " WHERE category = ?" if category else ""
        params = [category] if category else []
        total = db.execute("SELECT COUNT(*) FROM products" + condition, params).fetchone()[0]
        categories = [row[0] for row in db.execute(
            "SELECT DISTINCT category FROM products WHERE category IS NOT NULL ORDER BY category"
        )]
        rows = db.execute(
            "SELECT * FROM products" + condition + " ORDER BY title, product_id LIMIT ? OFFSET ?",
            [*params, page_size, (page - 1) * page_size]
        ).fetchall()
    return {"items": [dict(row) for row in rows], "total": total,
            "page": page, "page_size": page_size, "categories": categories,
            "source": "Datafiniti — historical academic catalogue"}


@router.get("/products/{product_id}")
def product_details(product_id: str):
    with closing(get_connection()) as db:
        row = db.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Produit introuvable.")
    return dict(row)


def load_models():
    global _models
    if _models is None:
        import joblib
        import torch
        from sentence_transformers import SentenceTransformer
        from transformers import AutoTokenizer, AutoModelForSequenceClassification

        directory = ROOT / "models/customer"
        frame, digest = catalog_frame()
        baseline = joblib.load(directory / "tfidf_baseline.joblib")
        # CPU pour limiter la mémoire GPU lors du service local.
        encoder = SentenceTransformer(str(directory / "sbert_encoder"), device="cpu",
                                      local_files_only=True, trust_remote_code=False)
        encoder.max_seq_length = 128
        index = SearchIndex(frame, baseline["vectorizer"], encoder)
        checkpoint = directory / "distilbert_esci"
        tokenizer = AutoTokenizer.from_pretrained(checkpoint, local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(checkpoint, local_files_only=True)
        model.eval()
        _models = (index, tokenizer, model, digest)
    return _models


@router.post("/search")
def search(request: SearchRequest):
    try:
        import torch
        # Sérialiser le chargement initial et l'inférence des modèles locaux.
        with _model_lock:
            index, tokenizer, model, digest = load_models()
            scores = index.scores(request.query)
            order = ranks(scores[request.method], index.ids)[:request.limit]
            ids = [index.ids[i] for i in order]
            frame = index.catalog.iloc[order]
            texts = (frame["title"].fillna("") + " " + frame["description"].fillna("")).tolist()
            predictions = []
            with torch.inference_mode():
                for start in range(0, len(texts), 8):
                    batch = texts[start:start + 8]
                    inputs = tokenizer([request.query] * len(batch), batch,
                                       padding=True, truncation="only_second",
                                       max_length=128, return_tensors="pt")
                    probabilities = model(**inputs).logits.softmax(dim=1)
                    confidence, labels = probabilities.max(dim=1)
                    predictions.extend(zip(labels.tolist(), confidence.tolist()))
        with closing(get_connection()) as db:
            items = []
            for position, pid, (label, confidence) in zip(order, ids, predictions):
                row = db.execute("SELECT * FROM products WHERE product_id = ?", (pid,)).fetchone()
                if row is None:
                    raise RuntimeError("Catalogue et index désynchronisés ; redémarrer le serveur.")
                item = dict(row)
                item.update({"score": float(scores[request.method][position]),
                             "predicted_label": model.config.id2label[label],
                             "model_confidence": float(confidence)})
                items.append(item)
        return {"query": request.query, "method": request.method,
                "items": items, "total": len(items),
                "warning": "ESCI prédit par le modèle, non annoté ; classe C non fiable. Scores non calibrés."}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Recherche indisponible")
        raise HTTPException(503, "Recherche indisponible : vérifier les modèles et données locales.") from exc
