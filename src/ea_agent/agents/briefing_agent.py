"""Briefing specialist agent — formats and delivers the executive briefing.

The supervisor calls this agent as the final step when preparing a morning
briefing or any structured summary for the executive.
"""

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from ea_agent.core.llm import get_llm
from ea_agent.core.prompts import BRIEFING_PROMPT
from ea_agent.tools import BRIEFING_TOOLS


def _run(query: str) -> str:
    agent = create_react_agent(get_llm(), BRIEFING_TOOLS, prompt=BRIEFING_PROMPT)
    result = agent.invoke({"messages": [HumanMessage(content=query)]})
    return str(result["messages"][-1].content)


@tool
def briefing_agent(query: str) -> str:
    """Format gathered information into an executive briefing and optionally deliver it.

    Call this as the final step when the user asks for a morning briefing or
    structured summary. Pass in the content collected from the other agents.
    Formatting is automatic; sending via Telegram requires approval unless the
    user explicitly asked for it to be sent.

    Args:
        query: the briefing request with all gathered content, e.g.
               'Format and send this morning briefing: [calendar results]
               [email results] [news results]'
    """
    return _run(query)
