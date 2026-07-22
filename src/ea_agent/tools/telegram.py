"""Telegram tool — used by the Briefing Agent (Module 7/9).

Sending a message to Telegram is GUARDRAIL-protected via LangGraph interrupt()
(Module 9): the graph pauses until the user approves the delivery via
POST /approvals/{id}/approve.
"""

import requests
from langchain_core.tools import tool
from langgraph.types import interrupt

from ea_agent.core.config import get_settings


@tool
def send_telegram_message(message: str) -> str:
    """Send a message to the user's Telegram chat. GUARDRAIL: pauses for approval.

    The graph pauses here and resumes only after the user approves via
    POST /approvals/{id}/approve. Rejection cancels the delivery.

    Args:
        message: the text to send (supports Telegram Markdown).
    """
    preview = message[:300] + ("..." if len(message) > 300 else "")
    decision = interrupt({
        "action_type": "send_telegram",
        "description": "Send message to Telegram",
        "details": {"preview": preview},
    })

    if not decision.get("approved"):
        return "Telegram message not sent — action was rejected by the user."

    settings = get_settings()
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    payload = {
        "chat_id": settings.telegram_chat_id,
        "text": message,
        "parse_mode": "Markdown",
    }
    response = requests.post(url, json=payload, timeout=10)
    response.raise_for_status()

    return "Message delivered to Telegram successfully."
