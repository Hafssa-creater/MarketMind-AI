"""Catalogue commun : Parquet de référence, SQLite pour les consultations."""
import hashlib
import json
import sqlite3
from pathlib import Path
from threading import Lock

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed"
DB = DATA / "marketmind.sqlite3"
COLUMNS = ("product_id", "title", "description", "features", "category", "price",
           "currency", "image_url", "details", "average_rating", "rating_number",
           "store", "bought_together")
_lock = Lock()


def catalog_frame():
    path = DATA / "catalog_A.parquet"
    manifest = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))
    expected = manifest["datafiniti_fallback"]["exports"][path.name]["sha256"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected:
        raise ValueError("Le catalogue diffère du manifeste.")
    frame = pd.read_parquet(path, columns=list(COLUMNS))
    if frame.empty or not frame["product_id"].is_unique or frame["product_id"].isna().any():
        raise ValueError("Catalogue invalide.")
    return frame, digest


def connect_catalog():
    # Reconstruire la table uniquement si le Parquet de référence change.
    with _lock:
        frame, digest = catalog_frame()
        with sqlite3.connect(DB) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS catalog_version (sha256 TEXT NOT NULL)")
            previous = connection.execute("SELECT sha256 FROM catalog_version LIMIT 1").fetchone()
            if previous != (digest,):
                frame.to_sql("products", connection, if_exists="replace", index=False)
                connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_products_id ON products(product_id)")
                connection.execute("DELETE FROM catalog_version")
                connection.execute("INSERT INTO catalog_version VALUES (?)", (digest,))
        connection = sqlite3.connect(DB)
        connection.row_factory = sqlite3.Row
        return connection
