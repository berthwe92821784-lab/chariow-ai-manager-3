"""
Endpoints pour l'orchestrateur.
"""
from fastapi import APIRouter, HTTPException, Request
from typing import Optional
from datetime import datetime

from app.agents.orchestrator import OrchestratorAgent, MissionReport

router = APIRouter()


def get_orchestrator(request: Request) -> OrchestratorAgent:
    """Récupère l'orchestrateur depuis l'app state (singleton)."""
    orch = getattr(request.app.state, "orchestrator", None)
    if orch is None:
        orch = OrchestratorAgent()
        request.app.state.orchestrator = orch
    return orch


@router.post("/mission", response_model=dict)
async def create_mission(
    objective: str,
    input_data: Optional[dict] = None,
    priority: int = 3,
    auto_mode: bool = True,
    request: Request = None
):
    """Crée et exécute une nouvelle mission."""
    orchestrator = get_orchestrator(request)
    report = await orchestrator.execute_mission(
        objective=objective,
        input_data=input_data or {},
        priority=priority,
        auto_mode=auto_mode
    )
    return report.dict()


@router.get("/missions/active")
async def get_active_missions(request: Request):
    """Liste les missions actives."""
    orchestrator = get_orchestrator(request)
    return await orchestrator.get_active_missions()


@router.get("/missions/{mission_id}")
async def get_mission_status(mission_id: str, request: Request):
    """Récupère le statut d'une mission."""
    orchestrator = get_orchestrator(request)
    status = await orchestrator.get_mission_status(mission_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Mission non trouvée")
    return status


@router.get("/health")
async def get_system_health(request: Request):
    """Récupère la santé globale du système."""
    orchestrator = get_orchestrator(request)
    return await orchestrator.get_system_health()


@router.get("/strategies/{mission_type}")
async def get_best_strategies(mission_type: str, limit: int = 5, request: Request = None):
    """Récupère les meilleures stratégies pour un type de mission."""
    orchestrator = get_orchestrator(request)
    return await orchestrator.get_best_strategies(mission_type, limit)


@router.post("/agents/{agent_name}/register")
async def register_agent_manual(agent_name: str, request: Request):
    """Endpoint pour vérifier l'enregistrement d'un agent (debug)."""
    orchestrator = get_orchestrator(request)
    if agent_name in orchestrator.registered_agents:
        return {"registered": True, "agent": agent_name, "status": orchestrator.registered_agents[agent_name].state}
    return {"registered": False, "available_agents": list(orchestrator.registered_agents.keys())}
