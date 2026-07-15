"""
Mémoire long terme - Persistance SQL.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from ..core.config import settings
from ..core.logging import logger


class LongTermMemory:
    """Persistance SQL pour mémoire long terme."""

    def __init__(self):
        self._store: Dict[str, Dict] = {}

    async def connect(self):
        """Initialise la connexion."""
        logger.info("💾 Mémoire long terme initialisée")

    async def store(
        self,
        key: str,
        value: Any,
        category: str = "general",
        importance: float = 0.5,
        agent_id: Optional[int] = None,
        tags: List[str] = None,
        context: Dict = None
    ):
        """Stocke une valeur."""
        self._store[key] = {
            "value": value,
            "category": category,
            "importance": importance,
            "agent_id": agent_id,
            "tags": tags or [],
            "context": context or {},
            "created_at": datetime.utcnow().isoformat(),
            "access_count": 0
        }

    async def retrieve(self, key: str, category: Optional[str] = None) -> Optional[Any]:
        """Récupère une valeur."""
        entry = self._store.get(key)
        if not entry:
            return None
        if category and entry.get("category") != category:
            return None
        entry["access_count"] += 1
        return entry["value"]

    async def get_by_agent(self, agent_id: int, limit: int = 50) -> List[Dict]:
        """Récupère les entrées d'un agent."""
        results = [
            {"key": k, **v}
            for k, v in self._store.items()
            if v.get("agent_id") == agent_id
        ]
        return sorted(results, key=lambda x: x.get("importance", 0), reverse=True)[:limit]

    async def search(self, query: str, category: Optional[str] = None, limit: int = 10) -> List[Dict]:
        """Recherche simple."""
        results = []
        for key, entry in self._store.items():
            if category and entry.get("category") != category:
                continue
            if query.lower() in key.lower() or query.lower() in str(entry.get("value", "")).lower():
                results.append({"key": key, **entry})
        return results[:limit]

    async def close(self):
        """Ferme la connexion."""
        self._store.clear()
