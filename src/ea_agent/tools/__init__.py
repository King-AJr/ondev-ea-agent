"""Tool registry — exports every tool so agents can import from one place.

Usage in Module 7:
    from ea_agent.tools import CALENDAR_TOOLS, EMAIL_TOOLS, ALL_TOOLS

Each specialist agent imports only the tools it owns (see docs/architecture.md
Section 4). The supervisor never imports tools directly — it uses the
specialist agents themselves as its tools.
"""

from ea_agent.tools.calendar import (
    create_event,
    find_free_slots,
    get_todays_events,
    get_upcoming_events,
)
from ea_agent.tools.gmail import (
    create_draft_reply,
    get_email,
    list_emails,
    send_email,
)
from ea_agent.tools.knowledge import search_knowledge_base
from ea_agent.tools.tavily import web_search
from ea_agent.tools.telegram import send_telegram_message

CALENDAR_TOOLS = [get_todays_events, get_upcoming_events, find_free_slots, create_event]
EMAIL_TOOLS = [list_emails, get_email, create_draft_reply, send_email]
RESEARCH_TOOLS = [web_search]
BRIEFING_TOOLS = [send_telegram_message]
KNOWLEDGE_TOOLS = [search_knowledge_base]

ALL_TOOLS = CALENDAR_TOOLS + EMAIL_TOOLS + RESEARCH_TOOLS + BRIEFING_TOOLS + KNOWLEDGE_TOOLS
