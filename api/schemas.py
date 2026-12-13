"""
AyurKosha — API Request/Response Schemas
"""

from pydantic import BaseModel


class QueryRequest(BaseModel):
    question: str
    doc_type_filter: str | None = None
    use_hyde: bool = False
    top_k: int = 6


class SourceInfo(BaseModel):
    citation_number: int
    document: str
    page: int | None = None
    heading: str | None = None


class QueryResponse(BaseModel):
    query_id: str
    answer: str
    sources: list[SourceInfo]
    hallucinated_citations: list[int]
    # Uncited text taken out of the answer body (src/generation/citation_verify.py):
    # safety cautions moved to the General guidance section, and other text removed.
    # Uncited text that closely matched a passage took its citation instead.
    moved_to_guidance: list[str] = []
    removed_uncited: list[str] = []
    cited_by_match: list[str] = []
    query_variants: list[str]
    hyde_passage: str | None = None


class IngestRequest(BaseModel):
    file_path: str
    doc_type: str


class IngestResponse(BaseModel):
    status: str
    chunks_created: int


class FeedbackRequest(BaseModel):
    query_id: str
    rating: str  # "up" or "down"
    comment: str | None = None
