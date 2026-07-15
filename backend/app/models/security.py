"""
Modèles pour la sécurité.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, DateTime
from sqlalchemy.orm import relationship
from .base import Base, TimestampMixin


class SecurityLog(Base, TimestampMixin):
    """Log de sécurité."""
    __tablename__ = "security_logs"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(50), nullable=False)  # login, access, anomaly, attack, error
    severity = Column(String(20), default="info")  # info, warning, critical, emergency

    # Source
    ip_address = Column(String(45))
    user_agent = Column(Text)
    user_id = Column(Integer, ForeignKey("customers.id"))
    session_id = Column(String(255))

    # Détails
    description = Column(Text)
    details = Column(JSON, default={})

    # Analyse IA
    ai_analysis = Column(Text)
    threat_score = Column(Float, default=0.0)
    is_threat = Column(Boolean, default=False)

    # Action
    action_taken = Column(String(100))
    resolved_at = Column(DateTime)
    resolved_by = Column(String(100))


class AccessToken(Base, TimestampMixin):
    """Token d'accès."""
    __tablename__ = "access_tokens"

    id = Column(Integer, primary_key=True, index=True)
    token = Column(String(500), unique=True, index=True)
    token_type = Column(String(20), default="bearer")

    # Propriétaire
    user_id = Column(Integer)
    user_type = Column(String(20), default="admin")  # admin, agent, api

    # Scopes
    scopes = Column(JSON, default=[])

    # Durée de vie
    expires_at = Column(DateTime, nullable=False)
    last_used_at = Column(DateTime)
    is_revoked = Column(Boolean, default=False)
    revoked_at = Column(DateTime)

    # Métadonnées
    device_info = Column(JSON, default={})
    ip_address = Column(String(45))
