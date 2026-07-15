"""
Modèles pour les campagnes marketing.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, DateTime, Enum
from sqlalchemy.orm import relationship
import enum
from .base import Base, TimestampMixin


class CampaignStatus(str, enum.Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class CampaignType(str, enum.Enum):
    EMAIL = "email"
    SOCIAL = "social"
    ADS = "ads"
    SEO = "seo"
    CONTENT = "content"
    PUSH = "push"
    SMS = "sms"
    MULTI = "multi"


class Campaign(Base, TimestampMixin):
    """Campagne marketing."""
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    campaign_type = Column(String(20), default=CampaignType.EMAIL)
    status = Column(String(20), default=CampaignStatus.DRAFT)
    description = Column(Text)

    # Planification
    scheduled_at = Column(DateTime)
    started_at = Column(DateTime)
    ended_at = Column(DateTime)
    timezone = Column(String(50), default="Europe/Paris")

    # Ciblage
    target_audience = Column(JSON, default={})
    target_segments = Column(JSON, default=[])
    target_count = Column(Integer, default=0)

    # Contenu
    subject = Column(String(255))
    content = Column(Text)
    html_content = Column(Text)
    template_id = Column(String(100))

    # Canaux
    channels = Column(JSON, default=[])  # ["email", "facebook", "instagram"]
    channel_configs = Column(JSON, default={})

    # Budget
    budget = Column(Float, default=0.0)
    spent = Column(Float, default=0.0)
    currency = Column(String(3), default="EUR")

    # Objectifs
    goals = Column(JSON, default={})  # {revenue: 10000, conversions: 100}

    # IA
    ai_generated = Column(Boolean, default=False)
    ai_meta_data = Column(JSON, default={})
    optimization_enabled = Column(Boolean, default=True)

    performances = relationship("CampaignPerformance", back_populates="campaign")


class CampaignPerformance(Base, TimestampMixin):
    """Performance d'une campagne."""
    __tablename__ = "campaign_performances"

    id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=False)
    date = Column(DateTime, nullable=False)

    # Métriques
    impressions = Column(Integer, default=0)
    clicks = Column(Integer, default=0)
    conversions = Column(Integer, default=0)
    revenue = Column(Float, default=0.0)
    cost = Column(Float, default=0.0)

    # Engagement
    opens = Column(Integer, default=0)
    open_rate = Column(Float, default=0.0)
    click_rate = Column(Float, default=0.0)
    conversion_rate = Column(Float, default=0.0)
    unsubscribe_count = Column(Integer, default=0)
    bounce_count = Column(Integer, default=0)

    # Réseaux sociaux
    likes = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    reach = Column(Integer, default=0)

    campaign = relationship("Campaign", back_populates="performances")
