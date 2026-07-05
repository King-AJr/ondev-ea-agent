"""Tests for the Pinecone RAG pipeline (Module 6).

Split into two groups, following the same pattern as test_tools.py:

1. Unit tests (no credentials) — verify tool structure, that the knowledge
   tool is registered correctly, and that chunking logic works as expected.

2. Integration tests (real credentials) — actually ingest a small document
   into Pinecone, query it back, and verify relevant content is returned.
   Skipped automatically when PINECONE_API_KEY or OPENAI_API_KEY are absent.
"""

import pytest

from ea_agent.core.config import get_settings
from ea_agent.tools import ALL_TOOLS, KNOWLEDGE_TOOLS
from ea_agent.tools.knowledge import search_knowledge_base

settings = get_settings()

# ---------------------------------------------------------------------------
# Skip guards
# ---------------------------------------------------------------------------

has_pinecone = bool(settings.pinecone_api_key)
has_openai = bool(settings.openai_api_key)
has_rag = has_pinecone and has_openai

skip_rag = pytest.mark.skipif(
    not has_rag,
    reason="requires PINECONE_API_KEY and OPENAI_API_KEY in .env",
)

# ---------------------------------------------------------------------------
# Unit tests — no API calls
# ---------------------------------------------------------------------------


def test_knowledge_tool_is_registered() -> None:
    """search_knowledge_base appears in KNOWLEDGE_TOOLS and ALL_TOOLS."""
    assert search_knowledge_base in KNOWLEDGE_TOOLS
    assert search_knowledge_base in ALL_TOOLS


def test_knowledge_tool_has_name_and_description() -> None:
    """The @tool decorator exposes .name and a non-empty .description."""
    assert hasattr(search_knowledge_base, "name")
    assert hasattr(search_knowledge_base, "description")
    assert len(search_knowledge_base.description) > 0


def test_all_tools_count_includes_knowledge() -> None:
    """ALL_TOOLS now includes 11 tools (10 from Module 5 + 1 from Module 6)."""
    assert len(ALL_TOOLS) == 11


def test_chunking_logic() -> None:
    """RecursiveCharacterTextSplitter produces non-empty chunks under the size limit."""
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=512,
        chunk_overlap=64,
        separators=["\n\n", "\n", ". ", " "],
    )
    text = "This is a test document. " * 100
    chunks = splitter.split_text(text)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk) <= 512 + 64   # allow slight overlap overshoot


# ---------------------------------------------------------------------------
# Integration tests — real Pinecone + OpenAI calls
# ---------------------------------------------------------------------------


@skip_rag
def test_ingest_and_retrieve_round_trip() -> None:
    """Ingest a small test document and verify it can be retrieved by query.

    This test writes a vector to Pinecone and then reads it back. It is the
    acceptance criterion for Module 6: ingest → query → relevant result.
    """
    import time
    from pathlib import Path

    from ea_agent.rag.ingest import ingest
    from ea_agent.rag.retriever import retrieve

    # Use the sample doc that ships with the repo
    sample_path = str(Path(__file__).parent.parent / "docs" / "knowledge" / "company_overview.txt")

    count = ingest(sample_path)
    assert count > 0, "ingest() should return the number of vectors upserted"

    # Pinecone is eventually consistent — give it a moment to become queryable
    time.sleep(3)

    result = retrieve("What does 1808 Labs do?", top_k=3)
    assert isinstance(result, str)
    assert len(result) > 0
    assert "1808" in result or "AI" in result, (
        f"Expected relevant content about 1808 Labs, got: {result[:200]}"
    )


@skip_rag
def test_retrieve_no_match_returns_message() -> None:
    """A query with no relevant content returns a graceful 'not found' message."""
    from ea_agent.rag.retriever import retrieve

    result = retrieve("purple elephants dancing on the moon", top_k=3, min_score=0.99)
    assert "No relevant information" in result


@skip_rag
def test_knowledge_tool_invoke() -> None:
    """search_knowledge_base.invoke() works end-to-end through the @tool interface."""
    result = search_knowledge_base.invoke({
        "query": "executive preferences morning briefing",
        "top_k": 3,
    })
    assert isinstance(result, str)
    assert len(result) > 0
