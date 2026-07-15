"""
Tests unitaires pour ProductCreatorAgent.
"""
import pytest
import asyncio
import json
from datetime import datetime

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from app.agents.product_creator import ProductCreatorAgent
from app.agents.base_agent import AgentConfig, AgentState, AgentResult


class MockLLMService:
    async def generate(self, prompt, system=None, temperature=None, max_tokens=None):
        class MockResponse:
            content = json.dumps({
                "name": "Guide Expert - Productivité Professionnelle",
                "description": "Un guide complet pour maîtriser la productivité",
                "key_benefits": ["Méthodes éprouvées", "Templates inclus", "Résultats immédiats"],
                "target_audience": "Professionnels et entrepreneurs",
                "pages": "45 pages"
            })
        return MockResponse()


class MockChariowService:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail
        self.created_payloads = []

    async def sync_products(self, db):
        return 1

    async def create_product(self, payload):
        self.created_payloads.append(payload)
        if self.should_fail:
            from app.services.chariow_api import ChariowAPIException
            raise ChariowAPIException("timeout Chariow", code="CHARIOW_API_ERROR")
        return {"id": "chariow_999", "status": "draft"}


@pytest.fixture
def mock_llm():
    return MockLLMService()


@pytest.fixture
def mock_chariow():
    return MockChariowService()


@pytest.fixture
def agent(mock_llm, mock_chariow):
    return ProductCreatorAgent(llm_service=mock_llm, chariow_service=mock_chariow)


class TestProductCreatorAgent:

    def test_initialization(self, agent):
        assert agent.config.name == "ProductCreatorAgent"
        assert agent.config.agent_type == "product_creator"
        assert agent.state == AgentState.IDLE
        assert agent._llm_service is not None
        assert agent._chariow_service is not None

    def test_supported_types(self, agent):
        assert "ebook" in agent.SUPPORTED_TYPES
        assert "guide" in agent.SUPPORTED_TYPES
        assert "template" in agent.SUPPORTED_TYPES
        assert len(agent.SUPPORTED_TYPES) == 15

    def test_analyze_requirements_valid(self, agent):
        task_input = {
            "topic": "Productivité",
            "product_type": "ebook",
            "target_audience": "Entrepreneurs",
            "language": "fr",
            "publish": True
        }
        req = agent._analyze_requirements(task_input)
        assert req["product_type"] == "ebook"
        assert req["topic"] == "Productivité"
        assert req["language"] == "fr"
        assert req["publish"] is True

    def test_analyze_requirements_invalid_type(self, agent):
        task_input = {"product_type": "invalid_type"}
        req = agent._analyze_requirements(task_input)
        assert req["product_type"] == "autre"

    def test_fallback_product_sheet(self, agent):
        requirements = {
            "topic": "Marketing Digital",
            "product_type": "guide",
            "language": "fr"
        }
        sheet = agent._fallback_product_sheet(requirements)
        assert "name" in sheet
        assert "Marketing Digital" in sheet["name"]
        assert sheet["product_type"] == "guide"
        assert sheet["base_price"] == 19.99
        assert sheet["_fallback"] is True

    def test_validate_product_valid(self, agent):
        product_sheet = {
            "name": "Guide Complet de Productivité",
            "slug": "guide-productivite",
            "description": "Un guide très détaillé pour améliorer votre productivité au quotidien...",
            "key_benefits": ["Gain de temps", "Moins de stress", "Meux focus"],
            "base_price": 29.99
        }
        marketing = {
            "key_arguments": ["Expert reconnu", "Méthodes testées", "Résultats garantis", "Support inclus"],
            "keywords": ["productivité", "efficacité", "focus"]
        }
        validation = agent._validate_product(product_sheet, marketing)
        assert validation["valid"] is True
        assert validation["score"] > 0.7

    def test_validate_product_invalid_price(self, agent):
        product_sheet = {
            "name": "Test",
            "slug": "test",
            "description": "Short",
            "base_price": 5000
        }
        marketing = {"key_arguments": [], "keywords": []}
        validation = agent._validate_product(product_sheet, marketing)
        assert validation["score"] < 0.5

    def test_prepare_chariow_payload(self, agent):
        product_sheet = {
            "name": "Super Guide",
            "slug": "super-guide",
            "description": "Un super guide",
            "base_price": 19.99,
            "currency": "EUR",
            "category": "business",
            "tags": ["productivité", "business"]
        }
        marketing = {}
        payload = agent._prepare_chariow_payload(product_sheet, marketing)
        assert payload["name"] == "Super Guide"
        assert payload["product_type"] == "digital"
        assert payload["status"] == "draft"
        assert payload["ai_generated"] is True
        assert "sku" in payload

    def test_generate_steps(self, agent):
        task_input = {"product_type": "ebook", "publish": True}
        steps = agent._generate_steps(task_input)
        assert len(steps) == 6
        assert any(s["step"] == "publish_to_chariow" for s in steps)

        task_input_no_publish = {"product_type": "guide", "publish": False}
        steps_no_publish = agent._generate_steps(task_input_no_publish)
        assert len(steps_no_publish) == 5

    @pytest.mark.asyncio
    async def test_run_success(self, agent):
        task_input = {
            "topic": "Productivité",
            "product_type": "ebook",
            "publish": False
        }
        plan = agent._generate_steps(task_input)
        result = await agent._run({"steps": plan}, task_input)
        assert isinstance(result, AgentResult)
        assert result.success is True
        assert result.data is not None
        assert "product_sheet" in result.data
        assert "marketing_content" in result.data

    @pytest.mark.asyncio
    async def test_create_product_method(self, agent):
        result = await agent.create_product(
            topic="Marketing Digital",
            product_type="guide",
            publish=False
        )
        assert result.success is True
        assert result.data["product_sheet"]["product_type"] == "guide"

    def test_prepare_chariow_payload_stock_infinite(self, agent):
        product_sheet = {
            "name": "Super Guide", "slug": "super-guide", "description": "Un super guide",
            "base_price": 19.99, "currency": "EUR", "category": "business", "tags": []
        }
        payload = agent._prepare_chariow_payload(product_sheet, {})
        assert payload["stock_quantity"] == -1

    @pytest.mark.asyncio
    async def test_publish_to_chariow_calls_create_product(self, agent, mock_chariow):
        payload = {"name": "Test", "slug": "test-slug"}
        result = await agent._publish_to_chariow(payload)
        assert result["simulated"] is False
        assert result["product_id"] == "chariow_999"
        assert mock_chariow.created_payloads == [payload]

    @pytest.mark.asyncio
    async def test_publish_to_chariow_handles_api_failure(self, mock_llm):
        failing_chariow = MockChariowService(should_fail=True)
        agent = ProductCreatorAgent(llm_service=mock_llm, chariow_service=failing_chariow)
        payload = {"name": "Test", "slug": "test-slug"}
        result = await agent._publish_to_chariow(payload)
        assert result["success"] is False
        assert "timeout Chariow" in result["error"]

    @pytest.mark.asyncio
    async def test_publish_to_chariow_without_service_stays_simulated(self, mock_llm):
        agent = ProductCreatorAgent(llm_service=mock_llm, chariow_service=None)
        payload = {"name": "Test", "slug": "test-slug"}
        result = await agent._publish_to_chariow(payload)
        assert result["simulated"] is True

    @pytest.mark.asyncio
    async def test_run_with_publish_true_actually_publishes(self, agent, mock_chariow):
        task_input = {"topic": "Productivité", "product_type": "ebook", "publish": True}
        plan = agent._generate_steps(task_input)
        result = await agent._run({"steps": plan}, task_input)
        assert result.success is True
        assert result.data["publish_result"]["simulated"] is False
        assert len(mock_chariow.created_payloads) == 1

    def test_default_categories(self, agent):
        assert "business" in agent.DEFAULT_CATEGORIES
        assert "marketing" in agent.DEFAULT_CATEGORIES
        assert len(agent.DEFAULT_CATEGORIES) == 10


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
