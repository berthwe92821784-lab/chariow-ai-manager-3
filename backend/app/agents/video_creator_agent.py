"""
VideoCreatorAgent - Agent spécialisé dans la création de scripts vidéo (hooks, storytelling, sous-titres).
"""
import json
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.config import settings
from ..core.exceptions import AgentException
from ..core.logging import logger
from .base_agent import BaseAgent, AgentConfig, AgentResult, AgentState


class VideoCreatorAgent(BaseAgent):
    """Agent de création de scripts vidéo: hooks, storytelling, découpage scène par scène, sous-titres."""

    VIDEO_TYPES = [
        "youtube_long", "youtube_short", "tiktok", "reel",
        "ad", "tutorial", "testimonial_style",
    ]

    DEFAULT_DURATIONS = {
        "youtube_long": 600, "youtube_short": 45, "tiktok": 30,
        "reel": 30, "ad": 20, "tutorial": 300, "testimonial_style": 60,
    }

    def __init__(self, llm_service=None):
        super().__init__(AgentConfig(
            name="VideoCreatorAgent",
            agent_type="video_creator",
            description="Création de scripts vidéo: hooks, storytelling, découpage scènes, sous-titres",
            priority=3, max_retries=3, timeout=300,
            auto_improve=True, reflection_enabled=True, collaboration_enabled=True
        ))
        self._llm_service = llm_service

    async def _setup(self):
        logger.info("🎬 VideoCreatorAgent configuré")

    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        video_type = task_input.get("video_type", "youtube_short")
        return [
            {"step": "analyze_brief", "description": f"Analyser le brief vidéo ({video_type})", "estimated_time": 10},
            {"step": "generate_hook", "description": "Générer les accroches (3 premières secondes)", "estimated_time": 25},
            {"step": "generate_script", "description": "Générer le script scène par scène", "estimated_time": 50},
            {"step": "generate_captions", "description": "Générer les sous-titres", "estimated_time": 20},
            {"step": "validate_script", "description": "Valider la qualité du script", "estimated_time": 15},
        ]

    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        start_time = time.time()
        try:
            brief = self._analyze_brief(task_input)
            hooks = await self._generate_hook(brief)
            script = await self._generate_script(brief, hooks)
            captions = self._generate_captions(script)
            validation = self._validate_script(hooks, script, captions)

            result_data = {
                "brief": brief,
                "hooks": hooks,
                "script": script,
                "captions": captions,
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
            logger.error(f"❌ [VideoCreator] {e}")
            return AgentResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )

    def _analyze_brief(self, task_input: Dict) -> Dict:
        video_type = task_input.get("video_type", "youtube_short").lower().strip()
        if video_type not in self.VIDEO_TYPES:
            video_type = "youtube_short"
        duration = task_input.get("duration_seconds") or self.DEFAULT_DURATIONS.get(video_type, 60)

        return {
            "video_type": video_type,
            "topic": task_input.get("topic", ""),
            "product_name": task_input.get("product_name", ""),
            "duration_seconds": duration,
            "tone": task_input.get("tone", "dynamique et engageant"),
            "target_audience": task_input.get("target_audience", ""),
            "cta": task_input.get("cta", "Abonnez-vous pour plus de contenu"),
            "language": task_input.get("language", "fr"),
        }

    async def _generate_hook(self, brief: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = f"""Crée 3 accroches (hooks) pour les 3 premières secondes d'une vidéo {brief['video_type']} sur: {brief['topic'] or brief['product_name']}
Ton: {brief['tone']}
Retourne un JSON avec: hooks[{{text, style}}]"""
                resp = await self._llm_service.generate(
                    prompt=prompt,
                    system="Tu es un expert en storytelling vidéo et scriptwriting viral. Réponds uniquement en JSON structuré.",
                    temperature=0.85,
                    max_tokens=800
                )
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM hook fallback: {e}")
        return self._fallback_hooks(brief)

    def _fallback_hooks(self, brief: Dict) -> Dict:
        topic = brief["topic"] or brief["product_name"] or "ce sujet"
        return {
            "hooks": [
                {"text": f"Arrêtez tout ce que vous faites, ceci va changer votre façon de voir {topic}.", "style": "curiosity"},
                {"text": f"3 erreurs que 90% des gens font avec {topic} (la #2 va vous surprendre).", "style": "listicle"},
                {"text": f"Voici comment j'ai résolu {topic} en moins de 5 minutes.", "style": "personal_story"},
            ],
            "_fallback": True
        }

    async def _generate_script(self, brief: Dict, hooks: Dict) -> Dict:
        if self._llm_service:
            try:
                best_hook = hooks.get("hooks", [{}])[0].get("text", "")
                prompt = f"""Crée un script vidéo scène par scène pour une vidéo {brief['video_type']} ({brief['duration_seconds']}s) sur: {brief['topic'] or brief['product_name']}
Hook d'ouverture: {best_hook}
CTA final: {brief['cta']}
Retourne un JSON avec: scenes[{{timestamp, visual, voiceover, on_screen_text}}], total_duration, cta"""
                resp = await self._llm_service.generate(prompt=prompt, temperature=0.75, max_tokens=2000)
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM script fallback: {e}")
        return self._fallback_script(brief, hooks)

    def _fallback_script(self, brief: Dict, hooks: Dict) -> Dict:
        topic = brief["topic"] or brief["product_name"] or "ce sujet"
        best_hook = hooks.get("hooks", [{}])[0].get("text", f"Découvrez {topic} !")
        duration = brief["duration_seconds"]

        return {
            "scenes": [
                {"timestamp": "0:00-0:03", "visual": "Plan rapproché, expression captivante", "voiceover": best_hook, "on_screen_text": "👀 ATTENDS"},
                {"timestamp": "0:03-0:10", "visual": "Transition dynamique vers le sujet", "voiceover": f"Aujourd'hui je vous parle de {topic}.", "on_screen_text": topic.upper()},
                {"timestamp": f"0:10-{max(duration - 10, 15)}s", "visual": "Démonstration / explication B-roll", "voiceover": f"Voici l'essentiel à savoir sur {topic}, étape par étape.", "on_screen_text": "💡 ASTUCE"},
                {"timestamp": f"{max(duration - 10, 15)}s-{duration}s", "visual": "Plan final, appel à l'action visible à l'écran", "voiceover": brief["cta"], "on_screen_text": "👉 " + brief["cta"]},
            ],
            "total_duration": f"{duration}s",
            "cta": brief["cta"],
            "_fallback": True
        }

    def _generate_captions(self, script: Dict) -> List[Dict]:
        """Génère des sous-titres approximatifs (format SRT simplifié) à partir des voiceovers du script."""
        captions = []
        cursor = 0.0
        for i, scene in enumerate(script.get("scenes", []), start=1):
            text = scene.get("voiceover", "").strip()
            if not text:
                continue
            # Estimation grossière: ~2.5 mots/seconde de lecture à voix haute
            word_count = max(len(text.split()), 1)
            duration = max(word_count / 2.5, 1.5)
            start = cursor
            end = cursor + duration
            captions.append({
                "index": i,
                "start": round(start, 1),
                "end": round(end, 1),
                "text": text,
            })
            cursor = end
        return captions

    def _validate_script(self, hooks: Dict, script: Dict, captions: List[Dict]) -> Dict:
        score = 0.0
        errors = []

        hook_list = hooks.get("hooks", [])
        scenes = script.get("scenes", [])
        if not hook_list:
            errors.append("aucun hook généré")
        if not scenes:
            errors.append("aucune scène générée")

        checks = [
            (len(hook_list) >= 2, 0.2),
            (len(scenes) >= 3, 0.25),
            (all(s.get("voiceover") for s in scenes), 0.2),
            (bool(script.get("cta")), 0.15),
            (len(captions) >= 2, 0.2),
        ]
        for passed, points in checks:
            if passed:
                score += points
        score = min(score, 1.0)

        return {"valid": len(errors) == 0 or score >= 0.5, "score": round(score, 2), "errors": errors}

    async def create_video_script(self, topic: str, video_type: str = "youtube_short", **kwargs) -> AgentResult:
        return await self.execute({"topic": topic, "video_type": video_type, **kwargs})
