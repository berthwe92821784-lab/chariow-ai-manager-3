"""
Endpoints de santé du système.
"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.models.base import get_db
from app.core.config import settings

router = APIRouter()


def _get_health_monitor(request: Request):
    return getattr(request.app.state, "health_monitor", None)


@router.get("/")
async def health():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@router.get("/ready")
async def readiness():
    return {"ready": True}


@router.get("/live")
async def liveness():
    return {"alive": True}


@router.get("/extended")
async def health_extended(request: Request):
    """Rapport de santé complet: métriques système, agents surveillés, alertes récentes."""
    health_monitor = _get_health_monitor(request)
    if health_monitor is None:
        return {"status": "unknown", "message": "Health monitor non initialisé"}
    return await health_monitor.get_extended_report()


@router.get("/metrics")
async def health_metrics(request: Request):
    """Dernières métriques système collectées (CPU, RAM, disque, réseau)."""
    health_monitor = _get_health_monitor(request)
    if health_monitor is None:
        return {}
    return await health_monitor.get_metrics()


@router.get("/metrics/history")
async def health_metrics_history(request: Request, limit: int = 100):
    """Historique des métriques système."""
    health_monitor = _get_health_monitor(request)
    if health_monitor is None:
        return []
    return await health_monitor.get_history(limit=limit)


@router.get("/agents")
async def health_agents(request: Request):
    """Statut des agents surveillés (heartbeat, état, compteurs)."""
    health_monitor = _get_health_monitor(request)
    if health_monitor is None:
        return {}
    return await health_monitor.get_agents_status()


@router.get("/alerts")
async def health_alerts(request: Request, limit: int = 50):
    """Alertes récentes déclenchées par le health monitor."""
    health_monitor = _get_health_monitor(request)
    if health_monitor is None:
        return []
    return await health_monitor.get_alerts(limit=limit)

