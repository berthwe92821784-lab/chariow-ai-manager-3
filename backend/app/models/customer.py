"""
Modèles pour les clients.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, DateTime
from sqlalchemy.orm import relationship
from .base import Base, TimestampMixin


class Customer(Base, TimestampMixin):
    """Client."""
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    chariow_id = Column(String(100), unique=True, index=True)
    email = Column(String(255), unique=True, index=True)
    first_name = Column(String(100))
    last_name = Column(String(100))
    phone = Column(String(50))

    # Adresses
    billing_address = Column(JSON)
    shipping_address = Column(JSON)

    # Préférences
    language = Column(String(10), default="fr")
    currency = Column(String(3), default="EUR")
    newsletter_subscribed = Column(Boolean, default=False)
    marketing_consent = Column(Boolean, default=False)

    # Segmentation
    segment = Column(String(50), default="new")  # new, regular, vip, churning, lost
    lifetime_value = Column(Float, default=0.0)
    total_orders = Column(Integer, default=0)
    total_spent = Column(Float, default=0.0)
    average_order_value = Column(Float, default=0.0)

    # Engagement
    last_visit_at = Column(DateTime)
    last_purchase_at = Column(DateTime)
    visit_count = Column(Integer, default=0)

    # IA
    ai_profile = Column(JSON, default={})  # Profil IA généré
    preferences = Column(JSON, default={})  # Préférences détectées
    churn_risk = Column(Float, default=0.0)
    next_purchase_prediction = Column(DateTime)
    recommended_products = Column(JSON, default=[])

    orders = relationship("Order", back_populates="customer")


class CustomerSegment(Base, TimestampMixin):
    """Segment de clientèle."""
    __tablename__ = "customer_segments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    criteria = Column(JSON, default={})  # Critères de segmentation
    customer_count = Column(Integer, default=0)
    average_ltv = Column(Float, default=0.0)

    # IA
    ai_generated = Column(Boolean, default=False)
    performance_score = Column(Float, default=0.0)
