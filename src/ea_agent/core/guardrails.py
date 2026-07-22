"""Approval store for human-in-the-loop guardrails (Module 9).

When a tool calls interrupt() the graph pauses and the interrupt value is
stored here so the user can review and approve/reject the action.

Resuming is done by calling the supervisor graph with Command(resume=...) on
the original thread_id — LangGraph replays from the checkpoint and the tool
receives the user's decision.
"""

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from langgraph.errors import Interrupt

_DB_PATH = Path("data/memory.db")


@dataclass
class ApprovalRecord:
    id: str
    thread_id: str
    status: str  # pending | approved | rejected
    action_type: str
    description: str
    details: dict
    created_at: str


@lru_cache(maxsize=1)
def _get_conn() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS approvals (
            id           TEXT PRIMARY KEY,
            thread_id    TEXT NOT NULL,
            status       TEXT NOT NULL DEFAULT 'pending',
            action_type  TEXT NOT NULL,
            description  TEXT NOT NULL,
            details_json TEXT NOT NULL,
            created_at   TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def store_pending_approval(thread_id: str, interrupt_obj: Interrupt) -> str:
    """Persist an interrupt as a pending approval and return its approval_id."""
    value = interrupt_obj.value if isinstance(interrupt_obj.value, dict) else {"raw": str(interrupt_obj.value)}
    approval_id = str(uuid.uuid4())
    conn = _get_conn()
    conn.execute(
        "INSERT INTO approvals (id, thread_id, status, action_type, description, details_json, created_at) VALUES (?,?,?,?,?,?,?)",
        (
            approval_id,
            thread_id,
            "pending",
            value.get("action_type", "unknown"),
            value.get("description", str(value)),
            json.dumps(value.get("details", value)),
            datetime.now(UTC).isoformat(),
        ),
    )
    conn.commit()
    return approval_id


def get_approval(approval_id: str) -> ApprovalRecord | None:
    """Fetch a single approval record by its ID."""
    conn = _get_conn()
    row = conn.execute(
        "SELECT id, thread_id, status, action_type, description, details_json, created_at FROM approvals WHERE id = ?",
        (approval_id,),
    ).fetchone()
    if row is None:
        return None
    return ApprovalRecord(
        id=row[0],
        thread_id=row[1],
        status=row[2],
        action_type=row[3],
        description=row[4],
        details=json.loads(row[5]),
        created_at=row[6],
    )


def list_pending_approvals() -> list[ApprovalRecord]:
    """Return all approvals with status='pending'."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT id, thread_id, status, action_type, description, details_json, created_at FROM approvals WHERE status = 'pending' ORDER BY created_at DESC",
    ).fetchall()
    return [
        ApprovalRecord(
            id=r[0], thread_id=r[1], status=r[2],
            action_type=r[3], description=r[4],
            details=json.loads(r[5]), created_at=r[6],
        )
        for r in rows
    ]


def mark_resolved(approval_id: str, approved: bool) -> None:
    """Update an approval record to approved or rejected."""
    status = "approved" if approved else "rejected"
    conn = _get_conn()
    conn.execute("UPDATE approvals SET status = ? WHERE id = ?", (status, approval_id))
    conn.commit()
