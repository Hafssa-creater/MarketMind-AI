"""Contrats HTTP Customer. Services réels à raccorder au bloc C6."""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

router = APIRouter(prefix="/api", tags=["Customer"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=100)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("La requête ne peut pas être vide.")
        return value


@router.get("/products")
def products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: str | None = None,
):
    # Aucun catalogue fictif : rendre explicite le service non raccordé.
    raise HTTPException(503, "Catalogue commun non raccordé.")


@router.get("/products/{product_id}")
def product_details(product_id: str):
    raise HTTPException(503, "Catalogue commun non raccordé.")


@router.post("/search")
def search(request: SearchRequest):
    raise HTTPException(503, "Moteur de recherche non raccordé.")
