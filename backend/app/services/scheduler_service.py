"""
Scheduler Service - Planification et exécution de tâches périodiques.

Moteur asyncio léger, avec persistance de l'historique d'exécution dans le
modèle Task (base SQL). Une intégration Celery/Redis pourra remplacer ce
moteur si un scaling horizontal multi-processus devient nécessaire.
"""
import asyncio
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session

from ..core.exceptions import ChariowException
from ..core.logging import logger
from ..models.base import SessionLocal
from ..models.task import Task, TaskStatus, TaskPriority


class SchedulerException(ChariowException):
    """Exception liée au planificateur."""
    pass


class _ScheduledJob:
    """Représente un job planifié en mémoire."""

    def __init__(
        self,
        job_id: str,
        name: str,
        func: Callable,
        interval_seconds: Optional[float] = None,
        run_at: Optional[datetime] = None,
        args: tuple = (),
        kwargs: Optional[dict] = None,
        max_retries: int = 3,
    ):
        self.job_id = job_id
        self.name = name
        self.func = func
        self.interval_seconds = interval_seconds
        self.args = args
        self.kwargs = kwargs or {}
        self.max_retries = max_retries
        self.enabled = True
        self.next_run = run_at or datetime.utcnow()
        self.last_run: Optional[datetime] = None
        self.run_count = 0
        self.fail_count = 0


class SchedulerService:
    """Planificateur de tâches asynchrones avec persistance et reprise sur erreur."""

    def __init__(self, poll_interval: float = 1.0):
        self.poll_interval = poll_interval
        self.jobs: Dict[str, _ScheduledJob] = {}
        self.running = False
        self._loop_task: Optional[asyncio.Task] = None

    # ---------- Cycle de vie ----------

    async def start(self):
        """Démarre la boucle du planificateur."""
        self.running = True
        logger.info("⏰ Scheduler démarré")
        self._loop_task = asyncio.create_task(self._loop())

    async def stop(self):
        """Arrête le planificateur."""
        self.running = False
        if self._loop_task:
            self._loop_task.cancel()
        logger.info("⏰ Scheduler arrêté")

    async def _loop(self):
        while self.running:
            now = datetime.utcnow()
            due_jobs = [j for j in self.jobs.values() if j.enabled and j.next_run <= now]
            for job in due_jobs:
                asyncio.create_task(self._run_job(job))
            await asyncio.sleep(self.poll_interval)

    # ---------- Enregistrement de jobs ----------

    def schedule_once(
        self,
        name: str,
        func: Callable,
        run_at: Optional[datetime] = None,
        delay_seconds: Optional[float] = None,
        args: tuple = (),
        kwargs: Optional[dict] = None,
        max_retries: int = 3,
    ) -> str:
        """Planifie une exécution unique, à une date donnée ou après un délai."""
        if run_at is None:
            run_at = datetime.utcnow() + timedelta(seconds=delay_seconds or 0)

        job_id = str(uuid.uuid4())
        self.jobs[job_id] = _ScheduledJob(
            job_id, name, func, run_at=run_at, args=args, kwargs=kwargs, max_retries=max_retries
        )
        logger.info(f"📅 Tâche unique planifiée: {name} @ {run_at.isoformat()}")
        return job_id

    def schedule_recurring(
        self,
        name: str,
        func: Callable,
        interval_seconds: float,
        args: tuple = (),
        kwargs: Optional[dict] = None,
        start_immediately: bool = True,
        max_retries: int = 3,
    ) -> str:
        """Planifie une exécution récurrente à intervalle fixe."""
        job_id = str(uuid.uuid4())
        run_at = datetime.utcnow() if start_immediately else datetime.utcnow() + timedelta(seconds=interval_seconds)
        self.jobs[job_id] = _ScheduledJob(
            job_id, name, func, interval_seconds=interval_seconds, run_at=run_at,
            args=args, kwargs=kwargs, max_retries=max_retries,
        )
        logger.info(f"🔁 Tâche récurrente planifiée: {name} toutes les {interval_seconds}s")
        return job_id

    def cancel(self, job_id: str):
        """Annule définitivement un job planifié."""
        self.jobs.pop(job_id, None)

    def pause(self, job_id: str):
        """Met un job en pause sans le supprimer."""
        if job_id in self.jobs:
            self.jobs[job_id].enabled = False

    def resume(self, job_id: str):
        """Réactive un job mis en pause."""
        if job_id in self.jobs:
            self.jobs[job_id].enabled = True

    # ---------- Exécution ----------

    async def _run_job(self, job: _ScheduledJob):
        db_task_id = await asyncio.to_thread(self._create_task_record, job)
        start = time.time()
        job.last_run = datetime.utcnow()
        # Désactive temporairement pour éviter un double déclenchement pendant l'exécution
        job.enabled = False

        for attempt in range(job.max_retries + 1):
            try:
                if asyncio.iscoroutinefunction(job.func):
                    result = await job.func(*job.args, **job.kwargs)
                else:
                    result = await asyncio.to_thread(job.func, *job.args, **job.kwargs)

                job.run_count += 1
                await asyncio.to_thread(
                    self._update_task_record, db_task_id, TaskStatus.COMPLETED, result, None, time.time() - start
                )
                break
            except Exception as e:
                job.fail_count += 1
                logger.error(f"❌ Erreur job '{job.name}' (tentative {attempt + 1}): {e}")
                if attempt < job.max_retries:
                    await asyncio.sleep(2 ** attempt)
                else:
                    await asyncio.to_thread(
                        self._update_task_record, db_task_id, TaskStatus.FAILED, None, str(e), time.time() - start
                    )

        # Replanification si le job est récurrent, sinon il reste désactivé (terminé)
        if job.interval_seconds and job.job_id in self.jobs:
            job.next_run = datetime.utcnow() + timedelta(seconds=job.interval_seconds)
            job.enabled = True

    def _create_task_record(self, job: _ScheduledJob) -> Optional[int]:
        """Crée un enregistrement Task en base pour la traçabilité de l'exécution."""
        db: Session = SessionLocal()
        try:
            task = Task(
                task_id=job.job_id,
                name=job.name,
                task_type="scheduled",
                priority=TaskPriority.MEDIUM,
                status=TaskStatus.RUNNING,
                started_at=datetime.utcnow(),
                assigned_agent="scheduler",
                max_retries=job.max_retries,
            )
            db.add(task)
            db.commit()
            db.refresh(task)
            return task.id
        except Exception as e:
            logger.error(f"❌ Impossible d'enregistrer la tâche planifiée: {e}")
            db.rollback()
            return None
        finally:
            db.close()

    def _update_task_record(
        self,
        task_db_id: Optional[int],
        status: TaskStatus,
        result: Any = None,
        error: Optional[str] = None,
        duration: float = 0.0,
    ):
        if task_db_id is None:
            return

        db: Session = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_db_id).first()
            if task:
                task.status = status
                task.completed_at = datetime.utcnow()
                task.actual_duration = duration
                if error:
                    task.error_message = error
                if result is not None:
                    task.result_summary = str(result)[:1000]
                db.commit()
        except Exception as e:
            logger.error(f"❌ Impossible de mettre à jour la tâche planifiée: {e}")
            db.rollback()
        finally:
            db.close()

    # ---------- Statut ----------

    def get_jobs_status(self) -> Dict[str, Dict]:
        """Retourne le statut de tous les jobs planifiés."""
        return {
            job_id: {
                "name": job.name,
                "enabled": job.enabled,
                "next_run": job.next_run.isoformat() if job.next_run else None,
                "last_run": job.last_run.isoformat() if job.last_run else None,
                "run_count": job.run_count,
                "fail_count": job.fail_count,
                "recurring": job.interval_seconds is not None,
            }
            for job_id, job in self.jobs.items()
        }
