"""Solution locale de remplacement : catalogue et avis Datafiniti (CC BY-NC-SA 4.0)."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
SOURCE = ROOT / "data/raw/datafiniti/DatafinitiElectronicsProductData.csv"
URL = "https://www.kaggle.com/datasets/datafiniti/amazon-and-best-buy-electronics"
SEED = 42


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean(value):
    return " ".join(value.split()) if isinstance(value, str) and value.strip() else None


def norm(value):
    return (clean(value) or "").casefold()


def asins(value):
    return {norm(x) for x in (clean(value) or "").split(",") if norm(x)}


def split_groups(frame, test_size, seed):
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    left, right = next(splitter.split(frame, groups=frame["product_id"]))
    return frame.iloc[left].copy(), frame.iloc[right].copy()


def main():
    if not SOURCE.is_file():
        raise SystemExit("CSV introuvable : " + str(SOURCE))
    manifest_path = ROOT / "data/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    b1_path = DATA / "relevance_B1.parquet"
    digest = sha(b1_path)
    if digest != manifest["B1"]["sha256"]:
        raise ValueError("Empreinte B1 incorrecte.")
    b1 = pd.read_parquet(b1_path, columns=["product_id", "title"])
    excluded_asins = set(b1["product_id"].map(norm)) - {""}
    excluded_titles = set(b1["title"].map(norm)) - {""}

    raw = pd.read_csv(SOURCE, dtype=str, keep_default_na=False)
    required = {"id", "asins", "name", "categories", "reviews.text",
                "reviews.rating", "reviews.title", "reviews.date"}
    if not required.issubset(raw.columns):
        raise ValueError("Colonnes manquantes : " + str(required - set(raw.columns)))
    print("CSV brut :", raw.shape, flush=True)
    raw["id"] = raw["id"].map(clean)
    raw["name"] = raw["name"].map(clean)
    raw = raw.dropna(subset=["id", "name"])
    blocked = set(raw.loc[
        raw["asins"].map(lambda value: bool(asins(value) & excluded_asins))
        | raw["name"].map(norm).isin(excluded_titles), "id"
    ])
    # Si plusieurs IDs Datafiniti partagent un ASIN ou un titre, les exclure
    # pour ne pas séparer deux fiches potentiellement identiques entre A et B2.
    owners = {}
    for row in raw[["id", "asins", "name"]].drop_duplicates().to_dict("records"):
        keys = {"asin:" + a for a in asins(row["asins"])}
        keys.add("title:" + norm(row["name"]))
        for key in keys:
            owners.setdefault(key, set()).add(row["id"])
    ambiguous = {pid for ids in owners.values() if len(ids) > 1 for pid in ids}
    raw = raw[~raw["id"].isin(blocked | ambiguous)].copy()
    raw["rating"] = pd.to_numeric(raw["reviews.rating"], errors="coerce")
    raw["text"] = raw["reviews.text"].map(clean)
    raw = raw[raw["rating"].isin([1, 2, 3, 4, 5]) & raw["text"].notna()].copy()
    raw["text_key"] = raw["text"].map(norm)
    # Supprimer les textes répétés entre produits et les labels contradictoires.
    conflicts = raw.groupby("text_key").agg(products=("id", "nunique"), ratings=("rating", "nunique"))
    bad_texts = set(conflicts.index[(conflicts["products"] > 1) | (conflicts["ratings"] > 1)])
    raw = raw[~raw["text_key"].isin(bad_texts)].drop_duplicates("text_key").copy()
    raw["product_id"] = "df:" + raw["id"]
    raw["review_id"] = [
        hashlib.sha256(json.dumps([pid, key], ensure_ascii=False).encode()).hexdigest()
        for pid, key in zip(raw["product_id"], raw["text_key"])
    ]
    raw["label"] = raw["rating"].map({1: "negative", 2: "negative", 3: "neutral", 4: "positive", 5: "positive"})
    if raw["product_id"].nunique() < 10:
        raise SystemExit("Trop peu de groupes produits après audit. Aucun export.")

    # Répartition déterministe par produit : A 40 %, B2 60 %.
    b2, a = split_groups(raw, 0.40, SEED)
    b2_train_val, b2_test = split_groups(b2, 0.25, SEED)
    b2_train, b2_val = split_groups(b2_train_val, 0.20, SEED)
    b2_parts = []
    for split, frame in [("train", b2_train), ("val", b2_val), ("test", b2_test)]:
        b2_parts.append(frame.assign(split=split))
    sentiment = pd.concat(b2_parts, ignore_index=True)[["review_id", "product_id", "text", "label", "split"]]
    for split, frame in sentiment.groupby("split"):
        print("B2", split, ":", len(frame), "avis,", frame["product_id"].nunique(),
              "produits,", frame["label"].value_counts().to_dict(), flush=True)
        if set(frame["label"]) != {"negative", "neutral", "positive"}:
            raise SystemExit("Une classe manque dans B2 " + split + ". Aucun export.")
    reviews = a[["review_id", "product_id", "text", "rating"]].copy()
    reviews["review_title"] = a["reviews.title"].map(clean)
    reviews["timestamp"] = pd.to_datetime(a["reviews.date"], utc=True, errors="coerce", format="mixed")
    reviews["verified_purchase"] = pd.array([None] * len(reviews), dtype="boolean")
    reviews["rating"] = reviews["rating"].astype("int64")
    reviews = reviews[["review_id", "product_id", "text", "review_title", "timestamp", "rating", "verified_purchase"]]

    products = []
    for pid, group in a.groupby("product_id", sort=True):
        first = group.iloc[0]
        details = {k: clean(first.get(k)) for k in ["brand", "colors", "dimension", "manufacturer", "manufacturerNumber", "weight"] if clean(first.get(k))}
        products.append({
            "product_id": pid, "title": first["name"], "description": None,
            "features": None, "category": clean(first.get("primaryCategories")) or clean(first["categories"]),
            "price": None, "currency": None, "image_url": None,
            "details": json.dumps(details, ensure_ascii=False, sort_keys=True),
            "average_rating": float(group["rating"].mean()), "rating_number": len(group),
            "store": None, "bought_together": None
        })
    catalog = pd.DataFrame(products)
    for column in ["product_id", "title", "description", "features", "category", "currency",
                   "image_url", "details", "store", "bought_together"]:
        catalog[column] = catalog[column].astype("string")
    catalog["price"] = catalog["price"].astype("Float64")
    assert catalog["product_id"].is_unique and reviews["review_id"].is_unique
    assert sentiment["review_id"].is_unique
    assert set(reviews["product_id"]) == set(catalog["product_id"])
    assert not set(catalog["product_id"]) & set(sentiment["product_id"])
    assert not set(reviews["text"].map(norm)) & set(sentiment["text"].map(norm))
    assert sentiment.groupby("product_id")["split"].nunique().max() == 1

    DATA.mkdir(parents=True, exist_ok=True)
    exports = {}
    for name, frame in [("catalog_A.parquet", catalog), ("reviews_A.parquet", reviews),
                        ("sentiment_B2.parquet", sentiment)]:
        path = DATA / name
        if path.exists():
            raise SystemExit("Export déjà présent : " + str(path) + ". Ne pas écraser les données gelées.")
    for name, frame in [("catalog_A.parquet", catalog), ("reviews_A.parquet", reviews),
                        ("sentiment_B2.parquet", sentiment)]:
        path = DATA / name
        frame.to_parquet(path, index=False)
        assert len(pd.read_parquet(path)) == len(frame)
        exports[name] = {"path": path.relative_to(ROOT).as_posix(), "rows": len(frame),
                         "sha256": sha(path), "size_bytes": path.stat().st_size,
                         "missing": {k: int(v) for k, v in frame.isna().sum().items()}}
    manifest["datafiniti_fallback"] = {
        "source": URL, "publisher": "Datafiniti", "license": "CC BY-NC-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
        "source_file": SOURCE.name, "source_sha256": sha(SOURCE),
        "source_size_bytes": SOURCE.stat().st_size,
        "prepared_at": datetime.now(timezone.utc).isoformat(), "seed": SEED,
        "source_category": "Electronics", "b1_sha256": digest,
        "excluded_B1_ids": len(blocked), "excluded_ambiguous_ids": len(ambiguous),
        "excluded_conflicting_texts": len(bad_texts),
        "split": "A 40% des groupes, B2 60%; B2 train/val/test par produit",
        "product_id": "df: + identifiant Datafiniti natif (adaptation V2)",
        "catalog_rating": "Moyenne et nombre des avis A retenus, non note globale du marchand",
        "exports": exports,
        "limitations": ["Petit échantillon historique, non représentatif du marché.",
                        "Pas de descriptions, prix ou preuves de co-achat dans la source utilisée.",
                        "Images non reprises; identifiants auteurs non exportés.",
                        "Recouvrements sémantiques résiduels possibles.",
                        "Adaptation de source et de volume V2 à signaler au professeur."]
    }
    manifest["B2"] = {"source": "Datafiniti", **exports["sentiment_B2.parquet"]}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Catalogue A :", len(catalog), "produits", flush=True)
    print("Avis A2 :", len(reviews), "| Avis B2 :", len(sentiment), flush=True)
    print("Recouvrement produits et textes A2/B2 : 0 (contrôles exacts).", flush=True)
    print("Exports Parquet et manifeste : OK. Ne pas publier les données brutes.", flush=True)


if __name__ == "__main__":
    main()
