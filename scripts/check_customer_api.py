"""Tests HTTP du catalogue réel et de la recherche Customer."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = "http://127.0.0.1:8000"


def check(method, path, expected, payload=None):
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
        raise SystemExit("Démarrer Uvicorn sur le port 8000 : " + str(error))
    assert status == expected, f"{method} {path} : {status}, attendu {expected}"
    if expected in (422, 503):
        assert "detail" in data
    print(f"{method} {path} -> {status} : OK")
    return data


if __name__ == "__main__":
    health = check("GET", "/api/health", 200)
    assert health["status"] == "ok"
    catalog = check("GET", "/api/products?page=1&page_size=20", 200)
    assert catalog["total"] == 20 and len(catalog["items"]) == 20
    assert len({p["product_id"] for p in catalog["items"]}) == 20
    product = catalog["items"][0]
    from urllib.parse import quote
    details = check("GET", "/api/products/" + quote(product["product_id"], safe=""), 200)
    assert details["product_id"] == product["product_id"]
    check("GET", "/api/products/unknown-product", 404)
    # Une requête de validation fonctionnelle, pas une évaluation indépendante A1.
    result = check("POST", "/api/search", 200, {"query": "wireless headphones", "limit": 5})
    assert result["method"] == "Hybrid" and len(result["items"]) == 5
    assert all(p["predicted_label"] in ("E", "S", "C", "I") and
               0 <= p["model_confidence"] <= 1 for p in result["items"])
    for p in result["items"]:
        print(p["predicted_label"], "|", p["title"], "|", round(p["score"], 5))
    check("POST", "/api/search", 422, {"query": "   ", "limit": 10})
    check("POST", "/api/search", 422, {"query": "usb cable", "limit": 101})
    check("GET", "/api/products?page=0", 422)
    print("8/8 tests HTTP fonctionnels réussis.")
