"""
MarketResearchAgent - Agent spécialisé dans l'étude de marché et l'analyse concurrentielle.
"""
import json
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.config import settings
from ..core.exceptions import AgentException
from ..core.logging import logger
from .base_agent import BaseAgent, AgentConfig, AgentResult, AgentState


class MarketResearchAgent(BaseAgent):
    """Agent d'étude de marché pour identifier les tendances, niches et opportunités."""

    RESEARCH_TYPES = [
        "niche_analysis", "competitor_analysis", "trend_forecast",
        "pricing_research", "audience_research", "keyword_research",
        "demand_analysis", "gap_analysis"
    ]

    def __init__(self, llm_service=None):
        super().__init__(AgentConfig(
            name="MarketResearchAgent",
            agent_type="market_research",
            description="Analyse de marché, tendances, concurrence et opportunités",
            priority=3, max_retries=3, timeout=300,
            auto_improve=True, reflection_enabled=True, collaboration_enabled=True
        ))
        self._llm_service = llm_service

    async def _setup(self):
        logger.info("🔍 MarketResearchAgent configuré")

    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        research_type = task_input.get("research_type", "niche_analysis")
        steps = [
            {"step": "define_scope", "description": "Définir le périmètre de recherche", "estimated_time": 10},
            {"step": "gather_data", "description": f"Collecter données ({research_type})", "estimated_time": 60},
            {"step": "analyze", "description": "Analyser et synthétiser", "estimated_time": 45},
            {"step": "generate_insights", "description": "Générer insights actionnables", "estimated_time": 30},
            {"step": "validate", "description": "Valider la qualité des insights", "estimated_time": 15},
        ]
        return steps

    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        start_time = time.time()
        try:
            scope = self._define_scope(task_input)
            data = await self._gather_data(scope)
            analysis = self._analyze_data(data, scope)
            insights = await self._generate_insights(analysis, scope)
            validation = self._validate_research(data, analysis, insights)

            result_data = {
                "scope": scope,
                "raw_data": data,
                "analysis": analysis,
                "insights": insights,
                "validation": validation,
                "generated_at": datetime.utcnow().isoformat()
            }
            return AgentResult(
                success=True,
                data=result_data,
                quality_score=validation["score"],
                execution_time=time.time() - start_time
            )
        except Exception as e:
            logger.error(f"❌ [MarketResearch] {e}")
            return AgentResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )

    def _define_scope(self, task_input: Dict) -> Dict:
        rtype = task_input.get("research_type", "niche_analysis").lower().strip()
        if rtype not in self.RESEARCH_TYPES:
            rtype = "niche_analysis"
        return {
            "research_type": rtype,
            "topic": task_input.get("topic", ""),
            "market": task_input.get("market", "france"),
            "language": task_input.get("language", "fr"),
            "depth": task_input.get("depth", "standard"),
            "time_range": task_input.get("time_range", "last_12_months"),
        }

    async def _gather_data(self, scope: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = self._build_research_prompt(scope)
                resp = await self._llm_service.generate(
                    prompt=prompt,
                    system="Tu es un expert en étude de marché digital. Réponds en JSON structuré.",
                    temperature=0.5,
                    max_tokens=2500
                )
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM research fallback: {e}")
        return self._fallback_data(scope)

    def _build_research_prompt(self, scope: Dict) -> str:
        rtype = scope["research_type"]
        topic = scope["topic"]
        templates = {
            "niche_analysis": f"""Analyse de niche pour: {topic}
Retourne un JSON avec: market_size, growth_rate, competition_level, entry_barriers, target_segments, profitability_score(0-1), key_players[], opportunities[], risks[]""",
            "competitor_analysis": f"""Analyse concurrentielle pour: {topic}
Retourne un JSON avec: direct_competitors[], indirect_competitors[], their_strengths[], their_weaknesses[], differentiation_opportunities[], price_range{{min,max,currency}}, market_share_estimate""",
            "trend_forecast": f"""Prévision de tendances pour: {topic}
Retourne un JSON avec: current_trends[], emerging_trends[], declining_trends[], 6_month_forecast[], 12_month_forecast[], confidence_score(0-1)""",
            "pricing_research": f"""Recherche de prix pour: {topic}
Retourne un JSON avec: price_points[], optimal_price_range{{min,max}}, perceived_value_factors[], price_sensitivity, recommended_strategy""",
            "audience_research": f"""Recherche audience pour: {topic}
Retourne un JSON avec: demographics{{age,gender,income,location}}, psychographics{{interests,values,pain_points}}, behaviors{{channels,content_preferences,buying_habits}}, personas[]""",
            "keyword_research": f"""Recherche de mots-clés pour: {topic}
Retourne un JSON avec: primary_keywords[], long_tail_keywords[], search_volume_estimate, competition_level, seasonality_trends[], content_gaps[]""",
            "demand_analysis": f"""Analyse de demande pour: {topic}
Retourne un JSON avec: current_demand_level, demand_trend, seasonal_patterns[], peak_periods[], total_addressable_market, serviceable_addressable_market""",
            "gap_analysis": f"""Analyse de gaps pour: {topic}
Retourne un JSON avec: underserved_segments[], unmet_needs[], content_gaps[], product_gaps[], service_gaps[], opportunity_score(0-1), recommended_actions[]""",
        }
        return templates.get(rtype, templates["niche_analysis"])

    def _fallback_data(self, scope: Dict) -> Dict:
        topic = scope["topic"] or "Marché Digital"
        rtype = scope["research_type"]
        fallbacks = {
            "niche_analysis": {
                "market_size": "€50M-100M", "growth_rate": "15-25%",
                "competition_level": "moyenne", "entry_barriers": "faibles",
                "target_segments": ["freelances", "PME", "entrepreneurs"],
                "profitability_score": 0.72,
                "key_players": ["LeaderA", "LeaderB", "NichePlayer"],
                "opportunities": ["Contenu spécialisé", "Prix compétitifs", "Service personnalisé"],
                "risks": ["Saturation", "Changement algorithmes", "Concurrence prix"]
            },
            "competitor_analysis": {
                "direct_competitors": [{"name": "CompA", "strength": "marque"}],
                "indirect_competitors": [{"name": "AltB", "strength": "prix"}],
                "differentiation_opportunities": ["Qualité premium", "Support 24/7", "Garantie étendue"],
                "price_range": {"min": 9.99, "max": 49.99, "currency": "EUR"}
            },
            "trend_forecast": {
                "current_trends": ["IA générative", "Micro-learning", "Communautés privées"],
                "emerging_trends": ["Agents autonomes", "Personnalisation IA", "Contenu interactif"],
                "confidence_score": 0.68
            },
            "pricing_research": {
                "price_points": [9.99, 19.99, 29.99, 49.99],
                "optimal_price_range": {"min": 19.99, "max": 39.99},
                "recommended_strategy": "value-based pricing"
            },
            "audience_research": {
                "demographics": {"age": "25-45", "gender": "mixte", "income": "moyen-sup"},
                "psychographics": {"interests": ["business", "productivité"], "pain_points": ["manque de temps", "trop d'info"]},
                "personas": [{"name": "Entrepreneur débutant", "needs": "guidance"}]
            },
            "keyword_research": {
                "primary_keywords": [topic.lower(), "guide", "template"],
                "long_tail_keywords": [f"comment {topic.lower()}", f"meilleur {topic.lower()}"],
                "competition_level": "moyenne"
            },
            "demand_analysis": {
                "current_demand_level": "croissante",
                "total_addressable_market": "€500M",
                "serviceable_addressable_market": "€50M"
            },
            "gap_analysis": {
                "underserved_segments": ["débutants", "non-tech"],
                "unmet_needs": ["simplification", "accompagnement"],
                "opportunity_score": 0.75,
                "recommended_actions": ["Créer contenu entry-level", "Offrir support email", "Prix accessible"]
            }
        }
        result = fallbacks.get(rtype, fallbacks["niche_analysis"])
        result["_fallback"] = True
        result["_topic"] = topic
        return result

    def _analyze_data(self, data: Dict, scope: Dict) -> Dict:
        analysis = {
            "summary": f"Analyse {scope['research_type']} pour {scope['topic']}",
            "key_findings": [],
            "strengths": [],
            "weaknesses": [],
            "opportunities": [],
            "threats": [],
            "recommendations": []
        }
        if "opportunities" in data:
            analysis["opportunities"] = data["opportunities"]
        if "risks" in data:
            analysis["threats"] = data["risks"]
        if "key_players" in data:
            analysis["competitive_landscape"] = data["key_players"]
        if "profitability_score" in data:
            analysis["profitability_score"] = data["profitability_score"]
        analysis["swot_score"] = self._calculate_swot_score(analysis)
        return analysis

    async def _generate_insights(self, analysis: Dict, scope: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"""Basé sur cette analyse: {json.dumps(analysis, ensure_ascii=False)[:1000]}
Génère 3-5 insights actionnables pour un entrepreneur digital. Format JSON: insights[{{title, description, action, impact_score(0-1), difficulty(1-5)}}]"""
                resp = await self._llm_service.generate(prompt=prompt, temperature=0.7, max_tokens=1500)
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM insights fallback: {e}")
        return {
            "insights": [
                {"title": "Opportunité confirmée", "description": f"Le marché {scope['topic']} montre un potentiel", "action": "Lancer un MVP rapidement", "impact_score": 0.8, "difficulty": 2},
                {"title": "Différenciation par le service", "description": "La concurrence se concentre sur le prix", "action": "Offrir un support premium", "impact_score": 0.75, "difficulty": 3},
                {"title": "Contenu éducatif", "description": "Les débutants sont sous-servis", "action": "Créer des guides entry-level", "impact_score": 0.7, "difficulty": 2}
            ],
            "_fallback": True
        }

    def _validate_research(self, data: Dict, analysis: Dict, insights: Dict) -> Dict:
        score = 0.0
        errors = []
        checks = [
            (len(data) > 3, 0.2),
            ("_fallback" not in data, 0.15),
            (len(analysis.get("opportunities", [])) >= 2, 0.15),
            (analysis.get("swot_score", 0) > 0.5, 0.15),
            (len(insights.get("insights", [])) >= 2, 0.2),
            (insights.get("insights", [{}])[0].get("impact_score", 0) > 0.5, 0.15),
        ]
        for passed, points in checks:
            if passed:
                score += points
        score = min(score, 1.0)
        return {"valid": score >= 0.5, "score": round(score, 2), "errors": errors}

    def _calculate_swot_score(self, analysis: Dict) -> float:
        score = 0.0
        for key in ["strengths", "weaknesses", "opportunities", "threats"]:
            items = analysis.get(key, [])
            score += min(len(items) * 0.1, 0.25)
        return min(score, 1.0)

    async def research(self, topic: str, research_type: str = "niche_analysis", **kwargs) -> AgentResult:
        return await self.execute({
            "topic": topic,
            "research_type": research_type,
            **kwargs
        })
