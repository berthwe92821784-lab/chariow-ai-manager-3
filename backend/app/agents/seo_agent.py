"""
SEOAgent - Agent spécialisé dans l'optimisation du référencement naturel (SEO).
"""
import json
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.config import settings
from ..core.exceptions import AgentException
from ..core.logging import logger
from .base_agent import BaseAgent, AgentConfig, AgentResult, AgentState


class SEOAgent(BaseAgent):
    """Agent SEO pour l'optimisation des mots-clés, meta tags et structure de contenu."""

    TASK_TYPES = [
        "keyword_optimization", "meta_tags", "content_structure",
        "technical_audit", "competitor_seo", "internal_linking",
    ]

    def __init__(self, llm_service=None):
        super().__init__(AgentConfig(
            name="SEOAgent",
            agent_type="seo",
            description="Optimisation du référencement naturel: mots-clés, meta tags, structure",
            priority=3, max_retries=3, timeout=300,
            auto_improve=True, reflection_enabled=True, collaboration_enabled=True
        ))
        self._llm_service = llm_service

    async def _setup(self):
        logger.info("🔎 SEOAgent configuré")

    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        task_type = task_input.get("task_type", "keyword_optimization")
        return [
            {"step": "analyze_brief", "description": f"Analyser le brief SEO ({task_type})", "estimated_time": 10},
            {"step": "research_keywords", "description": "Rechercher les mots-clés cibles", "estimated_time": 40},
            {"step": "generate_meta_tags", "description": "Générer les meta tags", "estimated_time": 25},
            {"step": "recommend_structure", "description": "Recommander la structure de contenu", "estimated_time": 20},
            {"step": "validate_seo", "description": "Valider la qualité SEO", "estimated_time": 15},
        ]

    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        start_time = time.time()
        try:
            brief = self._analyze_brief(task_input)
            keywords = await self._research_keywords(brief)
            meta_tags = await self._generate_meta_tags(brief, keywords)
            structure = self._recommend_structure(brief, keywords)
            validation = self._validate_seo(keywords, meta_tags, structure)

            result_data = {
                "brief": brief,
                "keywords": keywords,
                "meta_tags": meta_tags,
                "content_structure": structure,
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
            logger.error(f"❌ [SEOAgent] {e}")
            return AgentResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )

    def _analyze_brief(self, task_input: Dict) -> Dict:
        task_type = task_input.get("task_type", "keyword_optimization").lower().strip()
        if task_type not in self.TASK_TYPES:
            task_type = "keyword_optimization"
        return {
            "task_type": task_type,
            "topic": task_input.get("topic", ""),
            "title": task_input.get("title", ""),
            "content": task_input.get("content", ""),
            "url": task_input.get("url", ""),
            "target_audience": task_input.get("target_audience", ""),
            "competitors": task_input.get("competitors", []),
            "language": task_input.get("language", "fr"),
        }

    async def _research_keywords(self, brief: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"""Recherche de mots-clés SEO pour: {brief['topic'] or brief['title']}
Audience cible: {brief['target_audience'] or 'grand public'}
Retourne un JSON avec: primary_keywords[] (3-5), secondary_keywords[] (5-8), long_tail_keywords[] (3-5), search_intent, keyword_difficulty(faible|moyenne|élevée)"""
                resp = await self._llm_service.generate(
                    prompt=prompt,
                    system="Tu es un expert SEO. Réponds uniquement en JSON structuré.",
                    temperature=0.5,
                    max_tokens=1200
                )
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM keyword research fallback: {e}")
        return self._fallback_keywords(brief)

    def _fallback_keywords(self, brief: Dict) -> Dict:
        topic = (brief["topic"] or brief["title"] or "sujet").lower()
        return {
            "primary_keywords": [topic, f"{topic} guide", f"meilleur {topic}"],
            "secondary_keywords": [f"{topic} astuces", f"{topic} conseils", f"comment {topic}", f"{topic} 2026"],
            "long_tail_keywords": [f"comment bien débuter avec {topic}", f"{topic} pour débutants"],
            "search_intent": "informationnel",
            "keyword_difficulty": "moyenne",
            "_fallback": True
        }

    async def _generate_meta_tags(self, brief: Dict, keywords: Dict) -> Dict:
        if self._llm_service:
            try:
                primary = ", ".join(keywords.get("primary_keywords", [])[:3])
                prompt = f"""Génère des meta tags SEO pour: {brief['title'] or brief['topic']}
Mots-clés principaux: {primary}
Retourne un JSON avec: meta_title (max 60 car.), meta_description (max 160 car.), og_title, og_description, url_slug"""
                resp = await self._llm_service.generate(prompt=prompt, temperature=0.6, max_tokens=600)
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM meta tags fallback: {e}")
        return self._fallback_meta_tags(brief, keywords)

    def _fallback_meta_tags(self, brief: Dict, keywords: Dict) -> Dict:
        topic = brief["title"] or brief["topic"] or "Guide"
        primary = keywords.get("primary_keywords", [topic])[0]
        title = f"{topic} | Guide Complet {datetime.utcnow().year}"[:60]
        description = f"Découvrez notre guide complet sur {primary}. Conseils pratiques et méthodes éprouvées."[:160]
        return {
            "meta_title": title,
            "meta_description": description,
            "og_title": title,
            "og_description": description,
            "url_slug": "".join(c.lower() if c.isalnum() else "-" for c in topic).strip("-"),
            "_fallback": True
        }

    def _recommend_structure(self, brief: Dict, keywords: Dict) -> Dict:
        primary = keywords.get("primary_keywords", [brief["topic"] or "Sujet"])
        h1 = primary[0].title() if primary else (brief["title"] or brief["topic"] or "Titre")
        secondary = keywords.get("secondary_keywords", [])

        headings = [{"level": "H1", "text": h1}]
        section_titles = ["Introduction", "Pourquoi c'est important", "Comment faire", "Erreurs à éviter", "Conclusion"]
        for i, section in enumerate(section_titles):
            kw = secondary[i] if i < len(secondary) else ""
            headings.append({"level": "H2", "text": f"{section}" + (f" ({kw})" if kw else "")})

        return {
            "headings": headings,
            "recommended_word_count": 1200 if brief["task_type"] == "content_structure" else 800,
            "internal_linking_suggestions": [f"Lien vers un article sur {kw}" for kw in secondary[:3]],
            "keyword_density_target": "1-2%",
        }

    def _validate_seo(self, keywords: Dict, meta_tags: Dict, structure: Dict) -> Dict:
        score = 0.0
        errors = []

        primary_count = len(keywords.get("primary_keywords", []))
        if primary_count == 0:
            errors.append("aucun mot-clé principal")

        meta_title = meta_tags.get("meta_title", "")
        meta_desc = meta_tags.get("meta_description", "")
        if len(meta_title) > 60:
            errors.append("meta_title trop long (>60 caractères)")
        if len(meta_desc) > 160:
            errors.append("meta_description trop longue (>160 caractères)")

        checks = [
            (primary_count >= 2, 0.2),
            (len(keywords.get("secondary_keywords", [])) >= 3, 0.15),
            (0 < len(meta_title) <= 60, 0.2),
            (0 < len(meta_desc) <= 160, 0.2),
            (len(structure.get("headings", [])) >= 3, 0.15),
            (len(structure.get("internal_linking_suggestions", [])) >= 1, 0.1),
        ]
        for passed, points in checks:
            if passed:
                score += points
        score = min(score, 1.0)

        return {"valid": len(errors) == 0 or score >= 0.5, "score": round(score, 2), "errors": errors}

    async def optimize(self, topic: str, task_type: str = "keyword_optimization", **kwargs) -> AgentResult:
        return await self.execute({"topic": topic, "task_type": task_type, **kwargs})
