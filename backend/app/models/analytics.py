"""
Modèles pour les analytics.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, DateTime
from sqlalchemy.orm import relationship
from .base import Base, TimestampMixin


class AnalyticsReport(Base, TimestampMixin):
    """Rapport d'analytics."""
    __tablename__ = "analytics_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(String(50), nullable=False)  # sales, traffic, conversion, product, customer
    name = Column(String(255), nullable=False)
    description = Column(Text)

    # Période
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    granularity = Column(String(20), default="daily")  # hourly, daily, weekly, monthly

    # Données
    data = Column(JSON, default={})
    summary = Column(Text)
    insights = Column(JSON, default=[])
    recommendations = Column(JSON, default=[])

    # Métriques clés
    kpis = Column(JSON, default={})

    # IA
    ai_generated = Column(Boolean, default=False)
    ai_analysis = Column(Text)
    confidence_score = Column(Float, default=0.0)

    # Export
    export_url = Column(String(500))
    export_formats = Column(JSON, default=[])


class KPI(Base, TimestampMixin):
    """Indicateur clé de performance."""
    __tablename__ = "kpis"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    kpi_type = Column(String(50), nullable=False)  # revenue, conversion, retention, etc.
    category = Column(String(50), default="general")

    # Valeurs
    current_value = Column(Float, nullable=False)
    previous_value = Column(Float)
    target_value = Column(Float)
    unit = Column(String(20))

    # Variation
    change_amount = Column(Float)
    change_percent = Column(Float)
    trend = Column(String(20), default="stable")  # up, down, stable

    # Alertes
    alert_threshold_high = Column(Float)
    alert_threshold_low = Column(Float)
    alert_triggered = Column(Boolean, default=False)

    # Métadonnées
    period = Column(String(20), default="daily")
    meta_data = Column(JSON, default={})
