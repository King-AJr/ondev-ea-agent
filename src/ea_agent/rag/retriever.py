"""RAG retrieval — embeds a query via Pinecone Inference and returns the
most relevant chunks from the knowledge base.

Uses the same model and API key as ingest.py — no extra credentials needed.
"""

from __future__ import annotations

from pinecone import Pinecone

from ea_agent.core.config import get_settings

EMBED_MODEL = "multilingual-e5-large"
DEFAULT_TOP_K = 5
DEFAULT_MIN_SCORE = 0.30


def retrieve(query: str, top_k: int = DEFAULT_TOP_K, min_score: float = DEFAULT_MIN_SCORE) -> str:
    """Embed the query and return the top-K matching chunks from Pinecone.

    Args:
        query:     Natural-language question or topic to search for.
        top_k:     Maximum number of chunks to return.
        min_score: Minimum cosine similarity (0–1). Chunks below this are dropped.

    Returns:
        Formatted string of matching passages with source file and score,
        or a message if nothing relevant was found.
    """
    settings = get_settings()
    pc = Pinecone(api_key=settings.pinecone_api_key)

    query_embedding = pc.inference.embed(
        model=EMBED_MODEL,
        inputs=[query],
        parameters={"input_type": "query", "truncate": "END"},
    )

    index = pc.Index(settings.pinecone_index_name)
    result = index.query(
        vector=query_embedding[0]["values"],
        top_k=top_k,
        include_metadata=True,
    )

    matches = [m for m in result["matches"] if m["score"] >= min_score]

    if not matches:
        return "No relevant information found in the knowledge base for that query."

    lines = [f"Knowledge base results for: '{query}'\n"]
    for i, match in enumerate(matches, 1):
        meta = match["metadata"]
        lines.append(f"[{i}] (score: {match['score']:.2f}) — {meta.get('source', 'unknown')}")
        lines.append(f"    {meta.get('text', '')}\n")

    return "\n".join(lines)
