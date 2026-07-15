"""
Tests unitaires pour SocialMediaManagerAgent.
"""
import pytest
import json

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from app.agents.social_media_manager import SocialMediaManagerAgent
from app.agents.base_agent import AgentState, AgentResult


class MockLLMService:
    async def generate(self, prompt, system=None, temperature=None, max_tokens=None):
        class MockResponse:
            content = json.dumps({
                "posts": [
                    {"platform": "instagram", "caption": "Découvrez nos astuces", "cta": "Commentez", "format": "post"},
                    {"platform": "instagram", "caption": "3 conseils du jour", "cta": "Enregistrez", "format": "post"},
                ]
            })
        return MockResponse()


@pytest.fixture
def mock_llm():
    return MockLLMService()


@pytest.fixture
def agent(mock_llm):
    return SocialMediaManagerAgent(llm_service=mock_llm)


@pytest.fixture
def agent_no_llm():
    return SocialMediaManagerAgent()


class TestSocialMediaManagerAgent:

    def test_initialization(self, agent):
        assert agent.config.name == "SocialMediaManagerAgent"
        assert agent.config.agent_type == "social_media"
        assert agent.state == AgentState.IDLE

    def test_platforms(self, agent):
        assert "instagram" in agent.PLATFORMS
        assert "tiktok" in agent.PLATFORMS

    def test_analyze_brief_valid(self, agent):
        task_input = {"platform": "tiktok", "content_type": "reel_script", "posting_frequency": "daily"}
        brief = agent._analyze_brief(task_input)
        assert brief["platform"] == "tiktok"
        assert brief["content_type"] == "reel_script"
        assert brief["posting_frequency"] == "daily"

    def test_analyze_brief_invalid_defaults(self, agent):
        brief = agent._analyze_brief({"platform": "invalid_platform", "content_type": "invalid_type"})
        assert brief["platform"] == "instagram"
        assert brief["content_type"] == "post"

    def test_generate_content_calendar(self, agent_no_llm):
        brief = agent_no_llm._analyze_brief({"platform": "instagram", "posting_frequency": "3x_week"})
        calendar = agent_no_llm._generate_content_calendar(brief)
        assert calendar["posts_per_week"] == 3
        assert len(calendar["slots"]) == 3

    def test_recommended_times_known_platform(self, agent_no_llm):
        times = agent_no_llm._recommended_times("instagram")
        assert len(times) >= 1

    def test_fallback_posts(self, agent_no_llm):
        brief = agent_no_llm._analyze_brief({"topic": "Marketing"})
        posts = agent_no_llm._fallback_posts(brief)
        assert len(posts["posts"]) == 3
        assert posts["_fallback"] is True

    def test_fallback_hashtags(self, agent_no_llm):
        brief = agent_no_llm._analyze_brief({"topic": "Productivite"})
        hashtags = agent_no_llm._fallback_hashtags(brief)
        assert len(hashtags["hashtags"]) >= 5
        assert "broad" in hashtags["hashtag_groups"]

    def test_validate_content_valid(self, agent_no_llm):
        posts = {"posts": [{"caption": "c1", "cta": "cta1"}, {"caption": "c2", "cta": "cta2"}]}
        hashtags = {"hashtags": ["#a", "#b", "#c", "#d", "#e"]}
        calendar = {"slots": [{"date": "2026-01-01"}]}
        validation = agent_no_llm._validate_content(posts, hashtags, calendar)
        assert validation["valid"] is True
        assert validation["score"] > 0.7

    def test_validate_content_no_posts(self, agent_no_llm):
        validation = agent_no_llm._validate_content({"posts": []}, {"hashtags": []}, {"slots": []})
        assert "aucune publication générée" in validation["errors"]

    def test_generate_steps(self, agent):
        steps = agent._generate_steps({"platform": "instagram"})
        assert len(steps) == 5

    @pytest.mark.asyncio
    async def test_run_success(self, agent):
        task_input = {"topic": "Productivité", "platform": "instagram"}
        plan = {"steps": agent._generate_steps(task_input)}
        result = await agent._run(plan, task_input)
        assert isinstance(result, AgentResult)
        assert result.success is True
        assert "posts" in result.data
        assert "hashtags" in result.data

    @pytest.mark.asyncio
    async def test_create_social_content_convenience_method(self, agent_no_llm):
        result = await agent_no_llm.create_social_content(topic="Business", platform="linkedin")
        assert result.success is True
        assert result.data["brief"]["platform"] == "linkedin"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
