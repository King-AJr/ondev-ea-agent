"""Memory inspection endpoints — debug only.

GET /memory/{thread_id}   — list all messages in a conversation thread
DELETE /memory/{thread_id} — clear a thread (start a fresh conversation)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ea_agent.core.memory import get_checkpointer

router = APIRouter(prefix="/memory", tags=["memory"])


class MessageRecord(BaseModel):
    role: str
    content: str


class ThreadHistory(BaseModel):
    thread_id: str
    message_count: int
    messages: list[MessageRecord]


@router.get("/{thread_id}", response_model=ThreadHistory)
def get_thread_history(thread_id: str) -> ThreadHistory:
    """Return all messages stored for a conversation thread.

    This endpoint is intended for debugging and development only — it lets
    you inspect exactly what the supervisor remembers for a given session.
    """
    checkpointer = get_checkpointer()
    config = {"configurable": {"thread_id": thread_id}}
    checkpoint_tuple = checkpointer.get_tuple(config)

    if checkpoint_tuple is None:
        raise HTTPException(status_code=404, detail=f"Thread '{thread_id}' not found")

    raw_messages = checkpoint_tuple.checkpoint.get("channel_values", {}).get("messages", [])
    messages = []
    for msg in raw_messages:
        role = msg.__class__.__name__.replace("Message", "").lower()
        content = msg.content if isinstance(msg.content, str) else str(msg.content)
        messages.append(MessageRecord(role=role, content=content))

    return ThreadHistory(
        thread_id=thread_id,
        message_count=len(messages),
        messages=messages,
    )


@router.delete("/{thread_id}", status_code=204)
def delete_thread(thread_id: str) -> None:
    """Delete all stored state for a conversation thread.

    Use this to start a fresh conversation under the same thread_id, or
    to remove sensitive conversation data.
    """
    checkpointer = get_checkpointer()
    config = {"configurable": {"thread_id": thread_id}}
    checkpoint_tuple = checkpointer.get_tuple(config)

    if checkpoint_tuple is None:
        raise HTTPException(status_code=404, detail=f"Thread '{thread_id}' not found")

    checkpointer.delete_thread(thread_id)
