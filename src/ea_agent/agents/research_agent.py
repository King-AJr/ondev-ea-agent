"""Research specialist agent — owns all external web search tasks.

The supervisor calls this agent as a tool whenever the user's request
requires current information from the public web.
"""

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from ea_agent.core.llm import get_llm
from ea_agent.core.prompts import RESEARCH_PROMPT
from ea_agent.tools import RESEARCH_TOOLS


def _run(query: str) -> str:
    agent = create_react_agent(get_llm(), RESEARCH_TOOLS, prompt=RESEARCH_PROMPT)
    result = agent.invoke({"messages": [HumanMessage(content=query)]})
    return str(result["messages"][-1].content)


@tool
def research_agent(query: str) -> str:
    """Handle all external research and web search tasks.

    Use this for: company research, industry news, competitor updates,
    market information, and any question requiring current data from the web.

    Args:
        query: the research request, e.g.
               'What is the latest news about AI funding in Africa?'
               'Summarise recent developments at OpenAI.'
    """
    return _run(query)
