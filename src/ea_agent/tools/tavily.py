"""Tavily web search tool — used by the Research Agent (Module 7).

Web search is a read-only action and runs automatically with no approval gate.
"""

from langchain_core.tools import tool
from tavily import TavilyClient

from ea_agent.core.config import get_settings


def _tavily_client() -> TavilyClient:
    """Return a configured Tavily search client."""
    return TavilyClient(api_key=get_settings().tavily_api_key)


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web using Tavily and return a concise summary of findings.

    Use this for: company research, industry news, competitor updates,
    market information, and any question that needs current external data.

    Args:
        query: the search query, e.g. 'latest AI funding news Q3 2025'.
        max_results: number of results to include (default 5).
    """
    client = _tavily_client()
    response = client.search(
        query=query,
        search_depth="advanced",
        max_results=max_results,
        include_answer=True,
    )

    answer = response.get("answer", "")
    results = response.get("results", [])

    lines = []
    if answer:
        lines.append(f"Summary: {answer}\n")

    lines.append("Sources:")
    for r in results:
        lines.append(f"  • {r.get('title', 'Untitled')}")
        lines.append(f"    URL: {r.get('url', '')}")
        content = r.get("content", "")[:300]
        if content:
            lines.append(f"    {content}")

    return "\n".join(lines)
