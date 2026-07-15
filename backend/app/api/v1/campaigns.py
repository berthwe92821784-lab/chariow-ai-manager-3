"""
Endpoints pour les campagnes marketing.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.models.base import get_db
from app.models.campaign import Campaign

router = APIRouter()


@router.get("/")
async def list_campaigns(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Liste toutes les campagnes."""
    campaigns = db.query(Campaign).offset(skip).limit(limit).all()
    return campaigns


@router.get("/{campaign_id}")
async def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    """Récupère une campagne par ID."""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campagne non trouvée")
    return campaign
