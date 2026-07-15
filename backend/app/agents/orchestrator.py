"""
CHARIOW AI MANAGER - Orchestrateur Ultime
Cerveau central du système multi-agents.
Analyse, planifie, distribue, fusionne, optimise.
"""
import asyncio
import time
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from enum import Enum
from pydantic import BaseModel, Field

from ..core.config import settings
from ..core.logging import logger
from ..core.exceptions import OrchestratorException
from .base_agent import BaseAgent, AgentConfig, AgentResult, AgentState


class MissionStatus(str, Enum):
    PENDING = "pending"
    ANALYZING = "analyzing"
    PLANNING = "planning"
    ALLOCATING = "allocating"
    EXECUTING = "executing"
    MERGING = "merging"
    VALIDATING = "validating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MissionPlan(BaseModel):
    """Plan de mission généré par l'orchestrateur."""
    mission_id: str
    objective: str
    complexity_score: float = 0.5
    estimated_duration: int = 300
    required_agents: List[str] = Field(default_factory=list)
    parallel_groups: List[List[str]] = Field(default_factory=list)
    dependencies: Dict[str, List[str]] = Field(default_factory=dict)
    fallback_plan: Optional[Dict] = None
    quality_gates: List[Dict] = Field(default_factory=list)
    input_data: Dict = Field(default_factory=dict)


class MissionReport(BaseModel):
    """Rapport final de mission."""
    mission_id: str
    status: str
    objective: str
    complexity: float
    agents_deployed: List[str]
    overall_quality: float
    needs_revision: bool
    final_output: Dict = Field(default_factory=dict)
    errors: List[Dict] = Field(default_factory=list)
    execution_summary: Dict = Field(default_factory=dict)
    recommendations: List[str] = Field(default_factory=list)
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


class OrchestratorAgent(BaseAgent):
    """
    Orchestrateur ultime - Cerveau central du système multi-agents.

    Capacités:
    - Analyse chaque mission en profondeur
    - Crée des plans intelligents avec dépendances
    - Exécute des agents en parallèle et séquentiel
    - Fusionne les résultats de manière cohérente
    - Corrige les erreurs automatiquement
    - Apprend des stratégies gagnantes
    - Réorganise les priorités dynamiquement
    - Répartit les ressources intelligemment
    - Fonctionne en mode autonome 24/7
    """

    def __init__(self):
        super().__init__(AgentConfig(
            name="Orchestrator",
            agent_type="orchestrator",
            description="Orchestrateur central du système multi-agents CHARIOW",
            priority=1,
            max_retries=2,
            timeout=600,
            auto_improve=True,
            reflection_enabled=True,
            collaboration_enabled=True
        ))
        self.registered_agents: Dict[str, BaseAgent] = {}
        self.mission_history: List[Dict] = []
        self.strategy_scores: Dict[str, float] = {}
        self.active_missions: Dict[str, Dict] = {}
        self.resource_pool = {
            "cpu_usage": 0.0,
            "memory_usage": 0.0,
            "active_agents": 0,
            "queue_depth": 0
        }
        self._mission_lock = asyncio.Lock()
        self._agent_observers: Dict[str, List[Callable]] = {}

    async def _setup(self):
        """Configure l'orchestrateur."""
        logger.info("🎯 Orchestrateur configuré et prêt")
        self._register_builtin_agents()

    def _register_builtin_agents(self):
        try:
            self.register_agent(ProductCreatorAgent())
            logger.info("✅ ProductCreatorAgent auto-enregistré")
        except Exception as e:
            logger.warning(f"⚠️ ProductCreatorAgent: {e}")

    def register_agent(self, agent: BaseAgent) -> bool:
        """
        Enregistre un agent dans le pool.

        Args:
            agent: Instance d'un agent héritant de BaseAgent

        Returns:
            bool: True si l'enregistrement a réussi
        """
        if not isinstance(agent, BaseAgent):
            logger.error(f"❌ Tentative d'enregistrement d'un objet non-agent: {type(agent)}")
            return False

        agent_name = agent.config.name

        if agent_name in self.registered_agents:
            logger.warning(f"⚠️ Agent {agent_name} déjà enregistré, remplacement")

        self.registered_agents[agent_name] = agent

        # Ajoute un observateur pour suivre les changements d'état
        agent.add_observer(self._on_agent_state_change)

        logger.info(f"✅ Agent {agent_name} ({agent.config.agent_type}) enregistré")
        return True

    def unregister_agent(self, agent_name: str) -> bool:
        """Retire un agent du pool."""
        if agent_name in self.registered_agents:
            del self.registered_agents[agent_name]
            logger.info(f"👋 Agent {agent_name} retiré")
            return True
        return False

    def list_agents(self) -> List[Dict]:
        """Liste tous les agents enregistrés avec leur statut."""
        return [
            {
                "name": name,
                "type": agent.config.agent_type,
                "state": agent.state,
                "priority": agent.config.priority,
                "metrics": agent.metrics
            }
            for name, agent in self.registered_agents.items()
        ]

    async def execute_mission(
        self,
        objective: str,
        input_data: Optional[Dict] = None,
        priority: int = 3,
        deadline: Optional[datetime] = None,
        auto_mode: bool = True
    ) -> MissionReport:
        """
        Exécute une mission complète: analyse → plan → exécute → fusionne → valide.

        Args:
            objective: Description de la mission
            input_data: Données d'entrée
            priority: Priorité (1=critique, 5=background)
            deadline: Date limite optionnelle
            auto_mode: Mode autonome (sans intervention humaine)

        Returns:
            MissionReport: Rapport complet de la mission
        """
        mission_id = f"mission_{uuid.uuid4().hex[:8]}_{int(time.time())}"
        input_data = input_data or {}
        started_at = datetime.utcnow().isoformat()

        async with self._mission_lock:
            self.active_missions[mission_id] = {
                "status": MissionStatus.PENDING,
                "started_at": started_at,
                "objective": objective
            }

        logger.info(f"🚀 Mission {mission_id} démarrée: {objective}")

        try:
            # Étape 1: Analyse de la mission
            self._update_mission_status(mission_id, MissionStatus.ANALYZING)
            analysis = await self._analyze_mission(objective, input_data)
            logger.info(f"📊 Analyse terminée: type={analysis['mission_type']}, complexité={analysis['complexity']:.2f}")

            # Étape 2: Création du plan intelligent
            self._update_mission_status(mission_id, MissionStatus.PLANNING)
            plan = await self._create_plan(mission_id, objective, analysis, input_data)
            logger.info(f"📋 Plan créé: {len(plan.required_agents)} agents, {len(plan.parallel_groups)} groupes")

            # Étape 3: Allocation des agents
            self._update_mission_status(mission_id, MissionStatus.ALLOCATING)
            allocated = await self._allocate_agents(plan)
            logger.info(f"🎯 {len(allocated)} agents alloués")

            # Étape 4: Exécution
            self._update_mission_status(mission_id, MissionStatus.EXECUTING)
            results = await self._execute_plan(mission_id, plan, allocated, input_data)
            logger.info(f"⚙️ Exécution terminée: {sum(1 for r in results.values() if r.success)}/{len(results)} succès")

            # Étape 5: Fusion
            self._update_mission_status(mission_id, MissionStatus.MERGING)
            merged = await self._merge_results(results, plan)

            # Étape 6: Validation
            self._update_mission_status(mission_id, MissionStatus.VALIDATING)
            validated = await self._validate_mission(merged, plan)

            # Étape 7: Apprentissage
            await self._learn_from_mission(mission_id, plan, validated)

            # Étape 8: Rapport final
            report = self._generate_report(mission_id, plan, validated, started_at)

            self._update_mission_status(mission_id, MissionStatus.COMPLETED)
            logger.info(f"✅ Mission {mission_id} terminée - Qualité: {report.overall_quality:.2f}")

            return report

        except Exception as e:
            logger.error(f"❌ Mission {mission_id} échouée: {e}")
            self._update_mission_status(mission_id, MissionStatus.FAILED)

            return MissionReport(
                mission_id=mission_id,
                status="failed",
                objective=objective,
                complexity=0.0,
                agents_deployed=[],
                overall_quality=0.0,
                needs_revision=True,
                errors=[{"error": str(e)}],
                started_at=started_at,
                completed_at=datetime.utcnow().isoformat()
            )
        finally:
            # Nettoyage
            if mission_id in self.active_missions:
                del self.active_missions[mission_id]

    async def _analyze_mission(self, objective: str, input_data: Dict) -> Dict:
        """Analyse en profondeur la mission pour déterminer le meilleur plan."""

        # Mapping des types de mission par mots-clés
        mission_types = {
            "product": ["créer", "produit", "ebook", "guide", "checklist", "planner", 
                       "agenda", "journal", "workbook", "template", "pack", "formation",
                       "quiz", "exercice", "fiche", "document"],
            "marketing": ["campagne", "promotion", "email", "newsletter", "publicité",
                         "script", "tunnel", "funnel"],
            "research": ["analyser", "tendance", "marché", "concurrence", "niche",
                        "opportunité", "demande", "prix", "mot-clé", "keyword"],
            "design": ["design", "couverture", "mockup", "bannière", "vignette",
                      "miniature", "publicité", "logo", "flyer", "story", "post",
                      "carrousel", "image", "branding"],
            "video": ["vidéo", "tiktok", "reel", "short", "youtube", "facebook",
                     "promotionnelle", "démonstration", "animation", "voix",
                     "sous-titre", "musique", "transition", "hook"],
            "seo": ["seo", "référencement", "mot-clé", "meta", "titre", "description",
                   "hashtag", "structure", "maillage", "score"],
            "support": ["support", "client", "ticket", "réclamation", "question",
                       "urgence", "aide"],
            "analytics": ["analyser", "rapport", "kpi", "statistique", "tableau",
                         "prévision", "performance"],
            "security": ["sécurité", "anomalie", "menace", "attaque", "fraud",
                        "erreur", "accès", "fuite"]
        }

        # Détection du type
        objective_lower = objective.lower()
        detected_type = "general"
        type_scores = {}

        for mtype, keywords in mission_types.items():
            score = sum(1 for kw in keywords if kw in objective_lower)
            if score > 0:
                type_scores[mtype] = score

        if type_scores:
            detected_type = max(type_scores, key=type_scores.get)

        # Évaluation de la complexité
        complexity = self._calculate_complexity(objective, input_data)

        # Estimation des ressources
        resources = self._estimate_resources(detected_type, complexity)

        # Évaluation de l'urgence
        urgency = self._assess_urgency(input_data)

        return {
            "mission_type": detected_type,
            "complexity": complexity,
            "resources_needed": resources,
            "keywords": self._extract_keywords(objective),
            "urgency": urgency,
            "type_scores": type_scores
        }

    def _calculate_complexity(self, objective: str, input_data: Dict) -> float:
        """Calcule le score de complexité (0.0 - 1.0)."""
        score = 0.0

        # Longueur de l'objectif
        score += min(len(objective) / 500, 0.15)

        # Nombre de sous-tâches implicites
        connectors = ["et", "puis", "ensuite", "aussi", "ainsi que", "de plus"]
        implicit_tasks = sum(objective.lower().count(c) for c in connectors)
        score += min(implicit_tasks * 0.08, 0.25)

        # Données d'entrée complexes
        if isinstance(input_data, dict):
            score += min(len(input_data) * 0.03, 0.15)
            # Données imbriquées
            nested = sum(1 for v in input_data.values() if isinstance(v, (dict, list)))
            score += min(nested * 0.05, 0.1)

        # Spécificité
        specific_words = ["détaillé", "complet", "avancé", "professionnel", "premium",
                         "ultime", "exhaustif", "personnalisé", "sur mesure"]
        specificity = sum(1 for w in specific_words if w in objective.lower())
        score += min(specificity * 0.08, 0.2)

        # Historique de similarité
        similar = [m for m in self.mission_history 
                  if m.get("type") == self._detect_type(objective)]
        if similar and len(similar) >= 3:
            avg_complexity = sum(m.get("actual_complexity", 0.5) for m in similar[-10:]) / min(len(similar), 10)
            score = (score * 0.6 + avg_complexity * 0.4)

        return min(max(score, 0.0), 1.0)

    async def _create_plan(
        self,
        mission_id: str,
        objective: str,
        analysis: Dict,
        input_data: Dict
    ) -> MissionPlan:
        """Crée un plan intelligent avec dépendances et groupes parallèles."""

        # Mapping type -> agents requis
        agent_mapping = {
            "product": ["ProductCreatorAgent", "MarketResearchAgent", "SEOAgent", "DesignAgent"],
            "marketing": ["MarketingAgent", "SocialMediaManagerAgent", "SEOAgent", "AnalyticsAgent"],
            "research": ["MarketResearchAgent", "AnalyticsAgent", "BusinessAdvisorAgent"],
            "design": ["DesignAgent", "ProductCreatorAgent"],
            "video": ["VideoCreatorAgent", "MarketingAgent", "SEOAgent", "DesignAgent"],
            "seo": ["SEOAgent", "MarketingAgent", "AnalyticsAgent"],
            "support": ["CustomerSupportAgent", "AnalyticsAgent"],
            "analytics": ["AnalyticsAgent", "BusinessAdvisorAgent"],
            "security": ["SecurityAgent", "HealthMonitorAgent", "SelfRepairAgent"]
        }

        required = agent_mapping.get(analysis["mission_type"], ["LearningAgent"])

        # Filtre les agents disponibles
        available = [a for a in required if a in self.registered_agents]

        # Fallback si aucun agent spécialisé n'est disponible
        if not available:
            available = ["LearningAgent"] if "LearningAgent" in self.registered_agents else []
            if not available:
                available = list(self.registered_agents.keys())[:3]  # Prend les 3 premiers agents

        # Crée les groupes parallèles et dépendances selon le type
        parallel_groups = []
        dependencies = {}

        mission_type = analysis["mission_type"]

        if mission_type == "product":
            # Phase 1: Recherche en parallèle
            group1 = [a for a in ["MarketResearchAgent", "SEOAgent"] if a in available]
            if group1:
                parallel_groups.append(group1)

            # Phase 2: Création (dépend de la recherche)
            group2 = [a for a in ["ProductCreatorAgent", "DesignAgent"] if a in available]
            if group2:
                parallel_groups.append(group2)
                for agent in group2:
                    dependencies[agent] = [a for a in group1 if a in self.registered_agents]

        elif mission_type == "marketing":
            group1 = [a for a in ["MarketingAgent", "SEOAgent"] if a in available]
            if group1:
                parallel_groups.append(group1)

            group2 = [a for a in ["SocialMediaManagerAgent"] if a in available]
            if group2:
                parallel_groups.append(group2)
                for agent in group2:
                    dependencies[agent] = [a for a in group1 if a in self.registered_agents]

        elif mission_type == "video":
            group1 = [a for a in ["VideoCreatorAgent", "DesignAgent"] if a in available]
            if group1:
                parallel_groups.append(group1)

            group2 = [a for a in ["MarketingAgent", "SEOAgent"] if a in available]
            if group2:
                parallel_groups.append(group2)

        elif mission_type == "research":
            # Tout en parallèle pour la recherche
            parallel_groups = [[a] for a in available]

        else:
            # Par défaut: agents indépendants en parallèle
            parallel_groups = [[a] for a in available]

        # Quality gates
        quality_gates = [
            {
                "stage": "after_phase1",
                "min_score": 0.6,
                "check": "data_completeness",
                "description": "Vérifier que les données de recherche sont complètes"
            },
            {
                "stage": "after_creation",
                "min_score": 0.75,
                "check": "quality_control",
                "description": "Vérifier la qualité des livrables"
            },
            {
                "stage": "final",
                "min_score": settings.ORCHESTRATOR_QUALITY_THRESHOLD,
                "check": "overall_validation",
                "description": "Validation finale de la mission"
            }
        ]

        # Fallback plan
        fallback = {
            "strategy": "sequential_fallback",
            "description": "Exécution séquentielle si le parallèle échoue",
            "agents": available
        }

        return MissionPlan(
            mission_id=mission_id,
            objective=objective,
            complexity_score=analysis["complexity"],
            estimated_duration=int(analysis["resources_needed"].get("estimated_time", 300)),
            required_agents=available,
            parallel_groups=parallel_groups,
            dependencies=dependencies,
            fallback_plan=fallback,
            quality_gates=quality_gates,
            input_data=input_data
        )

    async def _allocate_agents(self, plan: MissionPlan) -> Dict[str, BaseAgent]:
        """Alloue les agents avec gestion intelligente des ressources."""
        allocated = {}
        unavailable = []

        for agent_name in plan.required_agents:
            if agent_name in self.registered_agents:
                agent = self.registered_agents[agent_name]

                # Vérifie la disponibilité
                if agent.state in [AgentState.IDLE, AgentState.COMPLETED, AgentState.FAILED]:
                    allocated[agent_name] = agent
                    self.resource_pool["active_agents"] += 1
                    logger.info(f"✅ Agent {agent_name} alloué")
                else:
                    unavailable.append(agent_name)
                    logger.warning(f"⏳ Agent {agent_name} occupé (état: {agent.state})")
            else:
                unavailable.append(agent_name)
                logger.warning(f"❌ Agent {agent_name} non enregistré")

        # Si des agents sont indisponibles, essaie des alternatives
        if unavailable and len(allocated) < len(plan.required_agents):
            for missing in unavailable:
                # Cherche un agent avec des capacités similaires
                alternative = self._find_alternative_agent(missing)
                if alternative and alternative not in allocated:
                    allocated[alternative] = self.registered_agents[alternative]
                    logger.info(f"🔄 Alternative trouvée: {alternative} pour {missing}")

        return allocated

    async def _execute_plan(
        self,
        mission_id: str,
        plan: MissionPlan,
        agents: Dict[str, BaseAgent],
        input_data: Dict
    ) -> Dict[str, AgentResult]:
        """Exécute le plan avec parallélisation intelligente et gestion des dépendances."""
        results: Dict[str, AgentResult] = {}
        completed: Set[str] = set()
        failed: Set[str] = set()

        for group_idx, group in enumerate(plan.parallel_groups):
            logger.info(f"🚀 Mission {mission_id} - Groupe {group_idx + 1}/{len(plan.parallel_groups)}: {group}")

            # Attend les dépendances du groupe
            await self._wait_for_dependencies(group, plan.dependencies, completed, failed)

            # Prépare les entrées pour ce groupe
            group_inputs = self._prepare_group_inputs(group, plan.dependencies, results, input_data)

            # Exécute en parallèle avec semaphore pour limiter la concurrence
            semaphore = asyncio.Semaphore(settings.AGENT_PARALLEL_LIMIT)

            async def run_with_semaphore(agent_name: str, task_input: Dict):
                async with semaphore:
                    if agent_name in agents:
                        return await self._run_agent_safe(agents[agent_name], task_input)
                    return AgentResult(
                        success=False,
                        error_message=f"Agent {agent_name} non disponible"
                    )

            tasks = []
            for agent_name in group:
                task_input = group_inputs.get(agent_name, input_data)
                tasks.append(run_with_semaphore(agent_name, task_input))

            # Attend tous les résultats du groupe
            group_results = await asyncio.gather(*tasks, return_exceptions=True)

            # Traite les résultats
            for agent_name, result in zip(group, group_results):
                if isinstance(result, Exception):
                    logger.error(f"❌ Erreur {agent_name}: {result}")
                    results[agent_name] = AgentResult(
                        success=False,
                        error_message=str(result),
                        execution_time=0.0
                    )
                    failed.add(agent_name)
                else:
                    results[agent_name] = result
                    if result.success:
                        completed.add(agent_name)
                        logger.info(f"✅ {agent_name} terminé - Qualité: {result.quality_score:.2f}")
                    else:
                        failed.add(agent_name)
                        logger.warning(f"⚠️ {agent_name} échoué: {result.error_message}")

                # Vérifie les quality gates
                if group_idx < len(plan.quality_gates):
                    gate = plan.quality_gates[min(group_idx, len(plan.quality_gates) - 1)]
                    if isinstance(result, AgentResult) and result.quality_score < gate["min_score"]:
                        logger.warning(f"⚠️ Quality gate non atteint pour {agent_name}: "
                                     f"{result.quality_score:.2f} < {gate['min_score']}")
                        # Déclenche QualityControlAgent si disponible
                        if "QualityControlAgent" in self.registered_agents:
                            qc = self.registered_agents["QualityControlAgent"]
                            try:
                                qc_result = await self._run_agent_safe(qc, {
                                    "data": result.data,
                                    "plan": plan.dict(),
                                    "agent_name": agent_name,
                                    "gate": gate
                                })
                                if qc_result.success:
                                    results[agent_name] = qc_result
                                    logger.info(f"🔧 QualityControl a amélioré {agent_name}")
                            except Exception as e:
                                logger.error(f"❌ QualityControl a échoué: {e}")

        return results

    async def _run_agent_safe(self, agent: BaseAgent, task_input: Dict) -> AgentResult:
        """Exécute un agent avec timeout et gestion d'erreur robuste."""
        try:
            return await asyncio.wait_for(
                agent.execute(task_input),
                timeout=agent.config.timeout
            )
        except asyncio.TimeoutError:
            logger.error(f"⏱️ Timeout pour {agent.config.name} après {agent.config.timeout}s")
            return AgentResult(
                success=False,
                error_message=f"Timeout dépassé ({agent.config.timeout}s)",
                execution_time=agent.config.timeout
            )
        except Exception as e:
            logger.error(f"❌ Exception dans {agent.config.name}: {e}")
            return AgentResult(
                success=False,
                error_message=str(e),
                execution_time=0.0
            )

    async def _merge_results(
        self,
        results: Dict[str, AgentResult],
        plan: MissionPlan
    ) -> Dict:
        """Fusionne les résultats de manière cohérente et intelligente."""
        merged = {
            "mission_id": plan.mission_id,
            "objective": plan.objective,
            "success": all(r.success for r in results.values()) if results else False,
            "partial_success": any(r.success for r in results.values()) if results else False,
            "agent_results": {},
            "combined_data": {},
            "quality_summary": {},
            "execution_times": {},
            "errors": [],
            "warnings": []
        }

        for agent_name, result in results.items():
            merged["agent_results"][agent_name] = {
                "success": result.success,
                "quality_score": result.quality_score,
                "execution_time": result.execution_time,
                "retries": result.retries,
                "error": result.error_message,
                "learnings": result.learnings
            }

            if result.data is not None:
                merged["combined_data"][agent_name] = result.data

            merged["quality_summary"][agent_name] = result.quality_score
            merged["execution_times"][agent_name] = result.execution_time

            if result.error_message:
                merged["errors"].append({
                    "agent": agent_name,
                    "error": result.error_message,
                    "severity": "critical" if not result.success else "warning"
                })

            if result.quality_score < 0.6:
                merged["warnings"].append({
                    "agent": agent_name,
                    "warning": f"Qualité faible: {result.quality_score:.2f}",
                    "suggestion": "Revoir la sortie de l'agent"
                })

        # Score global
        if results:
            successful_results = [r for r in results.values() if r.success]
            if successful_results:
                merged["overall_quality"] = sum(
                    r.quality_score for r in successful_results
                ) / len(successful_results)
                merged["total_execution_time"] = sum(
                    r.execution_time for r in results.values()
                )
            else:
                merged["overall_quality"] = 0.0
                merged["total_execution_time"] = 0.0
        else:
            merged["overall_quality"] = 0.0
            merged["total_execution_time"] = 0.0

        # Fusion intelligente des données
        merged["final_output"] = self._intelligent_merge(merged["combined_data"])

        return merged

    def _intelligent_merge(self, data: Dict) -> Dict:
        """Fusionne intelligemment les données de plusieurs agents."""
        merged = {}

        # Agrège les données par type de clé
        for agent_name, agent_data in data.items():
            if isinstance(agent_data, dict):
                for key, value in agent_data.items():
                    if key not in merged:
                        merged[key] = []
                    merged[key].append({
                        "source": agent_name,
                        "value": value,
                        "agent_score": self._get_agent_score(agent_name)
                    })

        # Résolution des conflits
        resolved = {}
        for key, values in merged.items():
            if len(values) == 1:
                resolved[key] = values[0]["value"]
            else:
                # Prend la valeur du meilleur agent
                best = max(values, key=lambda x: x["agent_score"])
                resolved[key] = best["value"]

                # Si les valeurs sont proches, fusionne
                if all(isinstance(v["value"], (str, list)) for v in values):
                    all_values = [v["value"] for v in values]
                    if isinstance(all_values[0], list):
                        resolved[key] = list(set(sum(all_values, [])))
                    elif isinstance(all_values[0], str) and len(all_values) > 1:
                        # Prend le plus long (probablement le plus complet)
                        resolved[key] = max(all_values, key=len)

        return resolved

    def _get_agent_score(self, agent_name: str) -> float:
        """Récupère le score historique d'un agent."""
        agent = self.registered_agents.get(agent_name)
        if agent:
            return agent.metrics.get("average_quality", 0.5)
        return 0.5

    async def _validate_mission(self, merged: Dict, plan: MissionPlan) -> Dict:
        """Validation finale avec quality gates et corrections auto."""
        # Vérifie le quality gate final
        final_gate = plan.quality_gates[-1] if plan.quality_gates else None

        if final_gate and merged.get("overall_quality", 0) < final_gate["min_score"]:
            merged["needs_revision"] = True
            merged["revision_reason"] = (
                f"Quality score {merged['overall_quality']:.2f} < "
                f"{final_gate['min_score']} (seuil requis)"
            )

            # Déclenche QualityControlAgent si disponible
            if "QualityControlAgent" in self.registered_agents:
                try:
                    qc = self.registered_agents["QualityControlAgent"]
                    qc_result = await self._run_agent_safe(qc, {
                        "data": merged,
                        "plan": plan.dict(),
                        "validation_type": "final"
                    })
                    merged["quality_control"] = {
                        "success": qc_result.success,
                        "data": qc_result.data,
                        "quality_score": qc_result.quality_score
                    }

                    # Si QC a amélioré, met à jour le score
                    if qc_result.success and qc_result.quality_score > merged["overall_quality"]:
                        merged["overall_quality"] = qc_result.quality_score
                        merged["needs_revision"] = merged["overall_quality"] < final_gate["min_score"]

                except Exception as e:
                    logger.error(f"❌ QualityControl a échoué: {e}")
                    merged["quality_control_error"] = str(e)
        else:
            merged["needs_revision"] = False

        # Validation structurelle
        if not merged.get("final_output"):
            merged["warnings"].append({
                "type": "empty_output",
                "message": "La sortie finale est vide"
            })

        return merged

    async def _learn_from_mission(self, mission_id: str, plan: MissionPlan, result: Dict):
        """Apprend de la mission pour améliorer les futures exécutions."""
        actual_complexity = result.get("overall_quality", 0.5)

        learning = {
            "mission_id": mission_id,
            "type": self._detect_type(plan.objective),
            "complexity": plan.complexity_score,
            "actual_complexity": actual_complexity,
            "success": result.get("success", False),
            "partial_success": result.get("partial_success", False),
            "quality": result.get("overall_quality", 0),
            "agents_used": plan.required_agents,
            "parallel_groups": len(plan.parallel_groups),
            "total_agents": len(plan.required_agents),
            "successful_agents": sum(1 for r in result.get("agent_results", {}).values() if r.get("success")),
            "failed_agents": sum(1 for r in result.get("agent_results", {}).values() if not r.get("success")),
            "total_execution_time": result.get("total_execution_time", 0),
            "needs_revision": result.get("needs_revision", False),
            "timestamp": datetime.utcnow().isoformat()
        }

        self.mission_history.append(learning)

        # Limite l'historique
        if len(self.mission_history) > 1000:
            self.mission_history = self.mission_history[-500:]

        # Met à jour les scores de stratégie
        strategy_key = f"{learning['type']}_{learning['total_agents']}agents_{learning['parallel_groups']}groups"
        current_score = self.strategy_scores.get(strategy_key, 0.5)
        new_score = (current_score * 0.7 + learning["quality"] * 0.3)
        self.strategy_scores[strategy_key] = new_score

        # Sauvegarde en mémoire
        if self.memory:
            await self.memory.store(
                key=f"mission_{mission_id}",
                value=learning,
                memory_type="long_term",
                category="success" if learning["success"] else "error",
                importance=learning["quality"],
                tags=["mission", learning["type"], "orchestrator"]
            )

        logger.info(f"🧠 Apprentissage mission {mission_id}: "
                   f"stratégie={strategy_key}, score={new_score:.2f}")

    def _generate_report(
        self,
        mission_id: str,
        plan: MissionPlan,
        result: Dict,
        started_at: str
    ) -> MissionReport:
        """Génère le rapport final complet de la mission."""
        return MissionReport(
            mission_id=mission_id,
            status="completed" if result.get("success") else "failed",
            objective=plan.objective,
            complexity=plan.complexity_score,
            agents_deployed=plan.required_agents,
            overall_quality=result.get("overall_quality", 0.0),
            needs_revision=result.get("needs_revision", False),
            final_output=result.get("final_output", {}),
            errors=result.get("errors", []),
            execution_summary={
                "planned_duration": plan.estimated_duration,
                "total_execution_time": result.get("total_execution_time", 0),
                "quality_gates_passed": not result.get("needs_revision", False),
                "successful_agents": result.get("agent_results", {}),
                "warnings": result.get("warnings", [])
            },
            recommendations=self._generate_recommendations(result),
            started_at=started_at,
            completed_at=datetime.utcnow().isoformat()
        )

    def _generate_recommendations(self, result: Dict) -> List[str]:
        """Génère des recommandations basées sur les résultats."""
        recommendations = []

        if result.get("overall_quality", 0) < 0.7:
            recommendations.append(
                "Augmenter la qualité en ajoutant des étapes de validation intermédiaires"
            )

        errors = result.get("errors", [])
        if errors:
            recommendations.append(
                f"Corriger {len(errors)} erreur(s) détectée(s): "
                f"{', '.join(e.get('agent', 'unknown') for e in errors[:3])}"
            )

        warnings = result.get("warnings", [])
        if warnings:
            recommendations.append(
                f"Revoir {len(warnings)} avertissement(s) de qualité"
            )

        if not result.get("success") and result.get("partial_success"):
            recommendations.append(
                "La mission a partiellement réussi - identifier les agents défaillants"
            )

        # Recommandation basée sur le temps d'exécution
        exec_time = result.get("total_execution_time", 0)
        if exec_time > 300:
            recommendations.append(
                f"Temps d'exécution élevé ({exec_time:.0f}s) - optimiser les agents lents"
            )

        return recommendations

    # === Méthodes utilitaires ===

    def _update_mission_status(self, mission_id: str, status: MissionStatus):
        """Met à jour le statut d'une mission active."""
        if mission_id in self.active_missions:
            self.active_missions[mission_id]["status"] = status

    def _on_agent_state_change(self, agent: BaseAgent, old_state: AgentState, new_state: AgentState):
        """Callback appelé quand un agent change d'état."""
        logger.debug(f"📊 Agent {agent.config.name}: {old_state} -> {new_state}")

        if new_state == AgentState.FAILED:
            # Déclenche SelfRepairAgent si disponible
            if "SelfRepairAgent" in self.registered_agents:
                asyncio.create_task(self._trigger_repair(agent))

    async def _trigger_repair(self, agent: BaseAgent):
        """Déclenche la réparation automatique."""
        try:
            repair_agent = self.registered_agents["SelfRepairAgent"]
            await repair_agent.execute({
                "target_agent": agent.config.name,
                "error_context": agent.metrics
            })
        except Exception as e:
            logger.error(f"❌ Auto-réparation échouée: {e}")

    def _find_alternative_agent(self, missing_agent: str) -> Optional[str]:
        """Trouve un agent alternatif avec des capacités similaires."""
        # Mapping des alternatives
        alternatives = {
            "ProductCreatorAgent": ["DesignAgent", "MarketingAgent"],
            "DesignAgent": ["ProductCreatorAgent", "VideoCreatorAgent"],
            "MarketingAgent": ["SocialMediaManagerAgent", "SEOAgent"],
            "SEOAgent": ["MarketingAgent", "AnalyticsAgent"],
            "AnalyticsAgent": ["BusinessAdvisorAgent", "SEOAgent"],
            "CustomerSupportAgent": ["BusinessAdvisorAgent"],
            "VideoCreatorAgent": ["DesignAgent", "MarketingAgent"]
        }

        for alt in alternatives.get(missing_agent, []):
            if alt in self.registered_agents:
                agent = self.registered_agents[alt]
                if agent.state in [AgentState.IDLE, AgentState.COMPLETED]:
                    return alt

        return None

    async def _wait_for_dependencies(
        self,
        group: List[str],
        dependencies: Dict[str, List[str]],
        completed: Set[str],
        failed: Set[str],
        timeout: int = 300
    ):
        """Attend que les dépendances soient satisfaites."""
        start_time = time.time()

        for agent_name in group:
            required = dependencies.get(agent_name, [])

            for dep in required:
                while dep not in completed and dep not in failed:
                    if time.time() - start_time > timeout:
                        logger.warning(f"⏱️ Timeout d'attente dépendance {dep} pour {agent_name}")
                        return
                    await asyncio.sleep(0.5)

    def _prepare_group_inputs(
        self,
        group: List[str],
        dependencies: Dict[str, List[str]],
        previous_results: Dict[str, AgentResult],
        base_input: Dict
    ) -> Dict[str, Dict]:
        """Prépare les entrées pour un groupe d'agents avec résultats des dépendances."""
        inputs = {}

        for agent_name in group:
            agent_input = base_input.copy()

            # Ajoute les résultats des dépendances
            deps = dependencies.get(agent_name, [])
            for dep in deps:
                if dep in previous_results:
                    dep_result = previous_results[dep]
                    if dep_result.success and dep_result.data:
                        agent_input[f"{dep}_result"] = dep_result.data
                        agent_input[f"{dep}_quality"] = dep_result.quality_score

            inputs[agent_name] = agent_input

        return inputs

    def _detect_type(self, objective: str) -> str:
        """Détecte le type de mission."""
        keywords = {
            "product": ["produit", "ebook", "guide", "créer", "template"],
            "marketing": ["marketing", "campagne", "promotion", "email"],
            "research": ["recherche", "analyse", "marché", "tendance"],
            "design": ["design", "graphique", "visuel", "couverture"],
            "video": ["vidéo", "film", "montage", "tiktok"]
        }
        for mtype, kws in keywords.items():
            if any(k in objective.lower() for k in kws):
                return mtype
        return "general"

    def _extract_keywords(self, text: str) -> List[str]:
        """Extrait les mots-clés importants."""
        words = text.lower().split()
        stopwords = {"le", "la", "les", "de", "des", "du", "un", "une", "et", "ou", 
                      "pour", "dans", "sur", "avec", "par", "que", "qui", "ce", "se"}
        return [w.strip(".,;:!?") for w in words 
                if w not in stopwords and len(w) > 3][:15]

    def _assess_urgency(self, input_data: Dict) -> str:
        """Évalue l'urgence de la mission."""
        if input_data.get("urgent") or input_data.get("priority") == 1:
            return "critical"
        if input_data.get("deadline"):
            return "high"
        if input_data.get("priority", 3) <= 2:
            return "high"
        return "normal"

    def _estimate_resources(self, mission_type: str, complexity: float) -> Dict:
        """Estime les ressources nécessaires."""
        base_times = {
            "product": 600, "marketing": 300, "research": 400,
            "design": 300, "video": 800, "seo": 200,
            "support": 100, "analytics": 250, "security": 180
        }
        base = base_times.get(mission_type, 300)

        return {
            "estimated_time": base * (1 + complexity * 2),
            "cpu_estimate": complexity * 0.5,
            "memory_estimate": 100 + complexity * 200,
            "io_estimate": complexity * 0.3
        }

    # === Méthodes abstraites requises par BaseAgent ===

    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        """Génère les étapes pour le BaseAgent."""
        return [
            {"step": "analyze", "description": "Analyser la mission"},
            {"step": "plan", "description": "Créer le plan d'exécution"},
            {"step": "allocate", "description": "Allouer les agents"},
            {"step": "execute", "description": "Exécuter les agents"},
            {"step": "merge", "description": "Fusionner les résultats"},
            {"step": "validate", "description": "Valider la mission"}
        ]

    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        """Exécution spécifique de l'orchestrateur (appelée par BaseAgent.execute)."""
        result = await self.execute_mission(
            objective=task_input.get("objective", "Mission générale"),
            input_data=task_input
        )

        return AgentResult(
            success=result.status == "completed",
            data=result.dict(),
            quality_score=result.overall_quality,
            execution_time=sum(
                r.get("execution_time", 0) 
                for r in result.execution_summary.get("successful_agents", {}).values()
            ) if result.execution_summary else 0
        )

    # === API publique ===

    async def get_mission_status(self, mission_id: str) -> Optional[Dict]:
        """Récupère le statut d'une mission active."""
        return self.active_missions.get(mission_id)

    async def get_active_missions(self) -> List[Dict]:
        """Liste toutes les missions actives."""
        return [
            {"mission_id": mid, **info}
            for mid, info in self.active_missions.items()
        ]

    async def cancel_mission(self, mission_id: str) -> bool:
        """Annule une mission en cours."""
        if mission_id in self.active_missions:
            self.active_missions[mission_id]["status"] = MissionStatus.CANCELLED
            logger.info(f"🚫 Mission {mission_id} annulée")
            return True
        return False

    async def get_best_strategies(self, mission_type: str, limit: int = 5) -> List[Dict]:
        """Récupère les meilleures stratégies pour un type de mission."""
        relevant = [
            {"strategy": k, "score": v}
            for k, v in self.strategy_scores.items()
            if mission_type in k
        ]
        relevant.sort(key=lambda x: x["score"], reverse=True)
        return relevant[:limit]

    async def get_system_health(self) -> Dict:
        """Récupère la santé globale du système."""
        agents_health = {}
        for name, agent in self.registered_agents.items():
            agents_health[name] = {
                "state": agent.state,
                "metrics": agent.metrics,
                "healthy": agent.state not in [AgentState.FAILED, AgentState.RECOVERING]
            }

        return {
            "orchestrator_status": "healthy",
            "registered_agents": len(self.registered_agents),
            "active_missions": len(self.active_missions),
            "total_missions_history": len(self.mission_history),
            "agents_health": agents_health,
            "resource_pool": self.resource_pool,
            "strategies_learned": len(self.strategy_scores)
        }
