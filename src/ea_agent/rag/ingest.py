"""RAG ingestion pipeline — loads documents, chunks them, embeds them, and
upserts into Pinecone.

Embeddings are generated via Pinecone's Inference API (multilingual-e5-large),
so only PINECONE_API_KEY is required — no OpenAI key, no local ML model.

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

from langchain_text_splitters.character import RecursiveCharacterTextSplitter
from pinecone import Pinecone, ServerlessSpec

from ea_agent.core.config import get_settings

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CHUNK_SIZE = 512
CHUNK_OVERLAP = 64
EMBED_MODEL = "multilingual-e5-large"   # Pinecone hosted — no extra API key
EMBED_DIMENSIONS = 1024
UPSERT_BATCH = 96    # Pinecone inference supports up to 96 inputs per call


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pinecone_client() -> Pinecone:
    return Pinecone(api_key=get_settings().pinecone_api_key)


def _pinecone_index(pc: Pinecone):
    """Return a Pinecone Index, creating it if it doesn't exist.

    Raises ValueError if the index exists but has the wrong dimension —
    this prevents silently writing vectors that will always be rejected.
    """
    index_name = get_settings().pinecone_index_name
    existing = {i["name"]: i for i in pc.list_indexes()}

    if index_name in existing:
        actual_dim = existing[index_name]["dimension"]
        if actual_dim != EMBED_DIMENSIONS:
            raise ValueError(
                f"Index '{index_name}' exists with {actual_dim} dimensions but this "
                f"pipeline uses {EMBED_DIMENSIONS}. Either delete the index in the "
                f"Pinecone console or set PINECONE_INDEX_NAME to a new name in .env."
            )
    else:
        print(f"Creating Pinecone index '{index_name}'...")
        pc.create_index(
            name=index_name,
            dimension=EMBED_DIMENSIONS,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
        while not pc.describe_index(index_name).status["ready"]:
            time.sleep(1)
        print("Index ready.")

    return pc.Index(index_name)


def _doc_id(source: str, chunk_index: int) -> str:
    """Stable, deterministic vector ID from source path + chunk position."""
    return hashlib.md5(f"{source}::{chunk_index}".encode()).hexdigest()


def _load_text_files(path: Path) -> list[tuple[str, str]]:
    """Return (content, source_path) pairs from .txt and .md files under path."""
    files = [path] if path.is_file() else sorted(
        list(path.rglob("*.txt")) + list(path.rglob("*.md"))
    )
    return [(f.read_text(encoding="utf-8").strip(), str(f)) for f in files if f.read_text().strip()]


# ---------------------------------------------------------------------------
# Main ingestion function
# ---------------------------------------------------------------------------

def ingest(source_path: str) -> int:
    """Ingest all documents under source_path into Pinecone.

    Returns the total number of chunks upserted.
    """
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

    chunks: list[tuple[str, str, int]] = []
    for content, source in raw_docs:
        for i, part in enumerate(splitter.split_text(content)):
            chunks.append((part, source, i))

    print(f"Created {len(chunks)} chunk(s). Embedding via Pinecone Inference ({EMBED_MODEL})...")
    pc = _pinecone_client()
    index = _pinecone_index(pc)

    total = 0
    for i in range(0, len(chunks), UPSERT_BATCH):
        batch = chunks[i : i + UPSERT_BATCH]
        texts = [c[0] for c in batch]

        embeddings = pc.inference.embed(
            model=EMBED_MODEL,
            inputs=texts,
            parameters={"input_type": "passage", "truncate": "END"},
        )

        records = [
            {
                "id": _doc_id(source, chunk_idx),
                "values": emb["values"],
                "metadata": {"text": text, "source": source, "chunk_index": chunk_idx},
            }
            for (text, source, chunk_idx), emb in zip(batch, embeddings)
        ]

        index.upsert(vectors=records)
        total += len(records)
        print(f"  Upserted {total}/{len(chunks)} vectors...")

    print(f"Done. {total} vectors in index '{get_settings().pinecone_index_name}'.")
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
    ingest(args.file or args.source)
