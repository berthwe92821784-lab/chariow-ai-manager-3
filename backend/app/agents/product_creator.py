"""
ProductCreatorAgent - Agent spécialisé dans la création de produits digitaux.
"""
import json
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.config import settings
from ..core.exceptions import AgentException
from ..core.logging import logger
from ..services.chariow_api import ChariowAPIException
from .base_agent import BaseAgent, AgentConfig, AgentResult, AgentState


class ProductCreatorAgent(BaseAgent):
    """Agent créateur de produits digitaux pour la boutique Chariow."""

    SUPPORTED_TYPES = [
        "ebook", "guide", "checklist", "planner", "agenda",
        "journal", "workbook", "template", "pack", "formation",
        "quiz", "exercice", "fiche", "document", "autre"
    ]

    DEFAULT_CATEGORIES = [
        "business", "marketing", "productivite", "developpement-personnel",
        "finance", "sante", "relation", "technologie", "creativite", "autre"
    ]

    def __init__(self, llm_service=None, chariow_service=None):
        super().__init__(AgentConfig(
            name="ProductCreatorAgent",
            agent_type="product_creator",
            description="Créateur de produits digitaux (ebooks, guides, templates, formations)",
            priority=2, max_retries=3, timeout=300,
            auto_improve=True, reflection_enabled=True, collaboration_enabled=True
        ))
        self._llm_service = llm_service
        self._chariow_service = chariow_service

    async def _setup(self):
        logger.info("📦 ProductCreatorAgent configuré")

    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        product_type = task_input.get("product_type", "ebook")
        steps = [
            {"step": "analyze_requirements", "description": "Analyser les besoins", "estimated_time": 10},
            {"step": "generate_product_sheet", "description": f"Générer fiche produit ({product_type})", "estimated_time": 60},
            {"step": "generate_marketing_content", "description": "Générer contenu marketing", "estimated_time": 40},
            {"step": "validate_product", "description": "Valider qualité", "estimated_time": 15},
            {"step": "prepare_chariow_publish", "description": "Préparer publication Chariow", "estimated_time": 10},
        ]
        if task_input.get("publish", False):
            steps.append({"step": "publish_to_chariow", "description": "Publier sur Chariow", "estimated_time": 20})
        return steps

    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        start_time = time.time()
        try:
            requirements = self._analyze_requirements(task_input)
            product_sheet = await self._generate_product_sheet(requirements)
            marketing_content = await self._generate_marketing_content(product_sheet, requirements)
            validation = self._validate_product(product_sheet, marketing_content)

            if not validation["valid"]:
                return AgentResult(success=False, error_message=f"Validation: {validation['errors']}",
                    execution_time=time.time()-start_time, metadata={"errors": validation["errors"]})

            chariow_payload = self._prepare_chariow_payload(product_sheet, marketing_content)
            publish_result = None
            if task_input.get("publish", False) and self._chariow_service:
                publish_result = await self._publish_to_chariow(chariow_payload)

            result_data = {
                "product_sheet": product_sheet,
                "marketing_content": marketing_content,
                "chariow_payload": chariow_payload,
                "published": publish_result is not None,
                "publish_result": publish_result,
                "validation": validation,
                "generated_at": datetime.utcnow().isoformat()
            }
            return AgentResult(success=True, data=result_data, quality_score=validation["score"],
                execution_time=time.time()-start_time)
        except Exception as e:
            logger.error(f"❌ [ProductCreator] {e}")
            return AgentResult(success=False, error_message=str(e), execution_time=time.time()-start_time)

    def _analyze_requirements(self, task_input: Dict) -> Dict:
        ptype = task_input.get("product_type", "ebook").lower().strip()
        if ptype not in self.SUPPORTED_TYPES:
            ptype = "autre"
        return {
            "product_type": ptype, "topic": task_input.get("topic", ""),
            "target_audience": task_input.get("target_audience", ""),
            "language": task_input.get("language", "fr"),
            "tone": task_input.get("tone", "professionnel"),
            "publish": task_input.get("publish", False),
        }

    async def _generate_product_sheet(self, requirements: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"Crée une fiche produit JSON pour un {requirements['product_type']} sur {requirements['topic']}."
                resp = await self._llm_service.generate(prompt=prompt, temperature=0.7, max_tokens=2000)
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM fallback: {e}")
        return self._fallback_product_sheet(requirements)

    def _fallback_product_sheet(self, requirements: Dict) -> Dict:
        topic = requirements["topic"] or "Guide Essentiel"
        ptype = requirements["product_type"]
        return {
            "name": f"{topic} - {ptype.title()} Professionnel",
            "slug": f"{topic.lower().replace(' ', '-').replace(chr(39), '')}-{ptype}",
            "product_type": ptype,
            "short_description": f"Un {ptype} complet pour maîtriser {topic}.",
            "description": f"<h2>Transformez votre approche de {topic}</h2><p>Ce {ptype} professionnel vous guide pas à pas.</p>",
            "category": "business", "tags": [topic.lower(), ptype, "digital"],
            "base_price": 19.99, "currency": "EUR",
            "pages_or_length": "40+ pages", "content_outline": ["Introduction", "Stratégies", "Pratique", "Conclusion"],
            "key_benefits": ["Maîtrisez rapidement", "Méthodes éprouvées", "Applicable immédiatement"],
            "target_audience_detail": requirements["target_audience"] or "Professionnels",
            "difficulty_level": "intermediaire", "language": requirements["language"],
            "_fallback": True
        }

    async def _generate_marketing_content(self, product_sheet: Dict, requirements: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"Génère du marketing JSON pour: {product_sheet['name']}"
                resp = await self._llm_service.generate(prompt=prompt, temperature=0.8, max_tokens=1500)
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM marketing fallback: {e}")
        return {
            "meta_title": f"{product_sheet['name']} | Achetez Maintenant",
            "meta_description": product_sheet['short_description'][:160],
            "sales_hook": f"Découvrez comment {product_sheet['name']} peut transformer votre business.",
            "key_arguments": ["Contenu actionnable", "Méthodes testées", "Accès immédiat", "Mises à jour gratuites", "Garantie 30 jours"],
            "keywords": product_sheet.get("tags", [])[:5],
            "hashtags": ["#ProduitDigital", "#Business", "#Entrepreneuriat"],
            "_fallback": True
        }

    def _validate_product(self, product_sheet: Dict, marketing_content: Dict) -> Dict:
        errors = []
        score = 0.0
        if not product_sheet.get("name"): errors.append("nom manquant")
        if not product_sheet.get("slug"): errors.append("slug manquant")
        price = product_sheet.get("base_price", 0)
        if price <= 0 or price > 500: errors.append("prix invalide")
        checks = [
            (len(product_sheet.get("name", "")) >= 10, 0.2),
            (len(product_sheet.get("description", "")) >= 50, 0.2),
            (len(product_sheet.get("key_benefits", [])) >= 2, 0.15),
            (0 < price <= 200, 0.15),
            (len(marketing_content.get("key_arguments", [])) >= 3, 0.15),
            (len(marketing_content.get("keywords", [])) >= 2, 0.15),
        ]
        for passed, points in checks:
            if passed: score += points
        score = min(score, 1.0)
        return {"valid": len(errors) == 0 or score >= 0.5, "score": round(score, 2), "errors": errors}

    def _prepare_chariow_payload(self, product_sheet: Dict, marketing_content: Dict) -> Dict:
        return {
            "name": product_sheet["name"], "slug": product_sheet["slug"],
            "description": product_sheet["description"], "product_type": "digital",
            "status": "draft", "base_price": product_sheet["base_price"],
            "currency": product_sheet.get("currency", "EUR"), "category": product_sheet["category"],
            "tags": product_sheet.get("tags", []), "stock_quantity": -1,  # -1 = stock infini (produit digital)
            "sku": f"DIG-{product_sheet['slug'].upper()[:20]}-{datetime.utcnow().strftime('%Y%m%d')}",
            "ai_generated": True, "ai_meta_data": {"agent": "ProductCreatorAgent", "version": "3.1.0"}
        }

    async def _publish_to_chariow(self, payload: Dict) -> Dict:
        if not self._chariow_service:
            return {"simulated": True, "product_id": f"sim_{payload['slug']}", "status": "draft"}
        try:
            response = await self._chariow_service.create_product(payload)
            logger.info(f"🚀 [ProductCreator] Produit publié sur Chariow: {payload['slug']}")
            return {
                "simulated": False,
                "product_id": str(response.get("id", "")),
                "status": response.get("status", "draft"),
                "response": response,
            }
        except ChariowAPIException as e:
            logger.error(f"❌ [ProductCreator] Échec publication Chariow ({payload['slug']}): {e}")
            return {"simulated": False, "success": False, "error": str(e)}

    async def create_product(self, topic: str, product_type: str = "ebook", publish: bool = False, **kwargs) -> AgentResult:
        return await self.execute({"topic": topic, "product_type": product_type, "publish": publish, **kwargs})
