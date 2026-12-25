"""Validation finale locale : données réelles et contrats HTTP Customer/Seller.
Ne mesure pas la pertinence A1 et ne fabrique pas de complémentarité.
"""
import hashlib
import json
import math
import os
from pathlib import Path
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = os.getenv("MARKETMIND_API_URL", "http://127.0.0.1:8001").rstrip("/")


ROOT = Path(__file__).resolve().parents[1]
HTTP_CHECKS = 0


def check(method, path, expected, payload=None):
    global HTTP_CHECKS
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(BASE_URL + path, data=body, method=method,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=180) as response:
            status = response.status
            data = json.load(response)
    except HTTPError as error:
        status = error.code
        data = json.load(error)
    except URLError as error:
        raise SystemExit(f"Démarrer Uvicorn sur {BASE_URL} : " + str(error))
    assert status == expected, f"{method} {path} : {status}, attendu {expected}"
    if expected in (422, 503):
        assert "detail" in data
    HTTP_CHECKS += 1
    print(f"{method} {path} -> {status} : OK", flush=True)
    return data


def check_file(relative, expected):
    path = ROOT / relative
    assert path.is_file(), f"Fichier local absent : {relative}"
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    assert digest == expected, f"Empreinte incorrecte : {relative}"
    print(f"SHA-256 OK : {relative}", flush=True)


def check_data():
    manifest = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))
    audit = json.loads((ROOT / "reports/day2/audit.json").read_text(encoding="utf-8"))
    check_file(manifest["B1"]["path"], manifest["B1"]["sha256"])
    exports = manifest["datafiniti_fallback"]["exports"]
    for name in ("catalog_A.parquet", "reviews_A.parquet", "sentiment_B2.parquet"):
        check_file(exports[name]["path"], exports[name]["sha256"])
    assert audit["catalog_sha256"] == exports["catalog_A.parquet"]["sha256"]
    for name in ("product_insights.parquet", "sentiment_A2_predictions.parquet"):
        check_file("data/processed/" + name, audit["sha256"][name])
    # L'artefact d'annotation des aspects n'est pas indispensable à l'API.
    evidence = ROOT / "data/processed/aspect_evidence.parquet"
    if evidence.is_file():
        check_file("data/processed/" + evidence.name, audit["sha256"][evidence.name])
    else:
        print("NOTE : aspect_evidence.parquet absent ; requis pour reproduire l'audit des extraits, pas pour l'API.")
    return manifest


def check_search(method, known_ids):
    result = check("POST", "/api/search", 200,
                   {"query": "wireless headphones", "limit": 5, "method": method})
    assert result["method"] == method and len(result["items"]) == 5
    ids = [p["product_id"] for p in result["items"]]
    assert len(set(ids)) == 5 and set(ids) <= known_ids
    scores = [p["retrieval_score"] for p in result["items"]]
    assert all(math.isfinite(s) for s in scores)
    assert all(a >= b for a, b in zip(scores, scores[1:]))
    for p in result["items"]:
        assert p["predicted_label"] in ("E", "S", "C", "I")
        assert 0 <= p["model_confidence"] <= 1
    if method == "Hybrid":
        for p in result["items"]:
            print(p["predicted_label"], "|", p["title"], "|", round(p["retrieval_score"], 5))
    # Vérification du contrat uniquement : les prédictions ne sont pas des qrels.


def main():
    manifest = check_data()
    count = manifest["datafiniti_fallback"]["exports"]["catalog_A.parquet"]["rows"]
    review_count = manifest["datafiniti_fallback"]["exports"]["reviews_A.parquet"]["rows"]
    print("\n=== F01 Catalogue ===")
    health = check("GET", "/api/health", 200)
    assert health["status"] == "ok"
    full = check("GET", "/api/products?page=1&page_size=100", 200)
    assert full["total"] == count and len(full["items"]) == count
    products = full["items"]
    ids = [p["product_id"] for p in products]
    known_ids = set(ids)
    assert len(known_ids) == count
    pages = []
    for page in range(1, math.ceil(count / 7) + 1):
        result = check("GET", f"/api/products?page={page}&page_size=7", 200)
        assert result["total"] == count and result["page"] == page
        pages.extend(p["product_id"] for p in result["items"])
    assert pages == ids
    assert check("GET", f"/api/products?page={math.ceil(count / 7) + 1}&page_size=7", 200)["items"] == []
    for category in full["categories"]:
        result = check("GET", "/api/products?page_size=100&category=" + quote(category, safe=""), 200)
        expected = [p["product_id"] for p in products if p["category"] == category]
        assert result["total"] == len(expected)
        assert [p["product_id"] for p in result["items"]] == expected
    pid = ids[0]
    encoded = quote(pid, safe="")
    assert check("GET", "/api/products/" + encoded, 200)["product_id"] == pid
    check("GET", "/api/products/unknown-product", 404)
    check("GET", "/api/products?page=0", 422)

    print("\n=== F02/F03 Recherche et classification (contrats HTTP) ===")
    for method in ("Hybrid", "BM25", "TF-IDF", "SBERT"):
        check_search(method, known_ids)
    check("POST", "/api/search", 422, {"query": "   ", "limit": 10})
    check("POST", "/api/search", 422, {"query": "usb cable", "limit": 101})
    check("POST", "/api/search", 422, {"query": "usb cable", "method": "invalid"})
    print("F04 Favoris : ajouter/retirer puis actualiser dans React (localStorage).")

    print("\n=== F05 Recommandations ===")
    empty = check("POST", "/api/recommendations", 200, {"favorite_ids": []})
    assert empty["items"] == []
    for favorites in ([pid], ids[:2]):
        reco = check("POST", "/api/recommendations", 200, {"favorite_ids": favorites, "limit": 5})
        suggestions = [p["product_id"] for p in reco["items"]]
        assert len(suggestions) == min(5, count - len(favorites))
        assert len(set(suggestions)) == len(suggestions)
        assert set(suggestions) <= known_ids and not set(suggestions) & set(favorites)
        assert all(math.isfinite(p["similarity"]) and abs(p["similarity"]) <= 1.00001 for p in reco["items"])
    assert check("POST", "/api/recommendations", 200, {"favorite_ids": ids})["items"] == []

    print("\n=== F06/F07 Compléments et comparaison ===")
    for pid in ids:
        complements = check("GET", "/api/products/" + quote(pid, safe="") + "/complements", 200)
        assert complements["product_id"] == pid
        assert complements["items"] == [] and not complements["available"]
    for length in (2, 3):
        comparison = check("POST", "/api/compare", 200, {"product_ids": ids[:length]})
        assert [p["product_id"] for p in comparison["items"]] == ids[:length]
    check("POST", "/api/compare", 422, {"product_ids": [ids[0], ids[0]]})
    check("POST", "/api/compare", 422, {"product_ids": ids[:1]})
    check("POST", "/api/compare", 422, {"product_ids": ids[:4]})
    check("POST", "/api/compare", 404, {"product_ids": [ids[0], "unknown-product"]})

    print("\n=== F08 / Seller : rapprochement des 20 fiches ===")
    dash = check("GET", "/api/seller/dashboard", 200)
    assert dash["total"] == review_count
    seller = {p["id"]: p for p in dash["products"]}
    assert set(seller) == known_ids
    sum_reviews = 0
    for p in products:
        pid = p["product_id"]
        info = check("GET", "/api/products/" + quote(pid, safe="") + "/insights", 200)
        assert info["product_id"] == pid and info["source"] == "seller"
        assert info["review_count"] == p["rating_number"]
        assert sum(info["sentiment_counts"].values()) == info["review_count"]
        for label, n in info["sentiment_counts"].items():
            assert n == sum(k for d, sentiment, k in seller[pid]["rows"] if sentiment == label)
        sum_reviews += info["review_count"]
    assert sum_reviews == review_count
    print(f"\n{HTTP_CHECKS}/{HTTP_CHECKS} contrôles HTTP réussis ; {sum_reviews} avis rapprochés.")
    print("F06 : état indisponible vérifié, pas de cross-selling positif validé.")
    print("F04 et parcours React : validation interactive requise.")
    print("A1 : aucune mesure scientifique produite par ces tests.")


if __name__ == "__main__":
    main()
