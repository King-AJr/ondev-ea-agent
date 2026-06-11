"""Tests for the LLM factory and prompt templates (Module 4).

`test_get_llm_*` are unit tests: they construct a `ChatAnthropic` instance via
`get_llm()` and check it is configured correctly, without making any network
calls.

`test_llm_smoke_*` is the Module 4 "Done when" check: it builds a tiny
LangGraph graph with one node that calls the LLM and asserts a real response
comes back from Claude. It's skipped automatically if `ANTHROPIC_API_KEY` is
not set (in the environment or `.env`), since it requires real network access
and a billable API call.
"""

import pytest
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph

from ea_agent.core.config import get_settings
from ea_agent.core.llm import get_llm
from ea_agent.core.prompts import (
    BRIEFING_PROMPT,
    CALENDAR_PROMPT,
    EMAIL_PROMPT,
    KNOWLEDGE_PROMPT,
    RESEARCH_PROMPT,
    SUPERVISOR_PROMPT,
)


def test_get_llm_returns_chat_anthropic() -> None:
    """get_llm() returns a ChatAnthropic instance using the configured model."""
    llm = get_llm()
    assert isinstance(llm, ChatAnthropic)
    assert llm.model == get_settings().anthropic_model


def test_get_llm_applies_overrides() -> None:
    """Keyword overrides passed to get_llm() take precedence over Settings."""
    llm = get_llm(model="claude-haiku-4-5", temperature=0.7)
    assert llm.model == "claude-haiku-4-5"
    assert llm.temperature == 0.7


@pytest.mark.parametrize(
    "prompt",
    [
        SUPERVISOR_PROMPT,
        CALENDAR_PROMPT,
        EMAIL_PROMPT,
        RESEARCH_PROMPT,
        KNOWLEDGE_PROMPT,
        BRIEFING_PROMPT,
    ],
)
def test_agent_prompts_are_non_empty(prompt: str) -> None:
    """Every agent's base system prompt is a non-empty string."""
    assert isinstance(prompt, str)
    assert len(prompt.strip()) > 0


@pytest.mark.skipif(
    not get_settings().anthropic_api_key, reason="requires a real ANTHROPIC_API_KEY"
)
def test_llm_smoke_via_langgraph_node() -> None:
    """A LangGraph node using get_llm() returns a real Claude response."""

    def call_model(state: MessagesState) -> dict:
        response = get_llm().invoke(state["messages"])
        return {"messages": [response]}

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_edge(START, "model")
    graph.add_edge("model", END)
    app = graph.compile()

    result = app.invoke({"messages": [HumanMessage(content="Reply with the single word: pong")]})

    reply = result["messages"][-1].content
    assert isinstance(reply, str)
    assert len(reply) > 0
