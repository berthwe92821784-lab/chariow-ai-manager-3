"""
Mémoire vectorielle - Recherche sémantique avec ChromaDB.
"""
import os
import json
import numpy as np
from typing import Any, Dict, List, Optional
from ..core.config import settings
from ..core.logging import logger


class VectorStore:
    """Stockage et recherche vectorielle."""

    def __init__(self):
        self.collection = None
        self.client = None

    async def initialize(self):
        """Initialise ChromaDB."""
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            os.makedirs(settings.VECTOR_STORE_PATH, exist_ok=True)

            self.client = chromadb.Client(
                ChromaSettings(
                    chroma_db_impl="duckdb+parquet",
                    persist_directory=settings.VECTOR_STORE_PATH,
                    anonymized_telemetry=False
                )
            )

            self.collection = self.client.get_or_create_collection(
                name="chariow_memory",
                metadata={"description": "Mémoire vectorielle CHARIOW AI"}
            )

            logger.info("🔍 Mémoire vectorielle initialisée")
        except ImportError:
            logger.warning("ChromaDB non disponible, utilisation du fallback")
            self._fallback_store = {}

    async def add(
        self,
        id: str,
        text: str,
        metadata: Dict = None
    ):
        """Ajoute un document vectorisé."""
        if self.collection:
            self.collection.add(
                ids=[id],
                documents=[text],
                metadatas=[metadata or {}]
            )
        else:
            self._fallback_store[id] = {"text": text, "metadata": metadata}

    async def search(
        self,
        query: str,
        n_results: int = 10,
        where: Optional[Dict] = None
    ) -> List[Dict]:
        """Recherche sémantique."""
        if self.collection:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results,
                where=where
            )

            formatted = []
            for i, doc in enumerate(results["documents"][0]):
                formatted.append({
                    "text": doc,
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "similarity": results["distances"][0][i] if results["distances"] else 0.0,
                    "id": results["ids"][0][i]
                })
            return formatted
        else:
            # Fallback simple
            return []

    async def delete(self, id: str):
        """Supprime un document."""
        if self.collection:
            self.collection.delete(ids=[id])

    async def close(self):
        """Ferme la connexion."""
        if self.client:
            pass  # ChromaDB persiste automatiquement
