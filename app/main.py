"""FastAPI app. Run with:  uvicorn app.main:app --reload

No `from __future__ import annotations` here: slowapi wraps the route, and FastAPI must
resolve the real annotation objects to see that `body` is a JSON body.
"""

import json
import logging
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import DOMAINS, Settings, get_settings
from app.loader import SourceDoc, load_manifest
from app.pipeline import Assistant
from app.related import rank, related_pdfs
from app.retrieval import Retriever
from app.store import get_embeddings, get_reranker, get_store

log = logging.getLogger("onedoor")


# ---------- schemas ---------------------------------------------------------------
class AskRequest(BaseModel):
    question: str = Field(
        ..., min_length=1, max_length=2000, examples=["What is the fee refund policy?"]
    )


class OfficialPdf(BaseModel):
    source_id: str
    title: str
    url: str


class CitationOut(BaseModel):
    id: int
    title: str
    url: str
    page: int | None
    snippet: str
    source_id: str
    official_pdfs: list[OfficialPdf] = Field(
        default=[],
        description="Indexed official PDFs that a cited web page links to, most relevant first",
    )


class Suggestion(BaseModel):
    source_id: str
    title: str
    url: str
    page: int | None = None


class AskResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    intent: Literal["academics", "hostel", "placements", "policy", "other"]
    latency_ms: int
    status: Literal["answered", "not_found", "refused"]
    # On "not_found": the closest official documents, so a miss is never a dead end.
    suggestions: list[Suggestion] = []


class HealthResponse(BaseModel):
    status: str
    documents: int
    chunks: int
    embedding_model: str
    llm: str
    classifier: str


class SourceOut(BaseModel):
    id: str
    title: str
    domain: str
    url: str
    fetched_at: str
    pdf: bool = Field(description="True if the document can be opened in the built-in PDF viewer")


# ---------- dependencies ------------------------------------------------------------
@lru_cache
def get_assistant() -> Assistant:
    settings = get_settings()
    embeddings = get_embeddings(settings)
    return Assistant(
        settings, Retriever(get_store(settings, embeddings), get_reranker(settings)), embeddings
    )


def _index_stats(settings: Settings) -> dict[str, object]:
    path = settings.chroma_dir / "index_stats.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


limiter = Limiter(key_func=get_remote_address, default_limits=[])


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        get_assistant()  # warm up models so the first question is fast
    except Exception:  # noqa: BLE001 - the API still serves /health so the problem is visible
        log.exception("assistant failed to initialise; did you run `python -m app.ingest`?")
    yield


app = FastAPI(
    title="One Door for Everything",
    description="Answers Bennett University questions from official documents, with citations.",
    version="1.0.0",
    lifespan=lifespan,
)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def _rate_limited(_: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": f"Too many requests ({exc.detail}). Please wait a moment."},
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > 8_192:
        return JSONResponse(status_code=413, content={"detail": "Request body too large."})
    return await call_next(request)


SettingsDep = Annotated[Settings, Depends(get_settings)]


# ---------- routes --------------------------------------------------------------------
@app.get("/api/health", response_model=HealthResponse)
def health(settings: SettingsDep) -> HealthResponse:
    stats = _index_stats(settings)
    return HealthResponse(
        status="ok" if stats else "index_missing",
        documents=int(stats.get("documents", 0)),
        chunks=int(stats.get("chunks", 0)),
        embedding_model=settings.embedding_model_name,
        llm=settings.llm_model_name,
        classifier=settings.classifier,
    )


@app.get("/api/domains", response_model=list[str])
def domains() -> list[str]:
    return list(DOMAINS)


def _local_pdf(doc: SourceDoc, settings: Settings) -> Path | None:
    """The stored copy of a PDF source, only if it lives inside the data directory."""
    if not doc.file.lower().endswith(".pdf"):
        return None
    root = settings.data_dir.resolve()
    path = (root / doc.file).resolve()
    return path if path.is_relative_to(root) and path.is_file() else None


@app.get("/api/sources", response_model=list[SourceOut])
def sources(settings: SettingsDep) -> list[SourceOut]:
    return [
        SourceOut(
            id=s.id,
            title=s.title,
            domain=s.domain,
            url=s.url,
            fetched_at=s.fetched_at,
            pdf=_local_pdf(s, settings) is not None,
        )
        for s in load_manifest(settings.manifest_path)
    ]


@app.get(
    "/api/sources/{source_id}/pdf",
    response_class=FileResponse,
    responses={200: {"content": {"application/pdf": {}}}, 404: {"description": "No such PDF"}},
)
def source_pdf(source_id: str, settings: SettingsDep) -> FileResponse:
    """The stored copy of an indexed PDF, for the built-in viewer (same file the answers cite)."""
    doc = next((d for d in load_manifest(settings.manifest_path) if d.id == source_id), None)
    path = _local_pdf(doc, settings) if doc else None
    if path is None:
        raise HTTPException(status_code=404, detail="No PDF for this source")
    return FileResponse(
        path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{path.name}"',
            "Cache-Control": "public, max-age=86400",
        },
    )


def _rate_limit() -> str:
    # Honour dependency overrides so tests can change the limit.
    return app.dependency_overrides.get(get_settings, get_settings)().rate_limit


@app.post("/api/ask", response_model=AskResponse)
@limiter.limit(_rate_limit)
def ask(request: Request, body: AskRequest) -> AskResponse:  # noqa: ARG001 (slowapi needs it)
    result = get_assistant().ask(body.question).to_dict()
    settings = app.dependency_overrides.get(get_settings, get_settings)()
    related = related_pdfs(settings.manifest_path, settings.data_dir)
    for c in result["citations"]:
        pdfs = rank(related.get(c["source_id"], []), f"{body.question} {c['snippet']}")
        c["official_pdfs"] = [{"source_id": i, "title": t, "url": u} for i, t, u in pdfs]
    return AskResponse(**result)
