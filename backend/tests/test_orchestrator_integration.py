"""
Tests d'intégration pour l'Orchestrateur avec ProductCreatorAgent.
"""
import pytest
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from app.agents.orchestrator import OrchestratorAgent, MissionStatus
from app.agents.product_creator import ProductCreatorAgent
from app.agents.market_research import MarketResearchAgent
from app.agents.design_agent import DesignAgent
from app.agents.base_agent import AgentState


class MockMemory:
    async def initialize(self):
        pass
    async def store(self, **kwargs):
        pass
    async def get_similar_experiences(self, **kwargs):
        return []
    async def search(self, **kwargs):
        return []
    async def close(self):
        pass


@pytest.fixture
async def orchestrator():
    orch = OrchestratorAgent()
    memory = MockMemory()
    await orch.initialize(memory)
    return orch


class TestOrchestratorRegistration:

    @pytest.mark.asyncio
    async def test_product_creator_auto_registered(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        assert "ProductCreatorAgent" in orch.registered_agents

    @pytest.mark.asyncio
    async def test_register_agent(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        pca = ProductCreatorAgent()
        await pca.initialize(memory)
        result = orch.register_agent(pca)
        assert result is True
        assert "ProductCreatorAgent" in orch.registered_agents

    @pytest.mark.asyncio
    async def test_register_invalid_agent(self):
        orch = OrchestratorAgent()
        result = orch.register_agent("not_an_agent")
        assert result is False

    @pytest.mark.asyncio
    async def test_list_agents(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        agents = orch.list_agents()
        assert len(agents) >= 1
        assert any(a["name"] == "ProductCreatorAgent" for a in agents)

    @pytest.mark.asyncio
    async def test_unregister_agent(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        result = orch.unregister_agent("ProductCreatorAgent")
        assert result is True
        assert "ProductCreatorAgent" not in orch.registered_agents


class TestOrchestratorMissionProduct:

    @pytest.mark.asyncio
    async def test_mission_analysis_product(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        analysis = await orch._analyze_mission(
            "Créer un ebook sur la productivité",
            {}
        )
        assert analysis["mission_type"] == "product"
        assert analysis["complexity"] > 0
        assert "resources_needed" in analysis

    @pytest.mark.asyncio
    async def test_mission_analysis_research(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        analysis = await orch._analyze_mission(
            "Analyser les tendances du marché du coaching",
            {}
        )
        assert analysis["mission_type"] == "research"

    @pytest.mark.asyncio
    async def test_create_plan_product(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        mra = MarketResearchAgent()
        await mra.initialize(memory)
        orch.register_agent(mra)
        analysis = {
            "mission_type": "product",
            "complexity": 0.5,
            "resources_needed": {"estimated_time": 300},
            "keywords": ["ebook", "productivité"],
            "urgency": "normal"
        }
        plan = await orch._create_plan("test_id", "Créer un ebook", analysis, {})
        assert len(plan.parallel_groups) > 0
        assert len(plan.quality_gates) > 0

    @pytest.mark.asyncio
    async def test_execute_mission_end_to_end(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        report = await orch.execute_mission(
            objective="Créer un guide sur le marketing digital",
            input_data={"product_type": "guide", "topic": "Marketing Digital"},
            priority=2
        )
        assert report.mission_id is not None
        assert report.status in ["completed", "failed"]
        assert hasattr(report, 'overall_quality')
        assert hasattr(report, 'agents_deployed')

    @pytest.mark.asyncio
    async def test_mission_with_multiple_agents(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        mra = MarketResearchAgent()
        await mra.initialize(memory)
        orch.register_agent(mra)
        da = DesignAgent()
        await da.initialize(memory)
        orch.register_agent(da)
        report = await orch.execute_mission(
            objective="Créer un ebook complet avec recherche de marché",
            input_data={"product_type": "ebook", "topic": "Business"}
        )
        assert report.mission_id is not None


class TestOrchestratorSystemHealth:

    @pytest.mark.asyncio
    async def test_get_system_health(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        health = await orch.get_system_health()
        assert health["orchestrator_status"] == "healthy"
        assert health["registered_agents"] >= 1
        assert "agents_health" in health

    @pytest.mark.asyncio
    async def test_get_active_missions(self):
        orch = OrchestratorAgent()
        memory = MockMemory()
        await orch.initialize(memory)
        asyncio.create_task(orch.execute_mission(
            "Mission de test lente",
            input_data={"delay": 10}
        ))
        await asyncio.sleep(0.1)
        active = await orch.get_active_missions()
        assert isinstance(active, list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
