"""Base system prompts for the supervisor and each specialist agent (Module 7).

Each agent's prompt lives in its own file. Import the constant you need,
e.g. `from ea_agent.core.prompts import SUPERVISOR_PROMPT`.
"""

from ea_agent.core.prompts.briefing import SYSTEM_PROMPT as BRIEFING_PROMPT
from ea_agent.core.prompts.calendar import SYSTEM_PROMPT as CALENDAR_PROMPT
from ea_agent.core.prompts.email import SYSTEM_PROMPT as EMAIL_PROMPT
from ea_agent.core.prompts.knowledge import SYSTEM_PROMPT as KNOWLEDGE_PROMPT
from ea_agent.core.prompts.research import SYSTEM_PROMPT as RESEARCH_PROMPT
from ea_agent.core.prompts.supervisor import SYSTEM_PROMPT as SUPERVISOR_PROMPT

__all__ = [
    "SUPERVISOR_PROMPT",
    "CALENDAR_PROMPT",
    "EMAIL_PROMPT",
    "RESEARCH_PROMPT",
    "KNOWLEDGE_PROMPT",
    "BRIEFING_PROMPT",
]
