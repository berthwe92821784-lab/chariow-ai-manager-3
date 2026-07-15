"""
DesignAgent - Agent spécialisé dans la génération de prompts d'images et assets de marque.
"""
import json
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.config import settings
from ..core.exceptions import AgentException
from ..core.logging import logger
from .base_agent import BaseAgent, AgentConfig, AgentResult, AgentState


class DesignAgent(BaseAgent):
    """Agent de design pour créer des prompts d'images, assets de marque et visuels."""

    DESIGN_TYPES = [
        "cover", "mockup", "banner", "thumbnail", "social_post",
        "carousel", "logo_concept", "brand_kit", "infographic",
        "presentation", "flyer", "story_template"
    ]

    PLATFORMS = [
        "instagram", "facebook", "tiktok", "youtube", "pinterest",
        "linkedin", "twitter", "generic"
    ]

    IMAGE_STYLES = [
        "minimalist", "modern", "vintage", "corporate", "playful",
        "luxury", "tech", "organic", "bold", "elegant"
    ]

    def __init__(self, llm_service=None):
        super().__init__(AgentConfig(
            name="DesignAgent",
            agent_type="design",
            description="Génération de prompts d'images et assets visuels de marque",
            priority=3, max_retries=3, timeout=300,
            auto_improve=True, reflection_enabled=True, collaboration_enabled=True
        ))
        self._llm_service = llm_service

    async def _setup(self):
        logger.info("🎨 DesignAgent configuré")

    def _generate_steps(self, task_input: Dict) -> List[Dict]:
        design_type = task_input.get("design_type", "cover")
        steps = [
            {"step": "analyze_brief", "description": "Analyser le brief design", "estimated_time": 10},
            {"step": "generate_prompts", "description": f"Générer prompts ({design_type})", "estimated_time": 45},
            {"step": "create_variations", "description": "Créer variations et alternatives", "estimated_time": 30},
            {"step": "build_brand_assets", "description": "Construire assets de marque", "estimated_time": 25},
            {"step": "validate_design", "description": "Valider cohérence visuelle", "estimated_time": 15},
        ]
        return steps

    async def _run(self, plan: Dict, task_input: Dict) -> AgentResult:
        start_time = time.time()
        try:
            brief = self._analyze_brief(task_input)
            prompts = await self._generate_prompts(brief)
            variations = self._create_variations(prompts, brief)
            brand_assets = await self._build_brand_assets(brief, prompts)
            validation = self._validate_design(prompts, brand_assets, brief)

            result_data = {
                "brief": brief,
                "primary_prompts": prompts,
                "variations": variations,
                "brand_assets": brand_assets,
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
            logger.error(f"❌ [DesignAgent] {e}")
            return AgentResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )

    def _analyze_brief(self, task_input: Dict) -> Dict:
        dtype = task_input.get("design_type", "cover").lower().strip()
        if dtype not in self.DESIGN_TYPES:
            dtype = "cover"
        platform = task_input.get("platform", "generic").lower()
        if platform not in self.PLATFORMS:
            platform = "generic"
        style = task_input.get("style", "modern").lower()
        if style not in self.IMAGE_STYLES:
            style = "modern"

        return {
            "design_type": dtype,
            "platform": platform,
            "style": style,
            "subject": task_input.get("subject", ""),
            "product_name": task_input.get("product_name", ""),
            "brand_colors": task_input.get("brand_colors", ["#1a1a2e", "#16213e", "#0f3460", "#e94560"]),
            "brand_tone": task_input.get("brand_tone", "professionnel mais accessible"),
            "target_audience": task_input.get("target_audience", "professionnels 25-45 ans"),
            "dimensions": task_input.get("dimensions", self._default_dimensions(dtype, platform)),
            "must_include": task_input.get("must_include", []),
            "avoid": task_input.get("avoid", []),
            "language": task_input.get("language", "fr"),
        }

    def _default_dimensions(self, design_type: str, platform: str) -> Dict:
        dims = {
            "instagram": {"post": (1080, 1080), "story": (1080, 1920), "reel": (1080, 1920)},
            "facebook": {"post": (1200, 630), "cover": (820, 312), "story": (1080, 1920)},
            "tiktok": {"video": (1080, 1920)},
            "youtube": {"thumbnail": (1280, 720), "banner": (2560, 1440)},
            "pinterest": {"pin": (1000, 1500)},
            "linkedin": {"post": (1200, 627), "banner": (1584, 396)},
            "twitter": {"post": (1200, 675), "header": (1500, 500)},
            "generic": {"cover": (1600, 2400), "banner": (1920, 1080), "thumbnail": (1280, 720)}
        }
        platform_dims = dims.get(platform, dims["generic"])
        return platform_dims.get(design_type, (1080, 1080))

    async def _generate_prompts(self, brief: Dict) -> Dict:
        if self._llm_service:
            try:
                prompt = self._build_design_prompt(brief)
                resp = await self._llm_service.generate(
                    prompt=prompt,
                    system="Tu es un expert en prompt engineering pour la génération d'images IA (Midjourney, DALL-E, Stable Diffusion). Crée des prompts détaillés, structurés et optimisés.",
                    temperature=0.8,
                    max_tokens=2000
                )
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM design fallback: {e}")
        return self._fallback_prompts(brief)

    def _build_design_prompt(self, brief: Dict) -> str:
        dtype = brief["design_type"]
        subject = brief["subject"] or brief["product_name"] or "Produit digital"
        style = brief["style"]
        colors = ", ".join(brief["brand_colors"][:4])
        tone = brief["brand_tone"]
        audience = brief["target_audience"]

        templates = {
            "cover": f"""Crée 3 prompts pour une couverture de produit digital: '{subject}'
Style: {style}, Couleurs: {colors}, Ton: {tone}, Audience: {audience}
Format JSON: {{"prompts":[{{"engine":"midjourney","prompt":"...","negative_prompt":"...","aspect_ratio":"2:3","parameters":"--v 6 --stylize 250"}}]}}""",
            "mockup": f"""Crée 3 prompts pour un mockup professionnel: '{subject}'
Style: {style}, Couleurs: {colors}, Ton: {tone}
Format JSON avec prompts pour device mockup, scene mockup, lifestyle mockup""",
            "banner": f"""Crée 3 prompts pour une bannière: '{subject}'
Plateforme: {brief['platform']}, Style: {style}, Couleurs: {colors}
Format JSON avec dimensions et prompts optimisés""",
            "thumbnail": f"""Crée 3 prompts pour une miniature YouTube accrocheuse: '{subject}'
Style: {style}, Couleurs: {colors}, Ton: {tone}
Format JSON avec hooks visuels suggérés""",
            "social_post": f"""Crée 3 prompts pour un post social media: '{subject}'
Plateforme: {brief['platform']}, Style: {style}, Couleurs: {colors}
Format JSON avec format carré/portrait et texte suggéré""",
            "carousel": f"""Crée 3 prompts pour un carrousel éducatif: '{subject}'
Style: {style}, Couleurs: {colors}, Ton: {tone}
Format JSON avec structure des slides suggérée""",
            "logo_concept": f"""Crée 3 prompts pour un concept de logo: '{subject}'
Style: {style}, Couleurs: {colors}, Ton: {tone}
Format JSON avec variations (icon, wordmark, combination)""",
            "brand_kit": f"""Crée un brand kit visuel complet pour: '{subject}'
Style: {style}, Couleurs: {colors}, Ton: {tone}
Format JSON avec palette, typographie suggérée, motifs, usage guidelines""",
        }
        return templates.get(dtype, templates["cover"])

    def _fallback_prompts(self, brief: Dict) -> Dict:
        dtype = brief["design_type"]
        subject = brief["subject"] or brief["product_name"] or "Produit"
        style = brief["style"]
        colors = brief["brand_colors"]

        base_prompt = f"{style} design for {subject}, professional, clean composition"

        prompts = {
            "prompts": [
                {
                    "engine": "midjourney",
                    "prompt": f"{base_prompt}, {colors[0]} and {colors[1]} color scheme, high quality, detailed --ar 2:3 --v 6",
                    "negative_prompt": "blurry, low quality, text, watermark, ugly, deformed",
                    "aspect_ratio": "2:3",
                    "parameters": "--v 6 --stylize 250"
                },
                {
                    "engine": "dalle",
                    "prompt": f"Professional {style} {dtype} design featuring {subject}, using colors {colors[0]} and {colors[1]}, clean modern aesthetic, high resolution",
                    "negative_prompt": "",
                    "size": "1024x1024"
                },
                {
                    "engine": "stable_diffusion",
                    "prompt": f"{style}, {subject}, {colors[0]} background, professional lighting, 8k, highly detailed, best quality",
                    "negative_prompt": "lowres, bad anatomy, bad hands, text, error, missing fingers",
                    "steps": 30,
                    "cfg_scale": 7.5
                }
            ],
            "style_guide": {
                "primary_color": colors[0],
                "secondary_color": colors[1],
                "accent_color": colors[2] if len(colors) > 2 else colors[1],
                "mood": style,
                "composition": "centered subject with breathing space"
            },
            "_fallback": True
        }
        return prompts

    def _create_variations(self, prompts: Dict, brief: Dict) -> List[Dict]:
        variations = []
        base_prompts = prompts.get("prompts", [])
        moods = ["energetic", "calm", "luxurious", "playful", "professional"]
        for i, base in enumerate(base_prompts[:2]):
            for mood in moods[:3]:
                variations.append({
                    "base_engine": base.get("engine", "midjourney"),
                    "variation_type": f"mood_{mood}",
                    "modified_prompt": f"{base.get('prompt', '')}, {mood} atmosphere",
                    "use_case": f"Variante {mood} pour A/B testing"
                })
        return variations

    async def _build_brand_assets(self, brief: Dict, prompts: Dict) -> Dict:
        colors = brief["brand_colors"]
        if self._llm_service:
            try:
                prompt = f"""Crée un mini brand kit JSON pour: {brief['product_name'] or brief['subject']}
Style: {brief['style']}, Couleurs: {colors}
Inclure: color_palette{{primary,secondary,accent,background,text}}, typography{{headings,body}}, voice_tone{{description,do_dont[]}}, imagery_guidelines{{style,mood,subjects_to_avoid[]}}"""
                resp = await self._llm_service.generate(prompt=prompt, temperature=0.6, max_tokens=1200)
                return json.loads(resp.content)
            except Exception as e:
                logger.warning(f"LLM brand kit fallback: {e}")

        return {
            "color_palette": {
                "primary": colors[0],
                "secondary": colors[1] if len(colors) > 1 else colors[0],
                "accent": colors[2] if len(colors) > 2 else colors[0],
                "background": "#ffffff",
                "text": "#1a1a2e"
            },
            "typography": {
                "headings": "Montserrat Bold / Playfair Display",
                "body": "Inter / Open Sans",
                "accent": "Space Grotesk"
            },
            "voice_tone": {
                "description": brief["brand_tone"],
                "do": ["Être clair et direct", "Utiliser des exemples concrets", "Encourager l'action"],
                "dont": ["Être trop technique", "Utiliser le jargon excessif", "Être passif-agressif"]
            },
            "imagery_guidelines": {
                "style": brief["style"],
                "mood": "inspirant et actionnable",
                "subjects_to_avoid": ["stock photos génériques", "images trop corporate", "visuels datés"]
            },
            "_fallback": True
        }

    def _validate_design(self, prompts: Dict, brand_assets: Dict, brief: Dict) -> Dict:
        score = 0.0
        errors = []
        prompt_count = len(prompts.get("prompts", []))
        has_negative = all("negative_prompt" in p for p in prompts.get("prompts", []))
        has_brand_colors = all(c in str(prompts) for c in brief["brand_colors"][:2])

        checks = [
            (prompt_count >= 2, 0.2),
            (has_negative, 0.15),
            ("style_guide" in prompts, 0.15),
            (len(brand_assets.get("color_palette", {})) >= 3, 0.15),
            ("typography" in brand_assets, 0.15),
            ("voice_tone" in brand_assets, 0.15),
            (has_brand_colors, 0.05),
        ]
        for passed, points in checks:
            if passed:
                score += points

        score = min(score, 1.0)
        return {"valid": score >= 0.5, "score": round(score, 2), "errors": errors}

    async def create_design(self, subject: str, design_type: str = "cover", **kwargs) -> AgentResult:
        return await self.execute({
            "subject": subject,
            "design_type": design_type,
            **kwargs
        })
