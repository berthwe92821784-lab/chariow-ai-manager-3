"""
Endpoints pour les produits.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.models.base import get_db
from app.models.product import Product

router = APIRouter()


@router.get("/")
async def list_products(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Liste tous les produits."""
    products = db.query(Product).offset(skip).limit(limit).all()
    return products


@router.get("/{product_id}")
async def get_product(product_id: int, db: Session = Depends(get_db)):
    """Récupère un produit par ID."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Produit non trouvé")
    return product
