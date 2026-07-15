"""
MarketingAgent - Agent spécialisé dans les campagnes marketing (emails, funnels, copywriting).
"""
import json
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.config import settings
from ..core.exceptions import AgentException
from ..core.logging import logger
from .base_agent import BaseAgent, AgentConfig, AgentResult, AgentState


class MarketingAgent(BaseAgent):
    """Agent marketing pour créer campagnes, funnels de vente et séquences d'emails."""

    CAMPAIGN_TYPES = [
        "email_sequence", "sales_funnel", "launch_campaign",
        "promotion", "newsletter", "retargeting",
    ]

    GOALS = ["sales", "leads", "awareness", "retention"]

    def __init__(self, llm_service=None):
        super().__init__(AgentConfig(
            name="MarketingAgent",
            agent_type="marketing",
            description="Création de campagnes marketing, funnels de vente et copywriting",
            priority=3, max_retries=3, timeout=300,
            auto_improve=True, reflection_enabled=True, collaboration_enabled=True
        ))
        self._llm_service = llm_service

    async def _setup(self):
        logger.info("📣 MarketingAgent configuré")

    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        campaign_type = task_input.get("campaign_type", "email_sequence")
        return [
            {"step": "define_campaign", "description": f"Définir la campagne ({campaign_type})", "estimated_time": 10},
            {"step": "generate_copy", "description": "Générer le copywriting principal", "estimated_time": 40},
            {"step": "build_funnel", "description": "Construire le funnel de conversion", "estimated_time": 25},
            {"step": "generate_email_sequence", "description": "Générer la séquence d'emails", "estimated_time": 45},
            {"step": "validate_campaign", "description": "Valider la cohérence de la campagne", "estimated_time": 15},
        ]

    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        start_time = time.time()
        try:
            brief = self._define_campaign(task_input)
            copy = await self._generate_copy(brief)
            funnel = self._build_funnel(brief, copy)
            emails = await self._generate_email_sequence(brief, copy)
            validation = self._validate_campaign(copy, funnel, emails)

            result_data = {
                "brief": brief,
                "copy": copy,
                "funnel": funnel,
                "email_sequence": emails,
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
            logger.error(f"❌ [MarketingAgent] {e}")
            return AgentResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )

    def _define_campaign(self, task_input: Dict) -> Dict:
        ctype = task_input.get("campaign_type", "email_sequence").lower().strip()
        if ctype not in self.CAMPAIGN_TYPES:
            ctype = "email_sequence"
        goal = task_input.get("goal", "sales").lower().strip()
        if goal not in self.GOALS:
            goal = "sales"
        return {
            "campaign_type": ctype,
            "goal": goal,
            "product_name": task_input.get("product_name", ""),
            "offer": task_input.get("offer", ""),
            "target_audience": task_input.get("target_audience", ""),
            "tone": task_input.get("tone", "persuasif et professionnel"),
            "language": task_input.get("language", "fr"),
        }

    async def _generate_copy(self, brief: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"""Crée un copywriting marketing pour: {brief['product_name'] or 'un produit digital'}
Offre: {brief['offer'] or 'à définir'}
Objectif: {brief['goal']}, Audience: {brief['target_audience'] or 'grand public'}, Ton: {brief['tone']}
Retourne un JSON avec: headline, subheadline, body, cta, urgency_elements[]"""
                resp = await self._llm_service.generate(
                    prompt=prompt,
                    system="Tu es un copywriter expert en marketing direct. Réponds uniquement en JSON structuré.",
                    temperature=0.8,
                    max_tokens=1500
                )
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM copy fallback: {e}")
        return self._fallback_copy(brief)

    def _fallback_copy(self, brief: Dict) -> Dict:
        product = brief["product_name"] or "notre offre"
        return {
            "headline": f"Découvrez {product} et transformez vos résultats dès aujourd'hui",
            "subheadline": f"La solution simple et efficace pour {brief['target_audience'] or 'vous'}",
            "body": (
                f"{product} a été conçu pour répondre précisément à vos besoins. "
                f"Rejoignez des centaines de clients satisfaits et passez à l'action maintenant."
            ),
            "cta": "Je commence maintenant",
            "urgency_elements": ["Offre limitée dans le temps", "Places limitées", "Bonus exclusif ce mois-ci"],
            "_fallback": True
        }

    def _build_funnel(self, brief: Dict, copy: Dict) -> Dict:
        stages = [
            {"stage": "awareness", "description": "Attirer l'attention du prospect", "content": copy.get("headline", "")},
            {"stage": "interest", "description": "Susciter l'intérêt", "content": copy.get("subheadline", "")},
            {"stage": "decision", "description": "Convaincre avec des preuves et bénéfices", "content": copy.get("body", "")},
            {"stage": "action", "description": "Inciter à l'achat/l'inscription", "content": copy.get("cta", "")},
        ]
        return {
            "campaign_type": brief["campaign_type"],
            "goal": brief["goal"],
            "stages": stages,
            "estimated_conversion_touchpoints": len(stages),
        }

    async def _generate_email_sequence(self, brief: Dict, copy: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"""Crée une séquence de 4 emails marketing pour: {brief['product_name'] or 'un produit digital'}
Objectif: {brief['goal']}, Ton: {brief['tone']}
Retourne un JSON avec: emails[{{day, subject, preview_text, body, cta}}]"""
                resp = await self._llm_service.generate(prompt=prompt, temperature=0.75, max_tokens=2000)
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM email sequence fallback: {e}")
        return self._fallback_email_sequence(brief, copy)

    def _fallback_email_sequence(self, brief: Dict, copy: Dict) -> Dict:
        product = brief["product_name"] or "notre offre"
        return {
            "emails": [
                {"day": 0, "subject": f"Bienvenue ! Découvrez {product}",
                 "preview_text": "Voici comment bien démarrer", "body": copy.get("headline", ""), "cta": "Découvrir"},
                {"day": 2, "subject": f"3 raisons de choisir {product}",
                 "preview_text": "Les bénéfices clés en un coup d'œil", "body": copy.get("body", ""), "cta": "En savoir plus"},
                {"day": 4, "subject": "Ce que nos clients en disent",
                 "preview_text": "Témoignages et résultats concrets", "body": "Des clients satisfaits partagent leur expérience.",
                 "cta": "Voir les témoignages"},
                {"day": 6, "subject": f"Dernière chance pour {product}",
                 "preview_text": "L'offre se termine bientôt", "body": copy.get("cta", ""), "cta": copy.get("cta", "J'en profite")},
            ],
            "_fallback": True
        }

    def _validate_campaign(self, copy: Dict, funnel: Dict, emails: Dict) -> Dict:
        score = 0.0
        errors = []

        if not copy.get("headline"):
            errors.append("headline manquant")
        if not copy.get("cta"):
            errors.append("cta manquant")

        email_count = len(emails.get("emails", []))
        checks = [
            (bool(copy.get("headline")), 0.2),
            (bool(copy.get("cta")), 0.15),
            (len(copy.get("urgency_elements", [])) >= 1, 0.1),
            (len(funnel.get("stages", [])) >= 3, 0.2),
            (email_count >= 3, 0.25),
            (all(e.get("subject") for e in emails.get("emails", [])), 0.1),
        ]
        for passed, points in checks:
            if passed:
                score += points
        score = min(score, 1.0)

        return {"valid": len(errors) == 0 or score >= 0.5, "score": round(score, 2), "errors": errors}

    async def create_campaign(self, product_name: str, campaign_type: str = "email_sequence", **kwargs) -> AgentResult:
        return await self.execute({"product_name": product_name, "campaign_type": campaign_type, **kwargs})
