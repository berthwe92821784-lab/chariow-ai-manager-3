"""
Health Monitor Service - Surveillance complète du système et des agents.

- Collecte de métriques système (CPU, RAM, disque, réseau)
- Historique des métriques
- Surveillance des agents enregistrés (heartbeat, détection de silence)
- Alertes automatiques basées sur des seuils configurables
"""
import asyncio
from collections import deque
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from ..core.config import settings
from ..core.logging import logger


class AlertLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class HealthMonitorService:
    """Service de surveillance de la santé du système et des agents."""

    DEFAULT_THRESHOLDS = {
        "cpu_percent": {"warning": 75.0, "critical": 90.0},
        "memory_percent": {"warning": 80.0, "critical": 92.0},
        "disk_percent": {"warning": 85.0, "critical": 95.0},
    }

    def __init__(self, history_size: int = 500, alert_history_size: int = 200):
        self.running = False
        self.metrics: Dict[str, Any] = {}
        self.history: deque = deque(maxlen=history_size)
        self.alerts: deque = deque(maxlen=alert_history_size)
        self.thresholds: Dict[str, Dict[str, float]] = {
            k: dict(v) for k, v in self.DEFAULT_THRESHOLDS.items()
        }
        self.agents_registry: Dict[str, Dict[str, Any]] = {}
        self._alert_callbacks: List[Callable] = []
        self._interval = settings.HEALTH_CHECK_INTERVAL
        self.started_at: Optional[datetime] = None

    # ---------- Cycle de vie ----------

    async def start_monitoring(self):
        """Démarre la boucle de surveillance."""
        self.running = True
        self.started_at = datetime.utcnow()
        logger.info("🏥 Health Monitor démarré")

        while self.running:
            try:
                await self._collect_metrics()
                await self._check_thresholds()
                await self._check_stale_agents()
            except Exception as e:
                logger.error(f"❌ Erreur Health Monitor: {e}")
            await asyncio.sleep(self._interval)

    async def stop(self):
        """Arrête la surveillance."""
        self.running = False
        logger.info("🏥 Health Monitor arrêté")

    # ---------- Collecte de métriques ----------

    async def _collect_metrics(self):
        """Collecte les métriques système."""
        try:
            import psutil
            disk = psutil.disk_usage("/")
            net = psutil.net_io_counters()
            self.metrics = {
                "cpu_percent": psutil.cpu_percent(interval=None),
                "cpu_count": psutil.cpu_count(),
                "memory_percent": psutil.virtual_memory().percent,
                "memory_available_mb": round(psutil.virtual_memory().available / (1024 * 1024), 2),
                "disk_percent": disk.percent,
                "disk_free_gb": round(disk.free / (1024 ** 3), 2),
                "network_sent_mb": round(net.bytes_sent / (1024 * 1024), 2),
                "network_recv_mb": round(net.bytes_recv / (1024 * 1024), 2),
                "process_count": len(psutil.pids()),
                "timestamp": datetime.utcnow().isoformat(),
            }
        except ImportError:
            logger.warning("⚠️ psutil non disponible, métriques système désactivées")
            self.metrics = {"timestamp": datetime.utcnow().isoformat(), "error": "psutil_unavailable"}

        self.history.append(self.metrics)

    async def get_metrics(self) -> Dict:
        """Retourne les métriques actuelles."""
        return self.metrics

    async def get_history(self, limit: int = 100) -> List[Dict]:
        """Retourne l'historique des métriques."""
        return list(self.history)[-limit:]

    # ---------- Alertes ----------

    def set_threshold(self, metric: str, warning: float, critical: float):
        """Configure un seuil d'alerte personnalisé pour une métrique."""
        self.thresholds[metric] = {"warning": warning, "critical": critical}

    def add_alert_callback(self, callback: Callable):
        """Ajoute un callback appelé à chaque nouvelle alerte (sync ou async)."""
        self._alert_callbacks.append(callback)

    async def _check_thresholds(self):
        for metric, bounds in self.thresholds.items():
            value = self.metrics.get(metric)
            if value is None:
                continue

            level = None
            if value >= bounds["critical"]:
                level = AlertLevel.CRITICAL
            elif value >= bounds["warning"]:
                level = AlertLevel.WARNING

            if level:
                await self._raise_alert(
                    source="system",
                    metric=metric,
                    value=value,
                    level=level,
                    message=f"{metric} à {value:.1f}% (seuil {level.value}: {bounds[level.value]}%)",
                )

    async def _raise_alert(self, source: str, metric: str, value: float, level: AlertLevel, message: str):
        alert = {
            "source": source,
            "metric": metric,
            "value": value,
            "level": level.value,
            "message": message,
            "timestamp": datetime.utcnow().isoformat(),
        }
        self.alerts.append(alert)
        logger.warning(f"🚨 [{level.value.upper()}] {message}")

        for callback in self._alert_callbacks:
            try:
                result = callback(alert)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as e:
                logger.error(f"❌ Erreur callback alerte: {e}")

    async def get_alerts(self, limit: int = 50, level: Optional[AlertLevel] = None) -> List[Dict]:
        """Retourne les alertes récentes, éventuellement filtrées par niveau."""
        alerts = list(self.alerts)
        if level:
            alerts = [a for a in alerts if a["level"] == level.value]
        return alerts[-limit:]

    # ---------- Surveillance des agents ----------

    def register_agent(self, agent_name: str, agent_type: str = "generic"):
        """Enregistre un agent pour la surveillance."""
        self.agents_registry[agent_name] = {
            "agent_type": agent_type,
            "state": "idle",
            "last_heartbeat": datetime.utcnow().isoformat(),
            "registered_at": datetime.utcnow().isoformat(),
            "run_count": 0,
            "error_count": 0,
        }

    def heartbeat(self, agent_name: str, state: str = "idle"):
        """Signale qu'un agent est actif, avec son état courant."""
        if agent_name not in self.agents_registry:
            self.register_agent(agent_name)

        entry = self.agents_registry[agent_name]
        entry["state"] = state
        entry["last_heartbeat"] = datetime.utcnow().isoformat()

        if state == "running":
            entry["run_count"] += 1
        elif state == "failed":
            entry["error_count"] += 1

    async def _check_stale_agents(self, stale_after_seconds: int = 300):
        now = datetime.utcnow()
        for name, entry in self.agents_registry.items():
            last = datetime.fromisoformat(entry["last_heartbeat"])
            silence = (now - last).total_seconds()

            if silence > stale_after_seconds and entry["state"] not in ("idle", "stale"):
                entry["state"] = "stale"
                await self._raise_alert(
                    source=f"agent:{name}",
                    metric="heartbeat",
                    value=silence,
                    level=AlertLevel.WARNING,
                    message=f"Agent '{name}' silencieux depuis {silence:.0f}s",
                )

    async def get_agents_status(self) -> Dict[str, Any]:
        """Retourne le statut de tous les agents surveillés."""
        return self.agents_registry

    # ---------- Rapport complet ----------

    async def get_extended_report(self) -> Dict[str, Any]:
        """Rapport de santé complet pour /api/v1/health/extended."""
        uptime = (datetime.utcnow() - self.started_at).total_seconds() if self.started_at else 0
        return {
            "status": "healthy" if not self._has_recent_critical_alert() else "degraded",
            "uptime_seconds": uptime,
            "metrics": self.metrics,
            "agents": self.agents_registry,
            "recent_alerts": list(self.alerts)[-10:],
            "thresholds": self.thresholds,
        }

    def _has_recent_critical_alert(self, window_seconds: int = 300) -> bool:
        now = datetime.utcnow()
        for alert in reversed(self.alerts):
            ts = datetime.fromisoformat(alert["timestamp"])
            if (now - ts).total_seconds() > window_seconds:
                break
            if alert["level"] == AlertLevel.CRITICAL.value:
                return True
        return False
