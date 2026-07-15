"""
SocialMediaManagerAgent - Agent spécialisé dans la gestion des réseaux sociaux.
"""
import json
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..core.config import settings
from ..core.exceptions import AgentException
from ..core.logging import logger
from .base_agent import BaseAgent, AgentConfig, AgentResult, AgentState


class SocialMediaManagerAgent(BaseAgent):
    """Agent de gestion des réseaux sociaux: planning, contenu, hashtags, engagement."""

    PLATFORMS = [
        "instagram", "facebook", "tiktok", "youtube", "pinterest",
        "linkedin", "twitter", "generic",
    ]

    CONTENT_TYPES = ["post", "carousel", "reel_script", "story", "thread", "poll"]

    POSTING_FREQUENCIES = ["daily", "3x_week", "weekly"]

    def __init__(self, llm_service=None):
        super().__init__(AgentConfig(
            name="SocialMediaManagerAgent",
            agent_type="social_media",
            description="Gestion des réseaux sociaux: planning éditorial, posts, hashtags, engagement",
            priority=3, max_retries=3, timeout=300,
            auto_improve=True, reflection_enabled=True, collaboration_enabled=True
        ))
        self._llm_service = llm_service

    async def _setup(self):
        logger.info("📱 SocialMediaManagerAgent configuré")

    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        platform = task_input.get("platform", "instagram")
        return [
            {"step": "analyze_brief", "description": f"Analyser le brief social ({platform})", "estimated_time": 10},
            {"step": "generate_content_calendar", "description": "Générer le calendrier éditorial", "estimated_time": 20},
            {"step": "generate_posts", "description": "Générer les publications", "estimated_time": 45},
            {"step": "generate_hashtags", "description": "Générer les hashtags", "estimated_time": 20},
            {"step": "validate_content", "description": "Valider la qualité du contenu", "estimated_time": 15},
        ]

    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        start_time = time.time()
        try:
            brief = self._analyze_brief(task_input)
            calendar = self._generate_content_calendar(brief)
            posts = await self._generate_posts(brief)
            hashtags = await self._generate_hashtags(brief)
            validation = self._validate_content(posts, hashtags, calendar)

            result_data = {
                "brief": brief,
                "content_calendar": calendar,
                "posts": posts,
                "hashtags": hashtags,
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
            logger.error(f"❌ [SocialMediaManager] {e}")
            return AgentResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )

    def _analyze_brief(self, task_input: Dict) -> Dict:
        platform = task_input.get("platform", "instagram").lower().strip()
        if platform not in self.PLATFORMS:
            platform = "instagram"
        content_type = task_input.get("content_type", "post").lower().strip()
        if content_type not in self.CONTENT_TYPES:
            content_type = "post"
        frequency = task_input.get("posting_frequency", "3x_week").lower().strip()
        if frequency not in self.POSTING_FREQUENCIES:
            frequency = "3x_week"

        return {
            "platform": platform,
            "content_type": content_type,
            "topic": task_input.get("topic", ""),
            "product_name": task_input.get("product_name", ""),
            "tone": task_input.get("tone", "engageant et authentique"),
            "posting_frequency": frequency,
            "language": task_input.get("language", "fr"),
        }

    def _generate_content_calendar(self, brief: Dict) -> Dict:
        frequency_map = {"daily": 7, "3x_week": 3, "weekly": 1}
        posts_per_week = frequency_map.get(brief["posting_frequency"], 3)
        themes = ["Éducatif", "Behind-the-scenes", "Témoignage client", "Promotionnel", "Engagement (question/sondage)"]

        slots = []
        today = datetime.utcnow().date()
        interval_days = max(7 // posts_per_week, 1)
        for i in range(posts_per_week):
            slots.append({
                "date": (today + timedelta(days=i * interval_days)).isoformat(),
                "theme": themes[i % len(themes)],
                "platform": brief["platform"],
            })

        return {
            "posts_per_week": posts_per_week,
            "slots": slots,
            "recommended_posting_times": self._recommended_times(brief["platform"]),
        }

    def _recommended_times(self, platform: str) -> List[str]:
        times = {
            "instagram": ["11:00", "19:00"],
            "facebook": ["13:00", "20:00"],
            "tiktok": ["18:00", "21:00"],
            "youtube": ["17:00"],
            "pinterest": ["20:00"],
            "linkedin": ["08:00", "12:00"],
            "twitter": ["09:00", "17:00"],
            "generic": ["12:00", "18:00"],
        }
        return times.get(platform, times["generic"])

    async def _generate_posts(self, brief: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"""Crée 3 publications {brief['content_type']} pour {brief['platform']} sur: {brief['topic'] or brief['product_name']}
Ton: {brief['tone']}, Langue: {brief['language']}
Retourne un JSON avec: posts[{{platform, caption, cta, format}}]"""
                resp = await self._llm_service.generate(
                    prompt=prompt,
                    system="Tu es un expert en gestion de réseaux sociaux. Réponds uniquement en JSON structuré.",
                    temperature=0.8,
                    max_tokens=1500
                )
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM posts fallback: {e}")
        return self._fallback_posts(brief)

    def _fallback_posts(self, brief: Dict) -> Dict:
        topic = brief["topic"] or brief["product_name"] or "notre sujet du jour"
        return {
            "posts": [
                {"platform": brief["platform"], "caption": f"✨ Aujourd'hui on parle de {topic} ! Swipe pour en savoir plus.",
                 "cta": "Commentez votre avis 👇", "format": brief["content_type"]},
                {"platform": brief["platform"], "caption": f"3 choses à savoir sur {topic} avant de se lancer.",
                 "cta": "Enregistrez ce post pour plus tard 📌", "format": brief["content_type"]},
                {"platform": brief["platform"], "caption": f"On a testé {topic} pour vous, voici le résultat.",
                 "cta": "Lien en bio pour en savoir plus 🔗", "format": brief["content_type"]},
            ],
            "_fallback": True
        }

    async def _generate_hashtags(self, brief: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"""Génère des hashtags pour {brief['platform']} sur le sujet: {brief['topic'] or brief['product_name']}
Retourne un JSON avec: hashtags[] (10-15), hashtag_groups{{broad[], niche[], branded[]}}"""
                resp = await self._llm_service.generate(prompt=prompt, temperature=0.6, max_tokens=800)
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM hashtags fallback: {e}")
        return self._fallback_hashtags(brief)

    def _fallback_hashtags(self, brief: Dict) -> Dict:
        topic = "".join(c for c in (brief["topic"] or brief["product_name"] or "business") if c.isalnum())
        broad = ["#business", "#entrepreneur", "#motivation", "#success"]
        niche = [f"#{topic.lower()}", f"#{topic.lower()}tips", f"#{topic.lower()}digital"]
        branded = ["#ChariowAI"]
        return {
            "hashtags": broad + niche + branded,
            "hashtag_groups": {"broad": broad, "niche": niche, "branded": branded},
            "_fallback": True
        }

    def _validate_content(self, posts: Dict, hashtags: Dict, calendar: Dict) -> Dict:
        score = 0.0
        errors = []

        post_list = posts.get("posts", [])
        if not post_list:
            errors.append("aucune publication générée")

        checks = [
            (len(post_list) >= 2, 0.25),
            (all(p.get("caption") for p in post_list), 0.2),
            (all(p.get("cta") for p in post_list), 0.15),
            (len(hashtags.get("hashtags", [])) >= 5, 0.2),
            (len(calendar.get("slots", [])) >= 1, 0.2),
        ]
        for passed, points in checks:
            if passed:
                score += points
        score = min(score, 1.0)

        return {"valid": len(errors) == 0 or score >= 0.5, "score": round(score, 2), "errors": errors}

    async def create_social_content(self, topic: str, platform: str = "instagram", **kwargs) -> AgentResult:
        return await self.execute({"topic": topic, "platform": platform, **kwargs})
