"""RAG search endpoint — dev/demo route for testing the knowledge base.

Exposes the Pinecone retrieval pipeline over HTTP so it can be tested
with curl or Postman before the Knowledge Agent is wired up in Module 7.
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ea_agent.rag.retriever import retrieve

router = APIRouter(prefix="/rag", tags=["rag"])


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural-language question to search for")
    top_k: int = Field(default=5, ge=1, le=20, description="Max number of passages to return")


class SearchResponse(BaseModel):
    query: str
    results: str


@router.post("/search", response_model=SearchResponse)
def search_knowledge_base(request: SearchRequest) -> SearchResponse:
    """Search the Pinecone knowledge base and return the most relevant passages."""
    results = retrieve(query=request.query, top_k=request.top_k)
    return SearchResponse(query=request.query, results=results)
