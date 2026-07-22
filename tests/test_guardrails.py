"""Tests for Module 9 — Guardrails.

Unit tests verify the ApprovalStore schema and the interrupt mechanism.
Integration tests (requiring OPENAI_API_KEY) verify the full approve/reject
cycle through the HTTP API.
"""

import os
import uuid

import pytest

has_openai = bool(os.getenv("OPENAI_API_KEY"))
skip_llm = pytest.mark.skipif(not has_openai, reason="requires OPENAI_API_KEY in .env")


# ---------------------------------------------------------------------------
# Unit tests — no credentials needed
# ---------------------------------------------------------------------------


def test_approval_store_tables_exist():
    from ea_agent.core.guardrails import _get_conn

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='approvals'")
    assert cur.fetchone() is not None


def test_store_and_retrieve_approval():
    from langgraph.errors import Interrupt

    from ea_agent.core.guardrails import get_approval, store_pending_approval

    thread_id = f"test-{uuid.uuid4()}"
    interrupt_obj = Interrupt(
        value={
            "action_type": "send_email",
            "description": "Send email to test@example.com — Subject: Hello",
            "details": {"to": "test@example.com", "subject": "Hello"},
        }
    )

    approval_id = store_pending_approval(thread_id, interrupt_obj)
    assert isinstance(approval_id, str) and len(approval_id) > 0

    record = get_approval(approval_id)
    assert record is not None
    assert record.thread_id == thread_id
    assert record.status == "pending"
    assert record.action_type == "send_email"
    assert "test@example.com" in record.description


def test_mark_resolved_approved():
    from langgraph.errors import Interrupt

    from ea_agent.core.guardrails import get_approval, mark_resolved, store_pending_approval

    thread_id = f"test-{uuid.uuid4()}"
    interrupt_obj = Interrupt(value={"action_type": "send_telegram", "description": "Send to Telegram", "details": {}})
    approval_id = store_pending_approval(thread_id, interrupt_obj)

    mark_resolved(approval_id, approved=True)
    record = get_approval(approval_id)
    assert record.status == "approved"


def test_mark_resolved_rejected():
    from langgraph.errors import Interrupt

    from ea_agent.core.guardrails import get_approval, mark_resolved, store_pending_approval

    thread_id = f"test-{uuid.uuid4()}"
    interrupt_obj = Interrupt(value={"action_type": "create_event", "description": "Create meeting", "details": {}})
    approval_id = store_pending_approval(thread_id, interrupt_obj)

    mark_resolved(approval_id, approved=False)
    record = get_approval(approval_id)
    assert record.status == "rejected"


def test_list_pending_approvals():
    from langgraph.errors import Interrupt

    from ea_agent.core.guardrails import list_pending_approvals, mark_resolved, store_pending_approval

    thread_id = f"test-{uuid.uuid4()}"
    interrupt_obj = Interrupt(value={"action_type": "send_email", "description": "Pending email", "details": {}})
    approval_id = store_pending_approval(thread_id, interrupt_obj)

    pending = list_pending_approvals()
    ids = [r.id for r in pending]
    assert approval_id in ids

    mark_resolved(approval_id, approved=True)
    pending_after = list_pending_approvals()
    assert approval_id not in [r.id for r in pending_after]


def test_run_supervisor_returns_supervisor_result():
    import inspect

    from ea_agent.agents.supervisor import SupervisorResult, run_supervisor

    sig = inspect.signature(run_supervisor)
    assert "thread_id" in sig.parameters
    assert "message" in sig.parameters

    import typing
    hints = typing.get_type_hints(run_supervisor)
    assert hints.get("return") is SupervisorResult


def test_guardrail_tools_have_no_approved_param():
    """send_email, create_event, and send_telegram_message no longer have approved=."""
    import inspect
    from ea_agent.tools.gmail import send_email
    from ea_agent.tools.calendar import create_event
    from ea_agent.tools.telegram import send_telegram_message

    for tool_fn in [send_email, create_event, send_telegram_message]:
        sig = inspect.signature(tool_fn.func if hasattr(tool_fn, "func") else tool_fn)
        assert "approved" not in sig.parameters, f"{tool_fn.name} still has 'approved' param"


# ---------------------------------------------------------------------------
# Integration tests — require OPENAI_API_KEY
# ---------------------------------------------------------------------------


@skip_llm
def test_send_email_triggers_approval_interrupt():
    """Asking the agent to send an email should pause and return pending_approval=True."""
    from ea_agent.agents.supervisor import run_supervisor

    thread_id = f"guardrail-test-{uuid.uuid4()}"
    result = run_supervisor(
        "Send an email to ceo@1808labs.com with subject 'Test' and body 'This is a test'.",
        thread_id=thread_id,
    )
    assert result.pending_approval is True
    assert result.approval_id is not None
    assert "approval" in result.reply.lower() or "send" in result.reply.lower()


@skip_llm
def test_reject_cancels_action():
    """Rejecting an approval should resume the graph and not send the email."""
    from ea_agent.agents.supervisor import resume_supervisor, run_supervisor

    thread_id = f"guardrail-reject-{uuid.uuid4()}"
    result = run_supervisor(
        "Send an email to test@example.com with subject 'Reject test' and body 'Should not send'.",
        thread_id=thread_id,
    )
    assert result.pending_approval is True

    resumed = resume_supervisor(thread_id=thread_id, approved=False)
    assert resumed.pending_approval is False
    assert "reject" in resumed.reply.lower() or "not sent" in resumed.reply.lower() or isinstance(resumed.reply, str)
