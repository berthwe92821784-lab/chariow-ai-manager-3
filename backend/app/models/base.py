"""
Modèle de base avec timestamps.
"""
import os
from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from ..core.config import settings

# ═══════════════════════════════════════════════════════
# CORRECTION: Créer automatiquement le dossier data/
# pour SQLite (évite "unable to open database file")
# ═══════════════════════════════════════════════════════
if "sqlite" in settings.DATABASE_URL:
    # Extraire le chemin du fichier depuis sqlite:///./data/chariow.db
    db_path = settings.DATABASE_URL.replace("sqlite:///", "")
    # Si c'est un chemin relatif comme ./data/chariow.db
    if db_path.startswith("./"):
        # Calculer le chemin absolu depuis le backend/
        backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        db_path = os.path.join(backend_dir, db_path[2:])
    db_dir = os.path.dirname(db_path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
        print(f"📁 Dossier data créé: {db_dir}")

Base = declarative_base()

engine = create_engine(
    settings.DATABASE_URL,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    echo=settings.DEBUG,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class TimestampMixin:
    """Mixin pour les timestamps automatiques."""
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


def get_db() -> Session:
    """Dépendance pour obtenir une session DB."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
