"""
Endpoints pour les commandes.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.models.base import get_db
from app.models.order import Order

router = APIRouter()


@router.get("/")
async def list_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Liste toutes les commandes."""
    orders = db.query(Order).offset(skip).limit(limit).all()
    return orders


@router.get("/{order_id}")
async def get_order(order_id: int, db: Session = Depends(get_db)):
    """Récupère une commande par ID."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Commande non trouvée")
    return order
