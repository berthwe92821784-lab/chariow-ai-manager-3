"""
Tests unitaires pour SEOAgent.
"""
import pytest
import json

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from app.agents.seo_agent import SEOAgent
from app.agents.base_agent import AgentState, AgentResult


class MockLLMService:
    async def generate(self, prompt, system=None, temperature=None, max_tokens=None):
        class MockResponse:
            content = json.dumps({
                "primary_keywords": ["productivité", "gestion du temps", "efficacité"],
                "secondary_keywords": ["astuces productivité", "outils productivité", "méthode GTD"],
                "long_tail_keywords": ["comment être plus productif au travail"],
                "search_intent": "informationnel",
                "keyword_difficulty": "moyenne"
            })
        return MockResponse()


@pytest.fixture
def mock_llm():
    return MockLLMService()


@pytest.fixture
def agent(mock_llm):
    return SEOAgent(llm_service=mock_llm)


@pytest.fixture
def agent_no_llm():
    return SEOAgent()


class TestSEOAgent:

    def test_initialization(self, agent):
        assert agent.config.name == "SEOAgent"
        assert agent.config.agent_type == "seo"
        assert agent.state == AgentState.IDLE
        assert agent._llm_service is not None

    def test_task_types(self, agent):
        assert "keyword_optimization" in agent.TASK_TYPES
        assert "meta_tags" in agent.TASK_TYPES

    def test_analyze_brief_valid(self, agent):
        task_input = {"topic": "Productivité", "task_type": "meta_tags", "language": "fr"}
        brief = agent._analyze_brief(task_input)
        assert brief["task_type"] == "meta_tags"
        assert brief["topic"] == "Productivité"

    def test_analyze_brief_invalid_type_defaults(self, agent):
        brief = agent._analyze_brief({"task_type": "not_a_real_type"})
        assert brief["task_type"] == "keyword_optimization"

    def test_fallback_keywords(self, agent_no_llm):
        brief = agent_no_llm._analyze_brief({"topic": "Marketing Digital"})
        keywords = agent_no_llm._fallback_keywords(brief)
        assert len(keywords["primary_keywords"]) >= 1
        assert keywords["_fallback"] is True

    def test_fallback_meta_tags_length_limits(self, agent_no_llm):
        brief = agent_no_llm._analyze_brief({"title": "Guide Complet du Marketing Digital pour Entrepreneurs"})
        keywords = agent_no_llm._fallback_keywords(brief)
        meta = agent_no_llm._fallback_meta_tags(brief, keywords)
        assert len(meta["meta_title"]) <= 60
        assert len(meta["meta_description"]) <= 160

    def test_recommend_structure(self, agent_no_llm):
        brief = agent_no_llm._analyze_brief({"topic": "SEO"})
        keywords = agent_no_llm._fallback_keywords(brief)
        structure = agent_no_llm._recommend_structure(brief, keywords)
        assert structure["headings"][0]["level"] == "H1"
        assert len(structure["headings"]) >= 3

    def test_validate_seo_valid(self, agent_no_llm):
        keywords = {"primary_keywords": ["a", "b", "c"], "secondary_keywords": ["d", "e", "f", "g"]}
        meta = {"meta_title": "Titre court", "meta_description": "Une description courte et pertinente pour le SEO."}
        structure = {"headings": [{"level": "H1", "text": "x"}, {"level": "H2", "text": "y"}, {"level": "H2", "text": "z"}],
                     "internal_linking_suggestions": ["lien 1"]}
        validation = agent_no_llm._validate_seo(keywords, meta, structure)
        assert validation["valid"] is True
        assert validation["score"] > 0.7

    def test_validate_seo_meta_too_long(self, agent_no_llm):
        keywords = {"primary_keywords": [], "secondary_keywords": []}
        meta = {"meta_title": "T" * 100, "meta_description": "D" * 200}
        structure = {"headings": []}
        validation = agent_no_llm._validate_seo(keywords, meta, structure)
        assert "meta_title trop long (>60 caractères)" in validation["errors"]
        assert "meta_description trop longue (>160 caractères)" in validation["errors"]

    def test_generate_steps(self, agent):
        steps = agent._generate_steps({"task_type": "keyword_optimization"})
        assert len(steps) == 5
        assert steps[0]["step"] == "analyze_brief"

    @pytest.mark.asyncio
    async def test_run_success(self, agent):
        task_input = {"topic": "Productivité", "title": "Guide de productivité"}
        plan = {"steps": agent._generate_steps(task_input)}
        result = await agent._run(plan, task_input)
        assert isinstance(result, AgentResult)
        assert result.success is True
        assert "keywords" in result.data
        assert "meta_tags" in result.data

    @pytest.mark.asyncio
    async def test_optimize_convenience_method(self, agent_no_llm):
        result = await agent_no_llm.optimize(topic="Marketing", task_type="meta_tags")
        assert result.success is True
        assert result.data["brief"]["task_type"] == "meta_tags"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
