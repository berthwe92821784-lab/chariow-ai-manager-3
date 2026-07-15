"""
Endpoints pour les clients.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.models.base import get_db
from app.models.customer import Customer

router = APIRouter()


@router.get("/")
async def list_customers(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Liste tous les clients."""
    customers = db.query(Customer).offset(skip).limit(limit).all()
    return customers


@router.get("/{customer_id}")
async def get_customer(customer_id: int, db: Session = Depends(get_db)):
    """Récupère un client par ID."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Client non trouvé")
    return customer
