"""
Mémoire court terme - Cache rapide (Redis/simulé).
"""
import json
import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from ..core.config import settings
from ..core.logging import logger


class ShortTermMemory:
    """Cache en mémoire rapide avec TTL."""

    def __init__(self):
        self._cache: Dict[str, Dict] = {}
        self._lock = asyncio.Lock()

    async def connect(self):
        """Initialise la connexion."""
        logger.info("⚡ Mémoire court terme initialisée")

    async def set(
        self, 
        key: str, 
        value: Any, 
        ttl: int = 3600,
        tags: List[str] = None
    ):
        """Stocke une valeur avec TTL."""
        async with self._lock:
            self._cache[key] = {
                "value": value,
                "expires_at": datetime.utcnow() + timedelta(seconds=ttl),
                "created_at": datetime.utcnow(),
                "access_count": 0,
                "tags": tags or []
            }

    async def get(self, key: str) -> Optional[Any]:
        """Récupère une valeur si non expirée."""
        async with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None

            if datetime.utcnow() > entry["expires_at"]:
                del self._cache[key]
                return None

            entry["access_count"] += 1
            return entry["value"]

    async def delete(self, key: str):
        """Supprime une entrée."""
        async with self._lock:
            self._cache.pop(key, None)

    async def get_by_pattern(self, pattern: str) -> List[Dict]:
        """Récupère par pattern de clé."""
        async with self._lock:
            results = []
            for key, entry in self._cache.items():
                if pattern in key and datetime.utcnow() <= entry["expires_at"]:
                    results.append({"key": key, **entry})
            return results

    async def get_by_agent(self, agent_id: int, limit: int = 50) -> List[Dict]:
        """Récupère les entrées d'un agent."""
        return await self.get_by_pattern(f"agent:{agent_id}")

    async def get_important_entries(self, threshold: float = 0.7) -> List[Dict]:
        """Récupère les entrées importantes pour consolidation."""
        async with self._lock:
            important = []
            for key, entry in list(self._cache.items()):
                if datetime.utcnow() > entry["expires_at"]:
                    continue
                # Détermine l'importance par fréquence d'accès
                if entry["access_count"] >= 3:
                    important.append({"key": key, **entry})
            return important

    async def cleanup(self):
        """Nettoie les entrées expirées."""
        async with self._lock:
            expired = [
                key for key, entry in list(self._cache.items())
                if datetime.utcnow() > entry["expires_at"]
            ]
            for key in expired:
                del self._cache[key]
            logger.info(f"🧹 {len(expired)} entrées expirées nettoyées")

    async def close(self):
        """Ferme la connexion."""
        self._cache.clear()
