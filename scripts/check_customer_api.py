"""Tests HTTP du squelette Customer, sans catalogue ni modèle fictif."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = "http://127.0.0.1:8000"


def check(method, path, expected, payload=None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(BASE_URL + path, data=body, method=method,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=10) as response:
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
    check("GET", "/api/products", 503)
    check("GET", "/api/products/test-id", 503)
    check("POST", "/api/search", 503, {"query": "usb cable", "limit": 10})
    check("POST", "/api/search", 422, {"query": "   ", "limit": 10})
    check("POST", "/api/search", 422, {"query": "usb cable", "limit": 101})
    check("GET", "/api/products?page=0", 422)
    print("7/7 tests HTTP du squelette réussis.")
    print("Catalogue et recherche réels restent à raccorder.")
