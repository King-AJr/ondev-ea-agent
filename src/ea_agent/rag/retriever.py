"""RAG retrieval — embeds a query and returns the most relevant chunks
from the Pinecone knowledge base.

This module is the read side of the RAG pipeline. ingest.py writes vectors
in; retriever.py queries them back out. The Knowledge Agent (Module 7) wraps
retrieve() as its primary tool via tools/knowledge.py.
"""

from __future__ import annotations

from langchain_openai import OpenAIEmbeddings
from pinecone import Pinecone

from ea_agent.core.config import get_settings

EMBED_MODEL = "text-embedding-3-small"
DEFAULT_TOP_K = 5
DEFAULT_MIN_SCORE = 0.30   # cosine similarity threshold — drop weak matches


def retrieve(query: str, top_k: int = DEFAULT_TOP_K, min_score: float = DEFAULT_MIN_SCORE) -> str:
    """Embed the query and return the top-K matching chunks from Pinecone.

    Args:
        query:     Natural-language question or topic to search for.
        top_k:     Maximum number of chunks to return.
        min_score: Minimum cosine similarity score (0–1). Chunks below this
                   threshold are discarded as too weak a match.

    Returns:
        A formatted string of matching passages with their source file and
        similarity score, or a message if nothing relevant was found.
    """
    settings = get_settings()

    embedder = OpenAIEmbeddings(
        model=EMBED_MODEL,
        api_key=settings.openai_api_key,
    )
    query_vector = embedder.embed_query(query)

    pc = Pinecone(api_key=settings.pinecone_api_key)
    index = pc.Index(settings.pinecone_index_name)

    result = index.query(
        vector=query_vector,
        top_k=top_k,
        include_metadata=True,
    )

    matches = [m for m in result["matches"] if m["score"] >= min_score]

    if not matches:
        return "No relevant information found in the knowledge base for that query."

    lines = [f"Knowledge base results for: '{query}'\n"]
    for i, match in enumerate(matches, 1):
        meta = match["metadata"]
        score = match["score"]
        text = meta.get("text", "")
        source = meta.get("source", "unknown")
        lines.append(f"[{i}] (score: {score:.2f}) — {source}")
        lines.append(f"    {text}\n")

    return "\n".join(lines)
