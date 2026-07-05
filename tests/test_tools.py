"""Tests for the external tool integrations (Module 5).

Tests are split into two groups:

1. Unit tests (no credentials needed) — verify tool structure: that each tool
   is a proper LangChain tool with a name and description, and that approval-
   gated tools return an APPROVAL_REQUIRED message when called without approval.

2. Integration tests (real credentials needed) — actually call the external
   APIs. Each one is skipped automatically if the relevant credentials are
   not set in the environment or .env.
"""

import pytest

from ea_agent.core.config import get_settings
from ea_agent.tools import (
    ALL_TOOLS,
    BRIEFING_TOOLS,
    CALENDAR_TOOLS,
    EMAIL_TOOLS,
    KNOWLEDGE_TOOLS,
    RESEARCH_TOOLS,
)
from ea_agent.tools.calendar import create_event, get_todays_events
from ea_agent.tools.gmail import list_emails, send_email
from ea_agent.tools.tavily import web_search
from ea_agent.tools.telegram import send_telegram_message

settings = get_settings()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

has_google = bool(
    settings.google_client_id and settings.google_client_secret and settings.google_refresh_token
)
has_tavily = bool(settings.tavily_api_key)
has_telegram = bool(settings.telegram_bot_token and settings.telegram_chat_id)

skip_google = pytest.mark.skipif(not has_google, reason="requires Google credentials in .env")
skip_tavily = pytest.mark.skipif(not has_tavily, reason="requires TAVILY_API_KEY in .env")
skip_telegram = pytest.mark.skipif(not has_telegram, reason="requires Telegram credentials in .env")


# ---------------------------------------------------------------------------
# Unit tests — tool structure (no API calls)
# ---------------------------------------------------------------------------


def test_all_tools_are_registered() -> None:
    """ALL_TOOLS contains every tool from every specialist group."""
    assert len(ALL_TOOLS) == (
        len(CALENDAR_TOOLS) + len(EMAIL_TOOLS) + len(RESEARCH_TOOLS)
        + len(BRIEFING_TOOLS) + len(KNOWLEDGE_TOOLS)
    )


def test_every_tool_has_name_and_description() -> None:
    """Every @tool-decorated function exposes .name and .description for the LLM."""
    for tool_fn in ALL_TOOLS:
        assert hasattr(tool_fn, "name"), f"{tool_fn} missing .name"
        assert hasattr(tool_fn, "description"), f"{tool_fn} missing .description"
        assert len(tool_fn.description) > 0, f"{tool_fn.name} has empty description"


def test_send_email_requires_approval() -> None:
    """send_email returns APPROVAL_REQUIRED when approved=False (the default)."""
    result = send_email.invoke(
        {"to": "test@example.com", "subject": "Test", "body": "Hello", "approved": False}
    )
    assert "APPROVAL_REQUIRED" in result


def test_create_event_requires_approval() -> None:
    """create_event returns APPROVAL_REQUIRED when approved=False (the default)."""
    result = create_event.invoke(
        {
            "title": "Test Meeting",
            "start_time": "2025-07-15T09:00:00+00:00",
            "end_time": "2025-07-15T10:00:00+00:00",
            "approved": False,
        }
    )
    assert "APPROVAL_REQUIRED" in result


def test_send_telegram_requires_approval() -> None:
    """send_telegram_message returns APPROVAL_REQUIRED when approved=False."""
    result = send_telegram_message.invoke({"message": "Hello", "approved": False})
    assert "APPROVAL_REQUIRED" in result


# ---------------------------------------------------------------------------
# Integration tests — real API calls (skipped without credentials)
# ---------------------------------------------------------------------------


@skip_google
def test_list_emails_returns_results() -> None:
    """list_emails hits the real Gmail API and returns a non-empty string."""
    result = list_emails.invoke({"query": "is:inbox", "max_results": 3})
    assert isinstance(result, str)
    assert len(result) > 0


@skip_google
def test_get_todays_events_returns_results() -> None:
    """get_todays_events hits the real Calendar API and returns a schedule."""
    result = get_todays_events.invoke({})
    assert isinstance(result, str)
    assert len(result) > 0


@skip_tavily
def test_web_search_returns_results() -> None:
    """web_search hits the real Tavily API and returns sources."""
    result = web_search.invoke({"query": "latest AI news", "max_results": 3})
    assert isinstance(result, str)
    assert "Sources:" in result


@skip_telegram
def test_send_telegram_approved_delivers_message() -> None:
    """send_telegram_message with approved=True delivers a real Telegram message."""
    result = send_telegram_message.invoke(
        {"message": "EA Agent Module 5 test message ✅", "approved": True}
    )
    assert "successfully" in result.lower()
