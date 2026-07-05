"""RAG ingestion pipeline — loads documents, chunks them, embeds them, and
upserts into Pinecone.

Run this script once (or whenever source documents change) to populate the
knowledge base. The Knowledge Agent queries that index at runtime.

Usage:
    python -m ea_agent.rag.ingest --source docs/knowledge/
    python -m ea_agent.rag.ingest --file docs/knowledge/company_overview.txt
"""

from __future__ import annotations

import argparse
import hashlib
import time
from pathlib import Path

from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pinecone import Pinecone, ServerlessSpec

from ea_agent.core.config import get_settings

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CHUNK_SIZE = 512          # characters per chunk
CHUNK_OVERLAP = 64        # overlap so context isn't lost at boundaries
EMBED_MODEL = "text-embedding-3-small"   # 1536-dim, cheap, fast
EMBED_DIMENSIONS = 1536
UPSERT_BATCH = 100        # Pinecone recommends ≤100 vectors per upsert call


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pinecone_index():
    """Return an authenticated Pinecone Index, creating it if it doesn't exist."""
    settings = get_settings()
    pc = Pinecone(api_key=settings.pinecone_api_key)
    index_name = settings.pinecone_index_name

    existing = [i["name"] for i in pc.list_indexes()]
    if index_name not in existing:
        print(f"Creating Pinecone index '{index_name}'...")
        pc.create_index(
            name=index_name,
            dimension=EMBED_DIMENSIONS,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
        # Wait for the index to be ready
        while not pc.describe_index(index_name).status["ready"]:
            time.sleep(1)
        print("Index ready.")

    return pc.Index(index_name)


def _doc_id(source: str, chunk_index: int) -> str:
    """Stable, deterministic vector ID from source path + chunk position."""
    key = f"{source}::{chunk_index}"
    return hashlib.md5(key.encode()).hexdigest()


def _load_text_files(path: Path) -> list[tuple[str, str]]:
    """Return (content, source_path) pairs from .txt and .md files under path."""
    if path.is_file():
        files = [path]
    else:
        files = list(path.rglob("*.txt")) + list(path.rglob("*.md"))

    docs = []
    for f in sorted(files):
        text = f.read_text(encoding="utf-8").strip()
        if text:
            docs.append((text, str(f)))
    return docs


# ---------------------------------------------------------------------------
# Main ingestion function
# ---------------------------------------------------------------------------

def ingest(source_path: str) -> int:
    """Ingest all documents under source_path into Pinecone.

    Returns the total number of chunks upserted.
    """
    settings = get_settings()
    path = Path(source_path)

    if not path.exists():
        raise FileNotFoundError(f"Source path does not exist: {path}")

    print(f"Loading documents from: {path}")
    raw_docs = _load_text_files(path)
    if not raw_docs:
        print("No .txt or .md files found.")
        return 0

    print(f"Loaded {len(raw_docs)} document(s). Chunking...")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " "],
    )

    chunks: list[tuple[str, str, int]] = []  # (text, source, chunk_index)
    for content, source in raw_docs:
        parts = splitter.split_text(content)
        for i, part in enumerate(parts):
            chunks.append((part, source, i))

    print(f"Created {len(chunks)} chunk(s). Embedding with {EMBED_MODEL}...")
    embedder = OpenAIEmbeddings(
        model=EMBED_MODEL,
        api_key=settings.openai_api_key,
    )

    texts = [c[0] for c in chunks]
    vectors = embedder.embed_documents(texts)

    print("Upserting to Pinecone...")
    index = _pinecone_index()

    # Build records and upsert in batches
    records = []
    for (text, source, chunk_idx), vector in zip(chunks, vectors):
        records.append({
            "id": _doc_id(source, chunk_idx),
            "values": vector,
            "metadata": {
                "text": text,
                "source": source,
                "chunk_index": chunk_idx,
            },
        })

    total = 0
    for i in range(0, len(records), UPSERT_BATCH):
        batch = records[i : i + UPSERT_BATCH]
        index.upsert(vectors=batch)
        total += len(batch)
        print(f"  Upserted {total}/{len(records)} vectors...")

    print(f"Done. {total} vectors in index '{settings.pinecone_index_name}'.")
    return total


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest documents into Pinecone.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source", help="Directory of .txt/.md files to ingest")
    group.add_argument("--file", help="Single .txt/.md file to ingest")
    args = parser.parse_args()

    source = args.file or args.source
    ingest(source)
