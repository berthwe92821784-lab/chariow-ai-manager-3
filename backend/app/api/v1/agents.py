"""
Endpoints pour les agents IA.
"""
from fastapi import APIRouter, HTTPException, Request
from typing import List, Dict

from app.agents.base_agent import AgentConfig, AgentState
from app.agents.orchestrator import OrchestratorAgent

router = APIRouter()


def get_orchestrator(request: Request) -> OrchestratorAgent:
    """Récupère l'orchestrateur depuis l'app state (singleton)."""
    orch = getattr(request.app.state, "orchestrator", None)
    if orch is None:
        orch = OrchestratorAgent()
        request.app.state.orchestrator = orch
    return orch


@router.get("/", response_model=List[Dict])
async def list_agents(request: Request):
    """Liste tous les agents enregistrés."""
    orchestrator = get_orchestrator(request)
    return orchestrator.list_agents()


@router.get("/{agent_name}/status")
async def get_agent_status(agent_name: str, request: Request):
    """Récupère le statut d'un agent."""
    orchestrator = get_orchestrator(request)
    if agent_name not in orchestrator.registered_agents:
        raise HTTPException(status_code=404, detail=f"Agent {agent_name} non trouvé")
    agent = orchestrator.registered_agents[agent_name]
    return await agent.get_status()


@router.post("/{agent_name}/execute")
async def execute_agent(agent_name: str, task_input: dict, request: Request):
    """Exécute une tâche sur un agent."""
    orchestrator = get_orchestrator(request)
    if agent_name not in orchestrator.registered_agents:
        raise HTTPException(status_code=404, detail=f"Agent {agent_name} non trouvé")
    agent = orchestrator.registered_agents[agent_name]
    result = await agent.execute(task_input)
    return result.dict()


@router.get("/{agent_name}/metrics")
async def get_agent_metrics(agent_name: str, request: Request):
    """Récupère les métriques d'un agent."""
    orchestrator = get_orchestrator(request)
    if agent_name not in orchestrator.registered_agents:
        raise HTTPException(status_code=404, detail=f"Agent {agent_name} non trouvé")
    return orchestrator.registered_agents[agent_name].metrics
