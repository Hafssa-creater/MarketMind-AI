"""Construire un pilote A/A2 à partir des fichiers officiels Reviews 2023."""
import argparse
import gzip
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import islice
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import HfApi, HfFileSystem

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
BASE = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw"
URL_META = BASE + "/meta_categories/meta_Electronics.jsonl.gz"
URL_REVIEWS = BASE + "/review_categories/Electronics.jsonl.gz"
SEED = 42
HF_REPO = "McAuley-Lab/Amazon-Reviews-2023"
HF_META = "raw_meta_Electronics"
HF_REVIEWS = "raw_review_Electronics"


def clean(value):
    return " ".join(value.split()) if isinstance(value, str) and value.strip() else None


def normalize(value):
    return (clean(value) or "").casefold()


def number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, TypeError):
        return None


def json_field(value):
    # Types Parquet stables, objets/listes conservés en JSON.
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            pass
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def hf_sources():
    # Lister chaque dossier directement, sans parcourir tout le dépôt.
    api = HfApi()
    current = api.dataset_info(HF_REPO).sha
    known = "758b2e8f09ca2239eeac8fb9cd9ea83d19785f7a"
    revisions = list(dict.fromkeys(rev for rev in (current, known) if rev))
    failures = []
    for revision in revisions:
        sources = {}
        print("Vérification de la révision :", revision, flush=True)
        for config in (HF_META, HF_REVIEWS):
            try:
                entries = api.list_repo_tree(
                    repo_id=HF_REPO, repo_type="dataset", revision=revision,
                    path_in_repo=config, recursive=False
                )
                parts = sorted(entry.path for entry in entries
                               if entry.path.endswith(".parquet"))
            except Exception as exc:
                # Uniquement une absence de dossier/révision justifie un repli.
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status != 404:
                    raise
                parts = []
            print(config, ":", len(parts), "fichiers Parquet", flush=True)
            if not parts:
                failures.append(f"{revision}: {config} absent")
                break
            sources[config] = [f"datasets/{HF_REPO}@{revision}/{p}" for p in parts]
        if len(sources) == 2:
            print("Révision Hugging Face retenue :", revision, flush=True)
            return revision, sources
    raise RuntimeError("Aucune révision commune trouvée : " + "; ".join(failures))


def parquet_rows(paths, limit, stats):
    # Accès distant par plages d'octets ; lots bornés en mémoire.
    fs = HfFileSystem()
    digest = hashlib.sha256()
    stats.update({"format": "parquet", "lines": 0, "line_limit": limit,
                  "canonical_row_bytes": 0, "files_read": []})
    for path in paths:
        if stats["lines"] >= limit:
            break
        print("Lecture :", path.rsplit("/", 1)[-1], flush=True)
        with fs.open(path, "rb", block_size=4 * 1024 * 1024) as stream:
            parquet = pq.ParquetFile(stream)
            stats["files_read"].append({"path": path, "rows": parquet.metadata.num_rows})
            for batch in parquet.iter_batches(batch_size=2048):
                for row in batch.to_pylist():
                    if "parent_asin" not in row:
                        raise ValueError("Schéma source inattendu : parent_asin absent.")
                    if stats["lines"] == 0:
                        stats["first_record_fields"] = sorted(row)
                    serialized = (json.dumps(row, sort_keys=True, ensure_ascii=False, default=str) + "\n").encode("utf-8")
                    digest.update(serialized)
                    stats["canonical_row_bytes"] += len(serialized)
                    stats["lines"] += 1
                    if stats["lines"] % 25000 == 0:
                        print("Lignes lues :", stats["lines"], flush=True)
                    yield row
                    if stats["lines"] >= limit:
                        break
                if stats["lines"] >= limit:
                    break
    stats["prefix_sha256"] = digest.hexdigest()
    stats["hash_definition"] = "JSON canonique UTF-8 des lignes Parquet effectivement lues"


def source_lines(source, limit, stats):
    if isinstance(source, list):
        yield from parquet_rows(source, limit, stats)
        return
    # Lecture d'un préfixe borné, sans télécharger le fichier complet.
    digest = hashlib.sha256()
    if source.startswith("https://"):
        stream = urlopen(Request(source, headers={"User-Agent": "MarketMind-Academic/2.0"}), timeout=60)
        stats["etag"] = stream.headers.get("ETag")
        stats["last_modified"] = stream.headers.get("Last-Modified")
        stats["source_content_length"] = stream.headers.get("Content-Length")
    else:
        stream = open(source, "rb")
        stats["source_content_length"] = Path(source).stat().st_size
    stats["lines"] = 0
    stats["decoded_bytes"] = 0
    with stream, gzip.GzipFile(fileobj=stream) as decoded:
        for line in islice(decoded, limit):
            digest.update(line)
            stats["lines"] += 1
            stats["decoded_bytes"] += len(line)
            record = json.loads(line)
            if not isinstance(record, dict) or "parent_asin" not in record:
                raise ValueError("Schéma source inattendu : parent_asin absent.")
            if stats["lines"] == 1:
                stats["first_record_fields"] = sorted(record.keys())
            if stats["lines"] % 100000 == 0:
                print("Lignes lues :", stats["lines"], flush=True)
            yield record
    stats["prefix_sha256"] = digest.hexdigest()
    stats["line_limit"] = limit


def metadata(record, allow_images):
    descriptions = record.get("description")
    description = clean(" ".join(x for x in descriptions if isinstance(x, str))) if isinstance(descriptions, list) else clean(descriptions)
    categories = record.get("categories")
    path = [clean(x) for x in categories if clean(x)] if isinstance(categories, list) else []
    category = " > ".join(path) or clean(record.get("main_category")) or "Electronics"
    price = number(record.get("price"))
    rating = number(record.get("average_rating"))
    count = number(record.get("rating_number"))
    image_url = None
    if allow_images and isinstance(record.get("images"), list):
        images = [img for img in record["images"] if isinstance(img, dict)]
        images.sort(key=lambda img: img.get("variant") != "MAIN")
        for img in images:
            url = img.get("hi_res") or img.get("large") or img.get("thumb")
            if isinstance(url, str) and url.startswith("https://"):
                image_url = url
                break
    return {
        "product_id": clean(record.get("parent_asin")), "title": clean(record.get("title")),
        "description": description, "features": json_field(record.get("features")),
        "category": category, "price": price if price is not None and price >= 0 else None,
        "currency": "USD" if price is not None and price >= 0 else None,
        "image_url": image_url, "details": json_field(record.get("details")),
        "average_rating": rating if rating is not None and 1 <= rating <= 5 else None,
        "rating_number": int(count) if count is not None and count >= 0 and count.is_integer() else None,
        "store": clean(record.get("store")), "bought_together": json_field(record.get("bought_together"))
    }


def review(record, pid):
    text = clean(record.get("text"))
    rating = number(record.get("rating"))
    if not text or rating not in (1, 2, 3, 4, 5):
        return None
    stamp = record.get("timestamp")
    if stamp is None:
        stamp = record.get("sort_timestamp")
    numeric_stamp = number(stamp)
    if isinstance(stamp, datetime):
        date = pd.to_datetime(stamp, utc=True, errors="coerce")
    else:
        date = pd.NaT if numeric_stamp is None else pd.to_datetime(
            numeric_stamp, unit="ms" if abs(numeric_stamp) >= 1e11 else "s", utc=True, errors="coerce"
        )
    title = clean(record.get("title"))
    # Identifiant déterministe sans conserver l'identifiant utilisateur.
    key = json.dumps([pid, normalize(text), normalize(title), str(date), rating], ensure_ascii=False)
    verified = record.get("verified_purchase")
    return {"review_id": hashlib.sha256(key.encode("utf-8")).hexdigest(),
            "product_id": pid, "text": text, "review_title": title, "timestamp": date,
            "rating": int(rating), "verified_purchase": verified if isinstance(verified, bool) else None}


def main(args):
    # A ne doit pas recouvrir les produits déjà utilisés dans B1.
    b1_path = DATA / "relevance_B1.parquet"
    manifest_path = ROOT / "data/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    b1_hash = hashlib.sha256(b1_path.read_bytes()).hexdigest()
    if b1_hash != manifest["B1"]["sha256"]:
        raise ValueError("B1 différent du manifeste.")
    b1 = pd.read_parquet(b1_path, columns=["product_id", "title"])
    excluded_ids = set(b1["product_id"].map(normalize))
    excluded_titles = set(b1["title"].map(normalize)) - {""}
    b2_path = DATA / "sentiment_B2.parquet"
    b2_ids = set()
    if b2_path.exists():
        b2_ids = set(pd.read_parquet(b2_path, columns=["product_id"])["product_id"].map(normalize))

    revision = None
    meta_source, review_source = args.meta, args.reviews
    if meta_source is None:
        revision, sources = hf_sources()
        meta_source, review_source = sources[HF_META], sources[HF_REVIEWS]

    meta_stats, review_stats = {}, {}
    products = {}
    exclusions = Counter()
    print("Lecture des métadonnées Electronics...", flush=True)
    for raw in source_lines(meta_source, args.meta_lines, meta_stats):
        pid = clean(raw.get("parent_asin"))
        title = clean(raw.get("title"))
        if not pid or not title:
            exclusions["missing_id_or_title"] += 1
            continue
        if normalize(pid) in excluded_ids or normalize(title) in excluded_titles:
            exclusions["B1_parent_or_title"] += 1
            continue
        if normalize(pid) in b2_ids:
            exclusions["B2_parent"] += 1
            continue
        if pid not in products:
            products[pid] = metadata(raw, args.allow_image_urls)
        else:
            exclusions["duplicate_metadata"] += 1
    print("Métadonnées admissibles :", len(products), flush=True)

    # Ne retenir que les avis associés aux métadonnées disponibles.
    # Maximum 5 avis distincts par produit dans le pilote.
    reviews = defaultdict(list)
    seen = defaultdict(set)
    variant_overlap = set()
    print("Lecture des avis Electronics...", flush=True)
    for raw in source_lines(review_source, args.review_lines, review_stats):
        pid = clean(raw.get("parent_asin"))
        if pid not in products:
            continue
        if normalize(raw.get("asin")) in excluded_ids:
            variant_overlap.add(pid)
            continue
        if pid in variant_overlap or len(reviews[pid]) >= 5:
            continue
        row = review(raw, pid)
        if row is None:
            continue
        key = normalize(row["text"])
        if key not in seen[pid]:
            seen[pid].add(key)
            reviews[pid].append(row)

    # Le contrôle des variants couvre le préfixe entier, même après 5 avis.
    eligible = sorted(pid for pid in products if len(reviews[pid]) == 5 and pid not in variant_overlap)
    print("Parents exclus (variants B1 observés) :", len(variant_overlap), flush=True)
    print("Produits avec 5 avis distincts :", len(eligible), flush=True)
    if len(eligible) < 200:
        raise SystemExit("Pilote insuffisant : augmenter les limites de lecture après examen des résultats. Aucun export.")
    selected = sorted(random.Random(SEED).sample(eligible, 200))
    catalog = pd.DataFrame([products[pid] for pid in selected])
    avis = pd.DataFrame([row for pid in selected for row in reviews[pid]])
    for col in ["product_id", "title", "description", "features", "category", "currency",
                "image_url", "details", "store", "bought_together"]:
        catalog[col] = catalog[col].astype("string")
    for col in ["price", "average_rating"]:
        catalog[col] = catalog[col].astype("Float64")
    catalog["rating_number"] = catalog["rating_number"].astype("Int64")
    for col in ["review_id", "product_id", "text", "review_title"]:
        avis[col] = avis[col].astype("string")
    avis["verified_purchase"] = avis["verified_purchase"].astype("boolean")
    avis["timestamp"] = pd.to_datetime(avis["timestamp"], utc=True)
    assert len(catalog) == 200 and len(avis) == 1000
    assert catalog["product_id"].is_unique and avis["review_id"].is_unique
    assert set(avis["product_id"]) == set(catalog["product_id"])
    assert not set(catalog["product_id"].map(normalize)) & (excluded_ids | b2_ids)
    assert not set(catalog["title"].map(normalize)) & excluded_titles
    assert not set(selected) & variant_overlap

    print("Catalogue :", catalog.shape, "| Avis :", avis.shape)
    print("Valeurs manquantes catalogue :", catalog.isna().sum().to_dict())
    print("Distribution des notes :", avis["rating"].value_counts().sort_index().to_dict())
    print("Catégories les plus fréquentes :", catalog["category"].value_counts().head(5).to_dict())

    DATA.mkdir(parents=True, exist_ok=True)
    exports = {}
    for filename, frame in [("catalog_A_pilot.parquet", catalog), ("reviews_A_pilot.parquet", avis)]:
        path = DATA / filename
        frame.to_parquet(path, index=False)
        assert len(pd.read_parquet(path)) == len(frame)
        exports[filename] = {"path": path.relative_to(ROOT).as_posix(), "rows": len(frame),
                             "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                             "size_bytes": path.stat().st_size,
                             "missing": {k: int(v) for k, v in frame.isna().sum().items()}}
    manifest["A_pilot"] = {
        "source": "Amazon Reviews 2023 (McAuley Lab)", "category": "Electronics",
        "urls": {"meta": args.meta or f"https://huggingface.co/datasets/{HF_REPO}/tree/{revision}/{HF_META}",
                 "reviews": args.reviews or f"https://huggingface.co/datasets/{HF_REPO}/tree/{revision}/{HF_REVIEWS}"},
        "source_revision": revision,
        "acquired_at": datetime.now(timezone.utc).isoformat(),
        "authorization_reference": args.authorization_ref,
        "rights": "Usage académique déclaré autorisé par le binôme; aucune redistribution présumée.",
        "image_urls_authorized": args.allow_image_urls,
        "seed": SEED, "meta_prefix": meta_stats, "review_prefix": review_stats,
        "sampling": "Tirage aléatoire de 200 parents dans l'intersection des deux préfixes, 5 premiers avis textuels distincts par parent.",
        "limitations": ["Préfixes bornés non représentatifs de toute la catégorie.",
                        "Sélection favorisant les produits avec au moins 5 avis dans le préfixe.",
                        "Variants non observés et recouvrements sémantiques possibles.",
                        "Catalogue pilote non gelé pour évaluation; A1 authentique et qrels à préparer."],
        "metadata_exclusions": dict(exclusions), "observed_B1_variant_parents_excluded": len(variant_overlap),
        "B1_sha256": b1_hash, "B2_checked": b2_path.exists(),
        "eligible_parents": len(eligible), "exports": exports,
        "ratings": {str(k): int(v) for k, v in avis["rating"].value_counts().items()},
        "status": "Pilote local; validation commune et séparation B2/A2 à confirmer."
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Exports pilote et manifeste : OK", flush=True)
    print("Ne pas publier les Parquet ou les textes d'avis.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-source", action="store_true", help="Vérifier uniquement la liste des fichiers publics")
    parser.add_argument("--authorization-ref",
                        help="Référence réelle de l'autorisation d'usage académique")
    parser.add_argument("--meta", help="Alternative : URL ou fichier local .jsonl.gz")
    parser.add_argument("--reviews", help="Alternative : URL ou fichier local .jsonl.gz")
    parser.add_argument("--meta-lines", type=int, default=100000)
    parser.add_argument("--review-lines", type=int, default=500000)
    parser.add_argument("--allow-image-urls", action="store_true",
                        help="Seulement si l'utilisation des images est également autorisée")
    args = parser.parse_args()
    if args.check_source:
        hf_sources()
        print("Source Parquet localisée ; aucune donnée de produit ou avis lue.")
        raise SystemExit(0)
    if bool(args.meta) != bool(args.reviews):
        parser.error("Fournir les deux sources alternatives ou aucune.")
    reference = (args.authorization_ref or "").strip()
    if min(args.meta_lines, args.review_lines) <= 0 or not reference or reference.upper() == "REFERENCE_AUTORISATION":
        parser.error("Limites positives et référence réelle de l’autorisation académique requises.")
    main(args)
