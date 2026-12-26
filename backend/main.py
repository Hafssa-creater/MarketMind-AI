from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from backend.customer.router import router as customer_router
from backend.seller.router import router as seller_router

# Un seul backend, deux espaces fonctionnels.
app = FastAPI(title="MarketMind AI", version="2.0.0")


@app.get("/", include_in_schema=False)
def landing():
    # Le frontend est servi séparément par Vite ; la racine API ouvre sa documentation.
    return RedirectResponse("/docs")


@app.get("/api/health")
def health():
    return {"status": "ok", "application": "MarketMind AI"}


app.include_router(customer_router)
# F08 est enregistrée une seule fois par Customer ; pas de route fallback Seller.
app.include_router(seller_router)
