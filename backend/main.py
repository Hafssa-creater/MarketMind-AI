from fastapi import FastAPI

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
