"""
Modèles pour les tâches orchestrées.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, DateTime, Enum
from sqlalchemy.orm import relationship
import enum
from .base import Base, TimestampMixin


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"
    PAUSED = "paused"


class TaskPriority(int, enum.Enum):
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4
    BACKGROUND = 5


class Task(Base, TimestampMixin):
    """Tâche orchestrée."""
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(100), unique=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)

    # Classification
    task_type = Column(String(50), nullable=False)
    priority = Column(Integer, default=TaskPriority.MEDIUM)
    status = Column(String(20), default=TaskStatus.PENDING)

    # Planification
    scheduled_at = Column(DateTime)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    deadline = Column(DateTime)
    estimated_duration = Column(Float)  # En secondes
    actual_duration = Column(Float)

    # Données
    input_data = Column(JSON, default={})
    output_data = Column(JSON, default={})
    result_summary = Column(Text)

    # Exécution
    assigned_agent = Column(String(100))
    assigned_agents = Column(JSON, default=[])  # Pour exécution parallèle
    execution_mode = Column(String(20), default="sequential")  # sequential, parallel, hybrid

    # Gestion des erreurs
    error_message = Column(Text)
    error_details = Column(JSON, default={})
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)

    # Qualité
    quality_score = Column(Float)
    validation_result = Column(JSON, default={})

    # Métadonnées
    parent_task_id = Column(Integer, ForeignKey("tasks.id"))
    orchestrator_id = Column(String(100))
    tags = Column(JSON, default=[])
    meta_data = Column(JSON, default={})

    # Dépendances
    dependencies = relationship("TaskDependency", foreign_keys="TaskDependency.task_id", back_populates="task")
    dependents = relationship("TaskDependency", foreign_keys="TaskDependency.depends_on_task_id", back_populates="depends_on_task")


class TaskDependency(Base, TimestampMixin):
    """Dépendance entre tâches."""
    __tablename__ = "task_dependencies"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    depends_on_task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    dependency_type = Column(String(20), default="required")  # required, optional, conditional
    condition = Column(Text)  # Expression conditionnelle

    task = relationship("Task", foreign_keys=[task_id], back_populates="dependencies")
    depends_on_task = relationship("Task", foreign_keys=[depends_on_task_id], back_populates="dependents")
