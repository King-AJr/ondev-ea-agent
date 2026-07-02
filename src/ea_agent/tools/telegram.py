"""Telegram tool — used by the Briefing Agent (Module 7).

Sending a message to Telegram is GUARDRAIL-protected because it is an
external communication. Module 9 replaces the approval flag with a
LangGraph interrupt. The exception is when the user's own request explicitly
asks for delivery — see docs/architecture.md Section 5.
"""

import requests
from langchain_core.tools import tool

from ea_agent.core.config import get_settings


@tool
def send_telegram_message(message: str, approved: bool = False) -> str:
    """Send a message to the user's Telegram chat. GUARDRAIL: requires approval.

    When approved=False (default) returns a preview of the message without
    sending. Set approved=True when the user's own request explicitly asked
    for Telegram delivery (e.g. 'send my morning briefing to Telegram').
    Module 9 automates this gate with a LangGraph interrupt.

    Args:
        message: the text to send (supports Telegram Markdown).
        approved: must be True for the message to actually be sent.
    """
    if not approved:
        preview = message[:300] + ("..." if len(message) > 300 else "")
        return (
            f"APPROVAL_REQUIRED — Telegram message not sent.\n"
            f"Preview:\n{preview}\n\n"
            f"Please confirm you want this delivered to Telegram."
        )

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
