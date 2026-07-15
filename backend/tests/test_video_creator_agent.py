"""
Tests unitaires pour VideoCreatorAgent.
"""
import pytest
import json

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from app.agents.video_creator_agent import VideoCreatorAgent
from app.agents.base_agent import AgentState, AgentResult


class MockLLMService:
    async def generate(self, prompt, system=None, temperature=None, max_tokens=None):
        class MockResponse:
            content = json.dumps({
                "hooks": [
                    {"text": "Arrêtez ce que vous faites !", "style": "curiosity"},
                    {"text": "3 erreurs à éviter absolument", "style": "listicle"},
                ]
            })
        return MockResponse()


@pytest.fixture
def mock_llm():
    return MockLLMService()


@pytest.fixture
def agent(mock_llm):
    return VideoCreatorAgent(llm_service=mock_llm)


@pytest.fixture
def agent_no_llm():
    return VideoCreatorAgent()


class TestVideoCreatorAgent:

    def test_initialization(self, agent):
        assert agent.config.name == "VideoCreatorAgent"
        assert agent.config.agent_type == "video_creator"
        assert agent.state == AgentState.IDLE

    def test_video_types(self, agent):
        assert "tiktok" in agent.VIDEO_TYPES
        assert "youtube_long" in agent.VIDEO_TYPES

    def test_analyze_brief_valid(self, agent):
        task_input = {"video_type": "tiktok", "topic": "Productivité"}
        brief = agent._analyze_brief(task_input)
        assert brief["video_type"] == "tiktok"
        assert brief["duration_seconds"] == agent.DEFAULT_DURATIONS["tiktok"]

    def test_analyze_brief_invalid_defaults(self, agent):
        brief = agent._analyze_brief({"video_type": "invalid_type"})
        assert brief["video_type"] == "youtube_short"

    def test_analyze_brief_custom_duration(self, agent):
        brief = agent._analyze_brief({"video_type": "tiktok", "duration_seconds": 15})
        assert brief["duration_seconds"] == 15

    def test_fallback_hooks(self, agent_no_llm):
        brief = agent_no_llm._analyze_brief({"topic": "Marketing"})
        hooks = agent_no_llm._fallback_hooks(brief)
        assert len(hooks["hooks"]) == 3
        assert hooks["_fallback"] is True

    def test_fallback_script_has_scenes(self, agent_no_llm):
        brief = agent_no_llm._analyze_brief({"topic": "Productivité", "video_type": "youtube_short"})
        hooks = agent_no_llm._fallback_hooks(brief)
        script = agent_no_llm._fallback_script(brief, hooks)
        assert len(script["scenes"]) == 4
        assert all(s.get("voiceover") for s in script["scenes"])
        assert script["cta"] == brief["cta"]

    def test_generate_captions_from_script(self, agent_no_llm):
        script = {"scenes": [
            {"voiceover": "Ceci est une phrase de test avec plusieurs mots"},
            {"voiceover": "Une deuxième phrase pour valider le minutage"},
        ]}
        captions = agent_no_llm._generate_captions(script)
        assert len(captions) == 2
        assert captions[0]["start"] == 0.0
        assert captions[1]["start"] == captions[0]["end"]

    def test_generate_captions_skips_empty_voiceover(self, agent_no_llm):
        script = {"scenes": [{"voiceover": ""}, {"voiceover": "Texte valide ici"}]}
        captions = agent_no_llm._generate_captions(script)
        assert len(captions) == 1

    def test_validate_script_valid(self, agent_no_llm):
        hooks = {"hooks": [{"text": "a"}, {"text": "b"}]}
        script = {"scenes": [{"voiceover": "a"}, {"voiceover": "b"}, {"voiceover": "c"}], "cta": "Go"}
        captions = [{"text": "a"}, {"text": "b"}]
        validation = agent_no_llm._validate_script(hooks, script, captions)
        assert validation["valid"] is True
        assert validation["score"] > 0.7

    def test_validate_script_no_hooks(self, agent_no_llm):
        validation = agent_no_llm._validate_script({"hooks": []}, {"scenes": []}, [])
        assert "aucun hook généré" in validation["errors"]
        assert "aucune scène générée" in validation["errors"]

    def test_generate_steps(self, agent):
        steps = agent._generate_steps({"video_type": "youtube_short"})
        assert len(steps) == 5

    @pytest.mark.asyncio
    async def test_run_success(self, agent):
        task_input = {"topic": "Productivité", "video_type": "youtube_short"}
        plan = {"steps": agent._generate_steps(task_input)}
        result = await agent._run(plan, task_input)
        assert isinstance(result, AgentResult)
        assert result.success is True
        assert "hooks" in result.data
        assert "script" in result.data
        assert "captions" in result.data

    @pytest.mark.asyncio
    async def test_create_video_script_convenience_method(self, agent_no_llm):
        result = await agent_no_llm.create_video_script(topic="Business", video_type="tiktok")
        assert result.success is True
        assert result.data["brief"]["video_type"] == "tiktok"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
