"""Tests for Module 8 — Memory & State.

Unit tests verify the checkpointer is set up correctly and that the
supervisor signature accepts thread_id. Integration tests (requiring real
credentials) verify that a second message in the same thread has access to
context from the first.
"""

import os
import uuid

import pytest

has_openai = bool(os.getenv("OPENAI_API_KEY"))
skip_llm = pytest.mark.skipif(not has_openai, reason="requires OPENAI_API_KEY in .env")


# ---------------------------------------------------------------------------
# Unit tests — no credentials needed
# ---------------------------------------------------------------------------


def test_checkpointer_is_created():
    from ea_agent.core.memory import get_checkpointer

    saver = get_checkpointer()
    assert saver is not None


def test_checkpointer_is_singleton():
    from ea_agent.core.memory import get_checkpointer

    assert get_checkpointer() is get_checkpointer()


def test_run_supervisor_accepts_thread_id():
    import inspect

    from ea_agent.agents.supervisor import run_supervisor

    sig = inspect.signature(run_supervisor)
    assert "thread_id" in sig.parameters


def test_checkpointer_tables_exist():
    import sqlite3

    from ea_agent.core.memory import _DB_PATH, get_checkpointer

    get_checkpointer()
    conn = sqlite3.connect(str(_DB_PATH))
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = {row[0] for row in cur.fetchall()}
    conn.close()
    assert "checkpoints" in tables
    assert "writes" in tables


# ---------------------------------------------------------------------------
# Integration tests — require ANTHROPIC_API_KEY
# ---------------------------------------------------------------------------


@skip_llm
def test_memory_persists_across_turns():
    """Second message in the same thread should reference first turn's topic."""
    from ea_agent.agents.supervisor import run_supervisor

    thread_id = f"test-{uuid.uuid4()}"

    # First turn: establish a fact
    reply1 = run_supervisor("My name is TestUser and I prefer morning meetings.", thread_id=thread_id)
    assert isinstance(reply1, str)
    assert len(reply1) > 0

    # Second turn: ask about the fact — agent should recall without being told
    reply2 = run_supervisor("What is my name?", thread_id=thread_id)
    assert "TestUser" in reply2 or "testuser" in reply2.lower()


@skip_llm
def test_different_threads_are_isolated():
    """Two different thread_ids must not share memory."""
    from ea_agent.agents.supervisor import run_supervisor

    thread_a = f"test-a-{uuid.uuid4()}"
    thread_b = f"test-b-{uuid.uuid4()}"

    run_supervisor("My secret code is ALPHA123.", thread_id=thread_a)
    reply = run_supervisor("What secret code did I give you?", thread_id=thread_b)

    assert "ALPHA123" not in reply
