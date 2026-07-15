"""
Modèles pour les agents.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, DateTime
from sqlalchemy.orm import relationship
from .base import Base, TimestampMixin


class Agent(Base, TimestampMixin):
    """Agent IA enregistré."""
    __tablename__ = "agents"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    agent_type = Column(String(50), nullable=False)
    description = Column(Text)
    status = Column(String(20), default="idle")  # idle, running, paused, error
    config = Column(JSON, default={})
    capabilities = Column(JSON, default=[])
    learning_rate = Column(Float, default=0.01)
    success_rate = Column(Float, default=1.0)
    total_runs = Column(Integer, default=0)
    failed_runs = Column(Integer, default=0)
    average_execution_time = Column(Float, default=0.0)
    last_run_at = Column(DateTime)
    version = Column(String(20), default="1.0.0")
    is_active = Column(Boolean, default=True)
    priority = Column(Integer, default=5)

    runs = relationship("AgentRun", back_populates="agent")
    metrics = relationship("AgentMetric", back_populates="agent")


class AgentRun(Base, TimestampMixin):
    """Exécution d'un agent."""
    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey("agents.id"), nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id"))
    status = Column(String(20), default="pending")  # pending, running, completed, failed, retrying
    input_data = Column(JSON)
    output_data = Column(JSON)
    error_message = Column(Text)
    execution_time = Column(Float)
    quality_score = Column(Float)
    retry_count = Column(Integer, default=0)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)

    agent = relationship("Agent", back_populates="runs")


class AgentMetric(Base, TimestampMixin):
    """Métriques de performance d'un agent."""
    __tablename__ = "agent_metrics"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey("agents.id"), nullable=False)
    metric_type = Column(String(50), nullable=False)  # accuracy, speed, quality, reliability
    value = Column(Float, nullable=False)
    context = Column(JSON)

    agent = relationship("Agent", back_populates="metrics")
