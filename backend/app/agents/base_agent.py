"""
Agent de base - Fondation de tous les agents CHARIOW.
Tout agent hérite de cette classe pour avoir:
- Mémoire longue et courte durée
- Auto-apprentissage
- Raisonnement avancé
- Contrôle qualité
- Monitoring
- Reprise après erreur
"""
import asyncio
import time
import traceback
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Callable
from pydantic import BaseModel, Field

from ..core.config import settings
from ..core.exceptions import AgentException
from ..core.logging import logger
from ..memory.unified_memory import UnifiedMemorySystem


class AgentState(str, Enum):
    IDLE = "idle"
    INITIALIZING = "initializing"
    PLANNING = "planning"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    RECOVERING = "recovering"


class AgentConfig(BaseModel):
    """Configuration d'un agent."""
    name: str
    agent_type: str
    description: str = ""
    learning_rate: float = 0.01
    max_retries: int = 3
    timeout: int = 300
    priority: int = 5
    auto_improve: bool = True
    quality_threshold: float = 0.8
    reflection_enabled: bool = True
    collaboration_enabled: bool = True


class AgentResult(BaseModel):
    """Résultat d'exécution d'un agent."""
    success: bool
    data: Any = None
    quality_score: float = 0.0
    execution_time: float = 0.0
    retries: int = 0
    error_message: Optional[str] = None
    metadata: Dict = Field(default_factory=dict)
    learnings: List[str] = Field(default_factory=list)


class BaseAgent(ABC):
    """
    Agent de base avec capacités avancées.
    """

    def __init__(self, config: AgentConfig):
        self.config = config
        self.state = AgentState.IDLE
        self.memory: Optional[UnifiedMemorySystem] = None
        self.metrics: Dict = {
            "total_runs": 0,
            "successful_runs": 0,
            "failed_runs": 0,
            "average_quality": 0.0,
            "average_execution_time": 0.0,
            "last_run": None
        }
        self.learnings: List[Dict] = []
        self._observers: List[Callable] = []
        self._stop_event = asyncio.Event()

    async def initialize(self, memory: UnifiedMemorySystem):
        """Initialise l'agent avec le système de mémoire."""
        self.state = AgentState.INITIALIZING
        self.memory = memory

        # Charge les apprentissages précédents
        previous_learnings = await self._load_previous_learnings()
        self.learnings = previous_learnings

        await self._setup()
        self.state = AgentState.IDLE
        logger.info(f"✅ Agent {self.config.name} initialisé")

    async def execute(self, task_input: Dict) -> AgentResult:
        """
        Exécute une tâche avec le pipeline complet:
        1. Planification
        2. Réflexion
        3. Exécution
        4. Contrôle qualité
        5. Apprentissage
        """
        start_time = time.time()
        self.state = AgentState.PLANNING

        try:
            # Étape 1: Planification intelligente
            plan = await self._plan(task_input)

            # Étape 2: Réflexion avant action
            if self.config.reflection_enabled:
                reflection = await self._reflect(plan, task_input)
                if reflection.get("should_proceed") is False:
                    return AgentResult(
                        success=False,
                        error_message=f"Réflexion a bloqué l'exécution: {reflection.get('reason')}",
                        execution_time=time.time() - start_time
                    )

            # Étape 3: Exécution avec reprise sur erreur
            self.state = AgentState.RUNNING
            result = await self._execute_with_retry(plan, task_input)

            # Étape 4: Contrôle qualité
            quality_score = await self._quality_control(result)
            result.quality_score = quality_score

            # Étape 5: Apprentissage
            if self.config.auto_improve:
                await self._learn(result, task_input)

            # Mise à jour des métriques
            self._update_metrics(result, time.time() - start_time)

            # Stockage en mémoire
            await self._store_experience(task_input, result)

            self.state = AgentState.COMPLETED
            return result

        except Exception as e:
            self.state = AgentState.FAILED
            logger.error(f"❌ Erreur agent {self.config.name}: {e}")
            logger.error(traceback.format_exc())

            return AgentResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time,
                metadata={"traceback": traceback.format_exc()}
            )

    async def _execute_with_retry(
        self, 
        plan: Dict, 
        task_input: Dict
    ) -> AgentResult:
        """Exécute avec reprise sur erreur."""
        last_error = None

        for attempt in range(self.config.max_retries + 1):
            try:
                result = await self._run(plan, task_input)
                result.retries = attempt
                return result
            except Exception as e:
                last_error = e
                logger.warning(f"⚠️ Tentative {attempt + 1} échouée pour {self.config.name}: {e}")

                if attempt < self.config.max_retries:
                    # Attente exponentielle
                    await asyncio.sleep(2 ** attempt)
                    self.state = AgentState.RECOVERING
                    await self._recover_from_error(e, attempt)

        raise last_error

    async def _plan(self, task_input: Dict) -> Dict:
        """Planifie l'exécution."""
        # Récupère les expériences similaires
        similar = await self.memory.get_similar_experiences(
            context=str(task_input),
            outcome_type="success",
            limit=3
        ) if self.memory else []

        plan = {
            "steps": self._generate_steps(task_input),
            "estimated_duration": 60,
            "resources_needed": [],
            "similar_experiences": similar,
            "risk_assessment": "low"
        }

        return plan

    async def _reflect(self, plan: Dict, task_input: Dict) -> Dict:
        """Réflexion avant action."""
        # Vérifie si des erreurs similaires sont survenues
        similar_errors = await self.memory.get_similar_experiences(
            context=str(task_input),
            outcome_type="failure",
            limit=2
        ) if self.memory else []

        if similar_errors and len(similar_errors) >= 2:
            return {
                "should_proceed": False,
                "reason": f"Trop d'erreurs similaires détectées: {len(similar_errors)}"
            }

        return {"should_proceed": True}

    async def _quality_control(self, result: AgentResult) -> float:
        """Contrôle qualité du résultat."""
        score = 0.0

        # Succès de base
        if result.success:
            score += 0.4

        # Données présentes
        if result.data is not None:
            score += 0.3

        # Pas d'erreur
        if not result.error_message:
            score += 0.2

        # Temps d'exécution raisonnable
        if result.execution_time < self.config.timeout * 0.8:
            score += 0.1

        return min(score, 1.0)

    async def _learn(self, result: AgentResult, task_input: Dict):
        """Apprentissage automatique."""
        learning = {
            "timestamp": datetime.utcnow().isoformat(),
            "input_summary": str(task_input)[:200],
            "success": result.success,
            "quality_score": result.quality_score,
            "execution_time": result.execution_time,
            "learnings": result.learnings
        }

        self.learnings.append(learning)

        # Limite les apprentissages
        if len(self.learnings) > 1000:
            self.learnings = self.learnings[-500:]

        # Sauvegarde
        if self.memory:
            await self.memory.store(
                key=f"learning_{self.config.name}_{datetime.utcnow().timestamp()}",
                value=learning,
                memory_type="long_term",
                category="success" if result.success else "error",
                importance=result.quality_score
            )

    def _update_metrics(self, result: AgentResult, execution_time: float):
        """Met à jour les métriques."""
        self.metrics["total_runs"] += 1
        if result.success:
            self.metrics["successful_runs"] += 1
        else:
            self.metrics["failed_runs"] += 1

        # Moyenne mobile
        n = self.metrics["total_runs"]
        self.metrics["average_quality"] = (
            (self.metrics["average_quality"] * (n - 1) + result.quality_score) / n
        )
        self.metrics["average_execution_time"] = (
            (self.metrics["average_execution_time"] * (n - 1) + execution_time) / n
        )
        self.metrics["last_run"] = datetime.utcnow().isoformat()

    async def _store_experience(self, task_input: Dict, result: AgentResult):
        """Stocke l'expérience en mémoire."""
        if self.memory:
            await self.memory.store(
                key=f"run_{self.config.name}_{datetime.utcnow().timestamp()}",
                value={
                    "input": task_input,
                    "result": result.dict(),
                    "metrics": self.metrics
                },
                memory_type="all",
                category="success" if result.success else "error",
                importance=result.quality_score,
                tags=[self.config.agent_type, "execution"]
            )

    async def _load_previous_learnings(self) -> List[Dict]:
        """Charge les apprentissages précédents."""
        if self.memory:
            memories = await self.memory.search(
                query=f"agent:{self.config.name} learning",
                category="success",
                limit=50
            )
            return [m["metadata"] for m in memories if "metadata" in m]
        return []

    async def _recover_from_error(self, error: Exception, attempt: int):
        """Tente de récupérer d'une erreur."""
        logger.info(f"🔄 Récupération tentative {attempt + 1} pour {self.config.name}")
        # Surchargé par les agents spécifiques

    def add_observer(self, callback: Callable):
        """Ajoute un observateur de changement d'état."""
        self._observers.append(callback)

    def _notify_observers(self, old_state: AgentState, new_state: AgentState):
        """Notifie les observateurs."""
        for observer in self._observers:
            try:
                observer(self, old_state, new_state)
            except Exception:
                pass

    @abstractmethod
    async def _setup(self):
        """Configuration spécifique de l'agent."""
        pass

    @abstractmethod
    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        """Logique d'exécution spécifique."""
        pass

    @abstractmethod
    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        """Génère les étapes d'exécution."""
        pass

    async def get_status(self) -> Dict:
        """Retourne le statut complet."""
        return {
            "name": self.config.name,
            "state": self.state,
            "metrics": self.metrics,
            "config": self.config.dict(),
            "learnings_count": len(self.learnings)
        }

    async def pause(self):
        """Met l'agent en pause."""
        self.state = AgentState.PAUSED
        self._stop_event.set()

    async def resume(self):
        """Reprend l'agent."""
        self.state = AgentState.IDLE
        self._stop_event.clear()

    async def shutdown(self):
        """Arrêt propre."""
        self.state = AgentState.IDLE
        logger.info(f"👋 Agent {self.config.name} arrêté")
