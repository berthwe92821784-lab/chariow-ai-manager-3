"""
Endpoints pour les analytics.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.models.base import get_db
from app.models.analytics import AnalyticsReport, KPI

router = APIRouter()


@router.get("/reports")
async def list_reports(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Liste tous les rapports d'analytics."""
    reports = db.query(AnalyticsReport).offset(skip).limit(limit).all()
    return reports


@router.get("/kpis")
async def list_kpis(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Liste tous les KPIs."""
    kpis = db.query(KPI).offset(skip).limit(limit).all()
    return kpis
