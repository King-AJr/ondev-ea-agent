"""Knowledge specialist agent — owns all internal knowledge base queries.

The supervisor calls this agent as a tool whenever the user's request
involves information stored in the internal Pinecone knowledge base.
"""

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from ea_agent.core.llm import get_llm
from ea_agent.core.prompts import KNOWLEDGE_PROMPT
from ea_agent.tools import KNOWLEDGE_TOOLS


def _run(query: str) -> str:
    agent = create_react_agent(get_llm(), KNOWLEDGE_TOOLS, prompt=KNOWLEDGE_PROMPT)
    result = agent.invoke({"messages": [HumanMessage(content=query)]})
    return str(result["messages"][-1].content)


@tool
def knowledge_agent(query: str) -> str:
    """Search the internal knowledge base for company-specific information.

    Use this for: company policies, executive preferences, internal processes,
    past decisions, meeting notes, key contacts, and any topic that was
    ingested into the knowledge base — NOT for public web information.

    Args:
        query: the knowledge request, e.g.
               'What is the CEO's preferred meeting length?'
               'What does our remote work policy say?'
    """
    return _run(query)
