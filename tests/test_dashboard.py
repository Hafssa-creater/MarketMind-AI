from datetime import date
from fastapi.testclient import TestClient
from backend.main import app
from backend.seller.router import select

client=TestClient(app)
url="/api/seller/dashboard"

def test_totals():
    assert client.get(url).json()["total"]==3045
    for key,n in [("positive",2800),("negative",125),("neutral",120)]:
        assert client.get(url,params={"sentiment":key}).json()["total"]==n

def test_period():
    assert client.get(url+"?start=2020-01-01").json()["total"]==0
    assert client.get(url+"?start=2018-01-01&end=2017-01-01").status_code==422
    assert client.get(url+"?product_id=inconnu").status_code==404
    products=[dict(id="vide",rows=[]),dict(id="test",rows=[("", "positive",1),("2017-01-01","negative",2)])]
    assert select(products,"vide")["total"]==0
    assert select(products)["undated"]==1
    assert select(products,end=date(2017,1,1))["total"]==2

def test_f08_and_suggestions():
    items=client.get(url).json()["products"]
    assert len(items)==20
    for p in items:
        pid=p["id"]
        info=client.get(f"/api/products/{pid}/insights").json()
        assert info["source"]=="seller"
        assert info["review_count"]==sum(n for d,s,n in p["rows"])
        for k,v in info["sentiment_counts"].items():
            assert v==sum(n for d,s,n in p["rows"] if s==k)
        actions=client.get(f"/api/seller/products/{pid}/suggestions").json()["suggestions"]
        assert actions==p["suggestions"]
        for a in actions:
            assert a["count"]>=2 and any(all(a[k]==e[k] for k in ("excerpt","aspect","polarity")) for e in info["evidence"])
            assert any(t["aspect"]==a["aspect"] and t["review_count"]==a["count"] for t in info[a["polarity"]+"_aspects"])
        if not info["evidence"]:
            assert not actions

def test_shared_routes():
    # OpenAPI est compatible avec les routeurs FastAPI inclus (y compris lazy).
    paths = app.openapi()["paths"]
    assert paths["/api/products/{product_id}/insights"]["get"]["tags"] == ["Customer"]
    assert "/api/search" in paths
    assert "/api/recommendations" in paths
    assert "/api/seller/dashboard" in paths
    assert "/api/seller/products/{product_id}/suggestions" in paths
    assert client.get("/api/health").json()["status"] == "ok"
