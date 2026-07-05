"""Knowledge base retrieval tool — used by the Knowledge Agent (Module 7).

Querying the knowledge base is a read-only action and runs automatically
with no approval gate. The tool wraps rag/retriever.py as a LangChain @tool
so the agent can call it the same way it calls every other tool.
"""

from langchain_core.tools import tool

from ea_agent.rag.retriever import retrieve


@tool
def search_knowledge_base(query: str, top_k: int = 5) -> str:
    """Search the internal knowledge base for information relevant to a query.

    Use this for questions about company policies, internal processes,
    executive preferences, past decisions, meeting notes, or any topic that
    was ingested into the knowledge base.

    Args:
        query:  Natural-language question or topic, e.g.
                'What is our remote work policy?'
                'Who are the key contacts at Acme Corp?'
        top_k:  Maximum number of passages to return (default 5).
    """
    return retrieve(query=query, top_k=top_k)
