"""
Mémoire épisodique - Expériences structurées pour l'apprentissage.
"""
import json
from datetime import datetime
from typing import Any, Dict, List, Optional
from ..core.logging import logger


class EpisodicMemory:
    """Stockage des expériences pour l'apprentissage par renforcement."""

    def __init__(self):
        self._experiences: List[Dict] = []

    async def connect(self):
        """Initialise."""
        logger.info("🎬 Mémoire épisodique initialisée")

    async def record_experience(
        self,
        event_type: str,
        data: Dict,
        outcome: str = "neutral",
        agent_id: Optional[int] = None,
        reward: float = 0.0,
        context: Dict = None
    ):
        """Enregistre une expérience."""
        experience = {
            "id": f"exp_{datetime.utcnow().timestamp()}",
            "event_type": event_type,
            "data": data,
            "outcome": outcome,
            "agent_id": agent_id,
            "reward": reward,
            "context": context or {},
            "timestamp": datetime.utcnow().isoformat(),
            "learned": False
        }
        self._experiences.append(experience)

        # Limite la taille
        if len(self._experiences) > 10000:
            self._experiences = self._experiences[-5000:]

    async def find_similar(
        self,
        context: str,
        outcome_type: Optional[str] = None,
        limit: int = 5
    ) -> List[Dict]:
        """Trouve des expériences similaires."""
        # Matching simple par type d'événement
        filtered = self._experiences

        if outcome_type:
            filtered = [e for e in filtered if e["outcome"] == outcome_type]

        # Trie par récence et importance
        filtered.sort(
            key=lambda x: (x["reward"], x["timestamp"]),
            reverse=True
        )

        return filtered[:limit]

    async def extract_patterns(self, category: Optional[str] = None) -> List[Dict]:
        """Extrait des patterns des expériences."""
        experiences = self._experiences
        if category:
            experiences = [e for e in experiences if e["event_type"] == category]

        # Analyse simple des patterns
        success_rate = {}
        for exp in experiences:
            key = exp["event_type"]
            if key not in success_rate:
                success_rate[key] = {"total": 0, "success": 0}
            success_rate[key]["total"] += 1
            if exp["outcome"] == "success":
                success_rate[key]["success"] += 1

        insights = []
        for event_type, stats in success_rate.items():
            rate = stats["success"] / stats["total"] if stats["total"] > 0 else 0
            insights.append({
                "event_type": event_type,
                "success_rate": rate,
                "total_experiences": stats["total"],
                "recommendation": "continuer" if rate > 0.7 else "ajuster" if rate > 0.4 else "éviter"
            })

        return insights

    async def close(self):
        """Ferme."""
        pass
