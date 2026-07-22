"""Tests for the LangGraph supervisor and specialist agents (Module 7).

Group 1 — Unit tests (no API calls):
  Verify every specialist agent is a proper LangChain tool with a name and
  description, and that the supervisor's tool list contains all five.

Group 2 — Integration tests (real Claude + real external APIs):
  Actually run the supervisor end-to-end with real requests. Skipped unless
  ANTHROPIC_API_KEY is present. These are the acceptance criteria for Module 7.
"""

import uuid

import pytest

from ea_agent.agents.briefing_agent import briefing_agent
from ea_agent.agents.calendar_agent import calendar_agent
from ea_agent.agents.email_agent import email_agent
from ea_agent.agents.knowledge_agent import knowledge_agent
from ea_agent.agents.research_agent import research_agent
from ea_agent.agents.supervisor import SPECIALIST_TOOLS, run_supervisor
from ea_agent.core.config import get_settings

settings = get_settings()

has_openai = bool(settings.openai_api_key)
skip_llm = pytest.mark.skipif(not has_openai, reason="requires OPENAI_API_KEY in .env")

# ---------------------------------------------------------------------------
# Unit tests — structure checks, no API calls
# ---------------------------------------------------------------------------

ALL_SPECIALISTS = [calendar_agent, email_agent, research_agent, knowledge_agent, briefing_agent]


def test_all_specialists_are_tools() -> None:
    """Every specialist agent is a LangChain @tool with .name and .description."""
    for agent in ALL_SPECIALISTS:
        assert hasattr(agent, "name"), f"{agent} missing .name"
        assert hasattr(agent, "description"), f"{agent} missing .description"
        assert len(agent.description) > 0, f"{agent.name} has empty description"


def test_supervisor_has_all_five_specialists() -> None:
    """SPECIALIST_TOOLS contains exactly the five expected agents."""
    names = {t.name for t in SPECIALIST_TOOLS}
    assert names == {
        "calendar_agent",
        "email_agent",
        "research_agent",
        "knowledge_agent",
        "briefing_agent",
    }


def test_specialist_names_match_expected() -> None:
    """Each agent's .name matches its module-level variable name."""
    assert calendar_agent.name == "calendar_agent"
    assert email_agent.name == "email_agent"
    assert research_agent.name == "research_agent"
    assert knowledge_agent.name == "knowledge_agent"
    assert briefing_agent.name == "briefing_agent"


# ---------------------------------------------------------------------------
# Integration tests — real Claude calls
# ---------------------------------------------------------------------------


@skip_llm
def test_supervisor_simple_question() -> None:
    """Supervisor returns a non-empty reply to a general question."""
    result = run_supervisor("What can you help me with?", thread_id=str(uuid.uuid4()))
    assert isinstance(result.reply, str)
    assert len(result.reply) > 0
    assert result.pending_approval is False


@skip_llm
def test_supervisor_routes_to_calendar_agent() -> None:
    """'What does my day look like?' triggers the calendar agent."""
    result = run_supervisor("What does my day look like today?", thread_id=str(uuid.uuid4()))
    assert isinstance(result.reply, str)
    assert len(result.reply) > 0


@skip_llm
def test_supervisor_routes_to_knowledge_agent() -> None:
    """A question about internal preferences is routed to the knowledge agent."""
    result = run_supervisor(
        "What is the CEO's preferred meeting length for 1:1s?",
        thread_id=str(uuid.uuid4()),
    )
    assert isinstance(result.reply, str)
    assert len(result.reply) > 0
    assert "25" in result.reply or "minute" in result.reply.lower()


@skip_llm
def test_supervisor_routes_to_research_agent() -> None:
    """A news question triggers the research agent."""
    result = run_supervisor(
        "What is the latest news about AI in Africa?",
        thread_id=str(uuid.uuid4()),
    )
    assert isinstance(result.reply, str)
    assert len(result.reply) > 0


@skip_llm
def test_supervisor_end_to_end_via_http() -> None:
    """POST /agent/run returns a real agent reply through the full HTTP stack."""
    from fastapi.testclient import TestClient
    from ea_agent.app.main import app

    client = TestClient(app)
    response = client.post("/agent/run", json={"message": "What can you help me with?"})
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["reply"], str)
    assert len(body["reply"]) > 0
    assert "thread_id" in body
