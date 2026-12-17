from fastapi import FastAPI
from backend.customer.router import router as customer_router

# Initialisation du backend
app = FastAPI(
    title="MarketMind AI",
    version="2.0.0"
)


# Route de verification du serveur
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "application": "MarketMind AI"
    }


# Enregistrement des routes Customer dans le backend commun
app.include_router(customer_router)
