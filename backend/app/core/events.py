"""
Gestion du cycle de vie de l'application.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
import asyncio

from .logging import setup_logging
from .config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gestion du cycle de vie."""
    # Import local pour éviter l'import circulaire
    from ..memory.unified_memory import UnifiedMemorySystem
    from ..services.health_monitor import HealthMonitorService
    from ..services.llm_service import LLMService
    from ..services.chariow_api import ChariowAPIService
    from ..services.notification_service import NotificationService
    from ..services.scheduler_service import SchedulerService
    from ..agents.orchestrator import OrchestratorAgent
    from ..agents.product_creator import ProductCreatorAgent
    from ..agents.market_research import MarketResearchAgent
    from ..agents.design_agent import DesignAgent
    from ..agents.seo_agent import SEOAgent
    from ..agents.marketing_agent import MarketingAgent
    from ..agents.social_media_manager import SocialMediaManagerAgent
    from ..agents.video_creator_agent import VideoCreatorAgent

    # Startup
    setup_logging()
    print(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} démarré")
    if getattr(settings, "CHARIOW_SANDBOX_MODE", False):
        print("🧪 Mode SANDBOX Chariow activé (pas de vrais paiements)")
    else:
        print("💳 Mode PRODUCTION Chariow")

    # Initialisation de la mémoire
    memory = UnifiedMemorySystem()
    await memory.initialize()
    app.state.memory = memory

    # Démarrage du health monitor
    health_monitor = HealthMonitorService()
    asyncio.create_task(health_monitor.start_monitoring())
    app.state.health_monitor = health_monitor

    # Services complémentaires (Étape 3)
    app.state.llm_service = LLMService()
    app.state.chariow_api = ChariowAPIService()
    app.state.notifications = NotificationService()

    scheduler = SchedulerService()
    await scheduler.start()
    app.state.scheduler = scheduler

    # Orchestrateur singleton avec agents initialisés
    orchestrator = OrchestratorAgent()
    await orchestrator.initialize(memory)

    # Injecter les services dans les agents spécialisés et les ré-enregistrer
    pca = ProductCreatorAgent(
        llm_service=app.state.llm_service,
        chariow_service=app.state.chariow_api
    )
    await pca.initialize(memory)
    orchestrator.register_agent(pca)

    mra = MarketResearchAgent(llm_service=app.state.llm_service)
    await mra.initialize(memory)
    orchestrator.register_agent(mra)

    da = DesignAgent(llm_service=app.state.llm_service)
    await da.initialize(memory)
    orchestrator.register_agent(da)

    seo = SEOAgent(llm_service=app.state.llm_service)
    await seo.initialize(memory)
    orchestrator.register_agent(seo)

    mkt = MarketingAgent(llm_service=app.state.llm_service)
    await mkt.initialize(memory)
    orchestrator.register_agent(mkt)

    smm = SocialMediaManagerAgent(llm_service=app.state.llm_service)
    await smm.initialize(memory)
    orchestrator.register_agent(smm)

    vca = VideoCreatorAgent(llm_service=app.state.llm_service)
    await vca.initialize(memory)
    orchestrator.register_agent(vca)

    app.state.orchestrator = orchestrator
    print(f"🎯 Orchestrateur prêt avec {len(orchestrator.registered_agents)} agents")

    yield

    # Shutdown
    await scheduler.stop()
    await health_monitor.stop()
    await app.state.llm_service.close()
    await app.state.chariow_api.close()
    await app.state.notifications.close()
    await orchestrator.shutdown()
    await memory.close()
    print(f"⛔ {settings.APP_NAME} arrêté proprement")
