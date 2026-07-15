"""
Modèles pour le système de mémoire.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, DateTime, LargeBinary
from sqlalchemy.orm import relationship
from .base import Base, TimestampMixin


class MemoryEntry(Base, TimestampMixin):
    """Entrée de mémoire."""
    __tablename__ = "memory_entries"

    id = Column(Integer, primary_key=True, index=True)
    memory_type = Column(String(50), nullable=False)  # short_term, long_term, episodic, semantic
    agent_id = Column(Integer, ForeignKey("agents.id"))

    # Contenu
    key = Column(String(500), index=True)
    value = Column(Text)
    data = Column(JSON, default={})

    # Classification
    category = Column(String(50), default="general")  # product, customer, sale, error, success, decision
    importance = Column(Float, default=0.5)  # 0.0 - 1.0
    confidence = Column(Float, default=0.8)

    # Contexte
    context = Column(JSON, default={})
    tags = Column(JSON, default=[])
    source = Column(String(100))  # agent_name, user, system, external

    # Durée de vie
    expires_at = Column(DateTime)
    access_count = Column(Integer, default=0)
    last_accessed_at = Column(DateTime)

    # Relations
    vectors = relationship("MemoryVector", back_populates="memory_entry")


class MemoryVector(Base, TimestampMixin):
    """Vecteur de mémoire pour recherche sémantique."""
    __tablename__ = "memory_vectors"

    id = Column(Integer, primary_key=True, index=True)
    memory_entry_id = Column(Integer, ForeignKey("memory_entries.id"), nullable=False)
    embedding = Column(LargeBinary)  # Vecteur sérialisé
    dimension = Column(Integer, default=384)
    model = Column(String(100), default="all-MiniLM-L6-v2")

    memory_entry = relationship("MemoryEntry", back_populates="vectors")
