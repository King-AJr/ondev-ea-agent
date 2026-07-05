"""Email specialist agent — owns all inbox and communication tasks.

The supervisor calls this agent as a tool whenever the user's request
involves reading, summarising, drafting, or sending emails.
"""

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from ea_agent.core.llm import get_llm
from ea_agent.core.prompts import EMAIL_PROMPT
from ea_agent.tools import EMAIL_TOOLS


def _run(query: str) -> str:
    agent = create_react_agent(get_llm(), EMAIL_TOOLS, prompt=EMAIL_PROMPT)
    result = agent.invoke({"messages": [HumanMessage(content=query)]})
    return str(result["messages"][-1].content)


@tool
def email_agent(query: str) -> str:
    """Handle all email and communication tasks.

    Use this for: checking unread or priority emails, summarising the inbox,
    drafting replies, and sending emails (approval required to actually send).

    Args:
        query: the email-related request, e.g.
               'What important emails came in overnight?'
               'Draft a reply to the latest message from the investor.'
    """
    return _run(query)
