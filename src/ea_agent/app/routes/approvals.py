"""Approval management endpoints (Module 9 — Guardrails).

GET  /approvals            — list all pending approvals
GET  /approvals/{id}       — inspect a single approval
POST /approvals/{id}/approve — approve an action and resume the graph
POST /approvals/{id}/reject  — reject an action and resume (cancelled)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ea_agent.agents.supervisor import resume_supervisor
from ea_agent.core.guardrails import get_approval, list_pending_approvals, mark_resolved

router = APIRouter(prefix="/approvals", tags=["approvals"])


class ApprovalItem(BaseModel):
    id: str
    thread_id: str
    status: str
    action_type: str
    description: str
    details: dict
    created_at: str


class ResumeResponse(BaseModel):
    approval_id: str
    status: str
    reply: str
    pending_approval: bool = False
    next_approval_id: str | None = None


@router.get("", response_model=list[ApprovalItem])
def list_approvals() -> list[ApprovalItem]:
    """Return all pending approvals waiting for a human decision."""
    records = list_pending_approvals()
    return [
        ApprovalItem(
            id=r.id,
            thread_id=r.thread_id,
            status=r.status,
            action_type=r.action_type,
            description=r.description,
            details=r.details,
            created_at=r.created_at,
        )
        for r in records
    ]


@router.get("/{approval_id}", response_model=ApprovalItem)
def get_approval_detail(approval_id: str) -> ApprovalItem:
    """Inspect a single approval record (pending, approved, or rejected)."""
    record = get_approval(approval_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Approval '{approval_id}' not found")
    return ApprovalItem(
        id=record.id,
        thread_id=record.thread_id,
        status=record.status,
        action_type=record.action_type,
        description=record.description,
        details=record.details,
        created_at=record.created_at,
    )


@router.post("/{approval_id}/approve", response_model=ResumeResponse)
def approve_action(approval_id: str) -> ResumeResponse:
    """Approve the pending action and resume the paused agent graph.

    The supervisor graph resumes from the interrupt point, the tool executes
    the approved action (e.g. sends the email), and the agent produces its
    final reply.
    """
    record = get_approval(approval_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Approval '{approval_id}' not found")
    if record.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval is already '{record.status}'")

    mark_resolved(approval_id, approved=True)
    result = resume_supervisor(thread_id=record.thread_id, approved=True)

    return ResumeResponse(
        approval_id=approval_id,
        status="approved",
        reply=result.reply,
        pending_approval=result.pending_approval,
        next_approval_id=result.approval_id,
    )


@router.post("/{approval_id}/reject", response_model=ResumeResponse)
def reject_action(approval_id: str) -> ResumeResponse:
    """Reject the pending action and resume the paused agent graph.

    The supervisor graph resumes from the interrupt point, the tool returns a
    cancellation message, and the agent informs the user the action was not
    taken.
    """
    record = get_approval(approval_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Approval '{approval_id}' not found")
    if record.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval is already '{record.status}'")

    mark_resolved(approval_id, approved=False)
    result = resume_supervisor(thread_id=record.thread_id, approved=False)

    return ResumeResponse(
        approval_id=approval_id,
        status="rejected",
        reply=result.reply,
        pending_approval=result.pending_approval,
        next_approval_id=result.approval_id,
    )
