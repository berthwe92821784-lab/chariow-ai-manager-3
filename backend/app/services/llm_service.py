"""
LLM Service - Interface unifiée pour les modèles de langage (OpenAI & Anthropic).

- Sélection automatique du provider selon le modèle demandé
- Fallback automatique vers un modèle de secours en cas d'échec
- Cache des réponses (TTL configurable via settings.CACHE_TTL)
- Limitation de débit (rate limiting) par fenêtre glissante
"""
import asyncio
import hashlib
import json
import time
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from ..core.config import settings
from ..core.exceptions import ChariowException
from ..core.logging import logger


class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class LLMException(ChariowException):
    """Exception liée aux appels LLM."""
    pass


class LLMResponse(BaseModel):
    content: str
    model: str
    provider: str
    tokens_input: int = 0
    tokens_output: int = 0
    cached: bool = False
    latency_seconds: float = 0.0
    finish_reason: Optional[str] = None
    metadata: Dict = Field(default_factory=dict)


def _provider_for_model(model: str) -> LLMProvider:
    """Détermine le provider à partir du nom du modèle."""
    if model.lower().startswith("claude"):
        return LLMProvider.ANTHROPIC
    return LLMProvider.OPENAI


class _RateLimiter:
    """Limiteur de débit simple par fenêtre glissante."""

    def __init__(self, max_calls: int, period_seconds: float = 60.0):
        self.max_calls = max_calls
        self.period = period_seconds
        self._calls: List[float] = []
        self._lock = asyncio.Lock()

    async def acquire(self):
        async with self._lock:
            now = time.time()
            self._calls = [t for t in self._calls if now - t < self.period]

            if len(self._calls) >= self.max_calls:
                wait_time = self.period - (now - self._calls[0])
                if wait_time > 0:
                    logger.warning(f"⏳ Rate limit LLM atteint, attente {wait_time:.1f}s")
                    await asyncio.sleep(wait_time)
                now = time.time()
                self._calls = [t for t in self._calls if now - t < self.period]

            self._calls.append(now)


class LLMService:
    """Service unifié d'accès aux LLM (OpenAI / Anthropic) avec fallback, cache et rate limiting."""

    def __init__(
        self,
        default_model: Optional[str] = None,
        fallback_model: Optional[str] = None,
        max_calls_per_minute: int = 50,
    ):
        self.default_model = default_model or settings.DEFAULT_LLM_MODEL
        self.fallback_model = fallback_model or settings.FALLBACK_LLM_MODEL
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._rate_limiter = _RateLimiter(max_calls_per_minute)
        self._client = None  # httpx.AsyncClient, créé au premier usage
        self.stats = {
            "total_calls": 0,
            "cache_hits": 0,
            "fallback_used": 0,
            "errors": 0,
        }

    async def _get_client(self):
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client

    async def close(self):
        """Ferme le client HTTP sous-jacent."""
        if self._client:
            await self._client.aclose()

    # ---------- Cache ----------

    def _cache_key(self, model: str, system: Optional[str], prompt: str, temperature: float, max_tokens: int) -> str:
        raw = json.dumps(
            {"model": model, "system": system, "prompt": prompt, "temperature": temperature, "max_tokens": max_tokens},
            sort_keys=True,
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _get_cached(self, key: str) -> Optional[LLMResponse]:
        entry = self._cache.get(key)
        if not entry:
            return None
        if time.time() - entry["stored_at"] > settings.CACHE_TTL:
            del self._cache[key]
            return None
        data = entry["response"].dict()
        data["cached"] = True
        return LLMResponse(**data)

    def _store_cache(self, key: str, response: LLMResponse):
        self._cache[key] = {"response": response, "stored_at": time.time()}

    def clear_cache(self):
        """Vide le cache des réponses."""
        self._cache.clear()

    # ---------- Génération ----------

    async def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        use_cache: bool = True,
        allow_fallback: bool = True,
    ) -> LLMResponse:
        """Génère une réponse via le LLM, avec cache et fallback automatiques."""
        model = model or self.default_model
        temperature = settings.LLM_TEMPERATURE if temperature is None else temperature
        max_tokens = settings.LLM_MAX_TOKENS if max_tokens is None else max_tokens

        cache_key = self._cache_key(model, system, prompt, temperature, max_tokens)
        if use_cache:
            cached = self._get_cached(cache_key)
            if cached:
                self.stats["cache_hits"] += 1
                return cached

        self.stats["total_calls"] += 1
        await self._rate_limiter.acquire()

        try:
            response = await self._call_provider(model, system, prompt, temperature, max_tokens)
        except Exception as e:
            self.stats["errors"] += 1
            logger.error(f"❌ Erreur LLM ({model}): {e}")

            if allow_fallback and model != self.fallback_model:
                logger.warning(f"🔁 Fallback vers {self.fallback_model}")
                self.stats["fallback_used"] += 1
                response = await self._call_provider(self.fallback_model, system, prompt, temperature, max_tokens)
            else:
                raise LLMException(f"Échec de l'appel LLM: {e}", code="LLM_CALL_FAILED")

        if use_cache:
            self._store_cache(cache_key, response)

        return response

    async def _call_provider(
        self, model: str, system: Optional[str], prompt: str, temperature: float, max_tokens: int
    ) -> LLMResponse:
        provider = _provider_for_model(model)
        start = time.time()

        if provider == LLMProvider.ANTHROPIC:
            content, tokens_in, tokens_out, finish_reason = await self._call_anthropic(
                model, system, prompt, temperature, max_tokens
            )
        else:
            content, tokens_in, tokens_out, finish_reason = await self._call_openai(
                model, system, prompt, temperature, max_tokens
            )

        return LLMResponse(
            content=content,
            model=model,
            provider=provider.value,
            tokens_input=tokens_in,
            tokens_output=tokens_out,
            cached=False,
            latency_seconds=round(time.time() - start, 3),
            finish_reason=finish_reason,
        )

    async def _call_openai(self, model: str, system: Optional[str], prompt: str, temperature: float, max_tokens: int):
        if not settings.OPENAI_API_KEY:
            raise LLMException("OPENAI_API_KEY manquant", code="LLM_MISSING_KEY")

        client = await self._get_client()
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        choice = data["choices"][0]
        usage = data.get("usage", {})
        return (
            choice["message"]["content"],
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
            choice.get("finish_reason"),
        )

    async def _call_anthropic(self, model: str, system: Optional[str], prompt: str, temperature: float, max_tokens: int):
        if not settings.ANTHROPIC_API_KEY:
            raise LLMException("ANTHROPIC_API_KEY manquant", code="LLM_MISSING_KEY")

        client = await self._get_client()
        payload = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            payload["system"] = system

        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": settings.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        usage = data.get("usage", {})
        return (
            text,
            usage.get("input_tokens", 0),
            usage.get("output_tokens", 0),
            data.get("stop_reason"),
        )

    # ---------- Statistiques ----------

    def get_stats(self) -> Dict:
        """Retourne les statistiques d'utilisation du service."""
        return {**self.stats, "cache_size": len(self._cache)}
