"""
Tests unitaires pour MarketingAgent.
"""
import pytest
import json

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from app.agents.marketing_agent import MarketingAgent
from app.agents.base_agent import AgentState, AgentResult


class MockLLMService:
    async def generate(self, prompt, system=None, temperature=None, max_tokens=None):
        class MockResponse:
            content = json.dumps({
                "headline": "Transformez votre productivité dès aujourd'hui",
                "subheadline": "La méthode simple et efficace",
                "body": "Notre solution a aidé des centaines de clients à atteindre leurs objectifs.",
                "cta": "Je commence maintenant",
                "urgency_elements": ["Offre limitée", "Places restreintes"]
            })
        return MockResponse()


@pytest.fixture
def mock_llm():
    return MockLLMService()


@pytest.fixture
def agent(mock_llm):
    return MarketingAgent(llm_service=mock_llm)


@pytest.fixture
def agent_no_llm():
    return MarketingAgent()


class TestMarketingAgent:

    def test_initialization(self, agent):
        assert agent.config.name == "MarketingAgent"
        assert agent.config.agent_type == "marketing"
        assert agent.state == AgentState.IDLE

    def test_campaign_types(self, agent):
        assert "email_sequence" in agent.CAMPAIGN_TYPES
        assert "sales_funnel" in agent.CAMPAIGN_TYPES

    def test_define_campaign_valid(self, agent):
        task_input = {"campaign_type": "sales_funnel", "goal": "leads", "product_name": "Ebook Pro"}
        brief = agent._define_campaign(task_input)
        assert brief["campaign_type"] == "sales_funnel"
        assert brief["goal"] == "leads"

    def test_define_campaign_invalid_defaults(self, agent):
        brief = agent._define_campaign({"campaign_type": "invalid", "goal": "invalid"})
        assert brief["campaign_type"] == "email_sequence"
        assert brief["goal"] == "sales"

    def test_fallback_copy(self, agent_no_llm):
        brief = agent_no_llm._define_campaign({"product_name": "Guide Marketing"})
        copy = agent_no_llm._fallback_copy(brief)
        assert "Guide Marketing" in copy["headline"]
        assert copy["cta"]
        assert copy["_fallback"] is True

    def test_build_funnel_has_four_stages(self, agent_no_llm):
        brief = agent_no_llm._define_campaign({"product_name": "Test"})
        copy = agent_no_llm._fallback_copy(brief)
        funnel = agent_no_llm._build_funnel(brief, copy)
        assert len(funnel["stages"]) == 4
        assert funnel["stages"][0]["stage"] == "awareness"

    def test_fallback_email_sequence(self, agent_no_llm):
        brief = agent_no_llm._define_campaign({"product_name": "Test Produit"})
        copy = agent_no_llm._fallback_copy(brief)
        emails = agent_no_llm._fallback_email_sequence(brief, copy)
        assert len(emails["emails"]) == 4
        assert all("subject" in e for e in emails["emails"])

    def test_validate_campaign_valid(self, agent_no_llm):
        copy = {"headline": "H", "cta": "C", "urgency_elements": ["u1"]}
        funnel = {"stages": [{"stage": "a"}, {"stage": "b"}, {"stage": "c"}]}
        emails = {"emails": [{"subject": "s1"}, {"subject": "s2"}, {"subject": "s3"}]}
        validation = agent_no_llm._validate_campaign(copy, funnel, emails)
        assert validation["valid"] is True
        assert validation["score"] > 0.7

    def test_validate_campaign_missing_headline(self, agent_no_llm):
        copy = {"cta": "C"}
        funnel = {"stages": []}
        emails = {"emails": []}
        validation = agent_no_llm._validate_campaign(copy, funnel, emails)
        assert "headline manquant" in validation["errors"]

    def test_generate_steps(self, agent):
        steps = agent._generate_steps({"campaign_type": "email_sequence"})
        assert len(steps) == 5

    @pytest.mark.asyncio
    async def test_run_success(self, agent):
        task_input = {"product_name": "Ebook Productivité", "campaign_type": "email_sequence"}
        plan = {"steps": agent._generate_steps(task_input)}
        result = await agent._run(plan, task_input)
        assert isinstance(result, AgentResult)
        assert result.success is True
        assert "copy" in result.data
        assert "email_sequence" in result.data

    @pytest.mark.asyncio
    async def test_create_campaign_convenience_method(self, agent_no_llm):
        result = await agent_no_llm.create_campaign(product_name="Formation Business", campaign_type="promotion")
        assert result.success is True
        assert result.data["brief"]["campaign_type"] == "promotion"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
