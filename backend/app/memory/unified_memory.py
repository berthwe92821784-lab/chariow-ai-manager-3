"""
Système de mémoire unifié - Cerveau central de CHARIOW AI.
Intègre mémoire court terme, long terme, vectorielle et épisodique.
"""
import asyncio
import json
import pickle
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from .short_term import ShortTermMemory
from .long_term import LongTermMemory
from .vector_store import VectorStore
from .episodic_memory import EpisodicMemory
from ..core.config import settings
from ..core.logging import logger


class UnifiedMemorySystem:
    """
    Système de mémoire unifié avec 4 couches:
    1. Mémoire court terme (Redis/cache rapide)
    2. Mémoire long terme (Base de données SQL)
    3. Mémoire vectorielle (ChromaDB/similarité)
    4. Mémoire épisodique (Expériences structurées)
    """

    def __init__(self):
        self.short_term = None
        self.long_term = None
        self.vector_store = None
        self.episodic = None
        self.initialized = False

    async def initialize(self):
        """Initialise toutes les couches de mémoire."""
        logger.info("🧠 Initialisation du système de mémoire unifié...")

        self.short_term = ShortTermMemory()
        await self.short_term.connect()

        self.long_term = LongTermMemory()
        await self.long_term.connect()

        self.vector_store = VectorStore()
        await self.vector_store.initialize()

        self.episodic = EpisodicMemory()
        await self.episodic.connect()

        self.initialized = True
        logger.info("✅ Système de mémoire unifié prêt")

    async def store(
        self,
        key: str,
        value: Any,
        memory_type: str = "short_term",
        category: str = "general",
        importance: float = 0.5,
        agent_id: Optional[int] = None,
        tags: List[str] = None,
        context: Dict = None,
        ttl: Optional[int] = None
    ) -> bool:
        """
        Stocke une information dans la mémoire appropriée.

        Args:
            key: Clé d'identification
            value: Valeur à stocker
            memory_type: Type de mémoire (short_term, long_term, vector, episodic)
            category: Catégorie (product, customer, sale, error, success, decision)
            importance: Importance (0.0 - 1.0)
            agent_id: ID de l'agent source
            tags: Tags pour la classification
            context: Contexte additionnel
            ttl: Durée de vie en secondes
        """
        if not self.initialized:
            await self.initialize()

        tags = tags or []
        context = context or {}

        try:
            # Stocke dans toutes les couches pertinentes
            if memory_type in ["short_term", "all"]:
                await self.short_term.set(
                    key, value, 
                    ttl=ttl or settings.MEMORY_SHORT_TERM_TTL,
                    tags=tags
                )

            if memory_type in ["long_term", "all"] or importance >= 0.7:
                await self.long_term.store(
                    key=key,
                    value=value,
                    category=category,
                    importance=importance,
                    agent_id=agent_id,
                    tags=tags,
                    context=context
                )

            if memory_type in ["vector", "all"]:
                text_value = self._extract_text(value)
                if text_value:
                    await self.vector_store.add(
                        id=f"{key}_{datetime.utcnow().timestamp()}",
                        text=text_value,
                        metadata={
                            "key": key,
                            "category": category,
                            "importance": importance,
                            "agent_id": agent_id,
                            "tags": tags,
                            "context": context
                        }
                    )

            if memory_type in ["episodic", "all"] and category in ["success", "error", "decision"]:
                await self.episodic.record_experience(
                    event_type=category,
                    data={"key": key, "value": value, "context": context},
                    outcome="success" if category == "success" else "failure" if category == "error" else "neutral",
                    agent_id=agent_id
                )

            return True

        except Exception as e:
            logger.error(f"❌ Erreur stockage mémoire: {e}")
            return False

    async def retrieve(
        self,
        key: str,
        memory_type: str = "all",
        category: Optional[str] = None
    ) -> Optional[Any]:
        """Récupère une information de la mémoire."""
        if not self.initialized:
            await self.initialize()

        # Priorité: court terme -> long terme -> vectorielle
        if memory_type in ["short_term", "all"]:
            value = await self.short_term.get(key)
            if value is not None:
                return value

        if memory_type in ["long_term", "all"]:
            value = await self.long_term.retrieve(key, category)
            if value is not None:
                # Met en cache court terme
                await self.short_term.set(key, value)
                return value

        return None

    async def search(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 10,
        min_similarity: float = 0.5
    ) -> List[Dict]:
        """Recherche sémantique dans la mémoire vectorielle."""
        if not self.initialized:
            await self.initialize()

        results = await self.vector_store.search(
            query=query,
            n_results=limit,
            where={"category": category} if category else None
        )

        # Filtre par similarité minimale
        filtered = [
            r for r in results 
            if r.get("similarity", 0) >= min_similarity
        ]

        return filtered

    async def get_similar_experiences(
        self,
        context: str,
        outcome_type: Optional[str] = None,
        limit: int = 5
    ) -> List[Dict]:
        """Récupère des expériences similaires pour l'apprentissage."""
        return await self.episodic.find_similar(
            context=context,
            outcome_type=outcome_type,
            limit=limit
        )

    async def get_agent_memory(
        self,
        agent_id: int,
        memory_type: str = "all",
        limit: int = 50
    ) -> List[Dict]:
        """Récupère la mémoire spécifique à un agent."""
        memories = []

        if memory_type in ["short_term", "all"]:
            stm = await self.short_term.get_by_agent(agent_id, limit)
            memories.extend([{"type": "short_term", "data": m} for m in stm])

        if memory_type in ["long_term", "all"]:
            ltm = await self.long_term.get_by_agent(agent_id, limit)
            memories.extend([{"type": "long_term", "data": m} for m in ltm])

        if memory_type in ["episodic", "all"]:
            em = await self.episodic.get_by_agent(agent_id, limit)
            memories.extend([{"type": "episodic", "data": m} for m in em])

        # Trie par importance et date
        memories.sort(
            key=lambda x: (
                x["data"].get("importance", 0.5),
                x["data"].get("created_at", datetime.min)
            ),
            reverse=True
        )

        return memories[:limit]

    async def consolidate(self):
        """Consolide la mémoire court terme vers long terme."""
        logger.info("🔄 Consolidation de la mémoire...")

        # Récupère les entrées importantes du court terme
        important_entries = await self.short_term.get_important_entries(threshold=0.7)

        for entry in important_entries:
            await self.long_term.store(
                key=entry["key"],
                value=entry["value"],
                category=entry.get("category", "general"),
                importance=entry.get("importance", 0.7),
                tags=entry.get("tags", [])
            )

        # Nettoie le court terme
        await self.short_term.cleanup()

        logger.info(f"✅ {len(important_entries)} entrées consolidées")

    async def get_insights(self, category: Optional[str] = None) -> List[Dict]:
        """Génère des insights à partir des patterns de mémoire."""
        return await self.episodic.extract_patterns(category)

    def _extract_text(self, value: Any) -> Optional[str]:
        """Extrait le texte d'une valeur pour l'embedding."""
        if isinstance(value, str):
            return value
        elif isinstance(value, dict):
            # Concatène les valeurs textuelles
            texts = []
            for k, v in value.items():
                if isinstance(v, str):
                    texts.append(f"{k}: {v}")
                elif isinstance(v, (int, float)):
                    texts.append(f"{k}: {v}")
            return " ".join(texts)
        elif isinstance(value, list):
            return " ".join(str(item) for item in value if isinstance(item, str))
        return str(value) if value is not None else None

    async def close(self):
        """Ferme proprement toutes les connexions mémoire."""
        if self.short_term:
            await self.short_term.close()
        if self.long_term:
            await self.long_term.close()
        if self.vector_store:
            await self.vector_store.close()
        if self.episodic:
            await self.episodic.close()
        logger.info("👋 Système de mémoire fermé")
