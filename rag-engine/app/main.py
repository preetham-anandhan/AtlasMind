"""FastAPI entrypoint for the AtlasMind Python Vector & Domain Analytics Engine."""

import asyncio
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import get_settings
from .domain_analyzer import DomainAnalyzer, VALID_DOMAINS
from .rag_engine import AtlasRAGEngine
from .vector_store import ChromaVectorStore


class DocumentEntry(BaseModel):
    database: str
    collection: str
    document: Dict[str, Any]


class IngestRequest(BaseModel):
    sessionId: str = Field(..., min_length=1)
    domain: str = Field(default="streaming", min_length=1)
    databases: List[str] = Field(default_factory=list)
    documents: List[DocumentEntry] = Field(default_factory=list)
    staticSummary: Dict[str, Any] = Field(default_factory=dict)


class ChatTurn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    sessionId: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    history: List[ChatTurn] = Field(default_factory=list)


class SearchRequest(BaseModel):
    sessionId: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    topK: Optional[int] = None


def create_app(
    vector_store: Optional[ChromaVectorStore] = None,
    rag_engine: Optional[AtlasRAGEngine] = None,
    domain_analyzer: Optional[DomainAnalyzer] = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    store = vector_store or ChromaVectorStore(settings=settings)
    engine = rag_engine or AtlasRAGEngine(vector_store=store, settings=settings)
    analyzer = domain_analyzer or DomainAnalyzer(settings=settings)

    application = FastAPI(
        title="AtlasMind RAG & Domain Analytics Engine",
        description="Mnemosyne-inspired ChromaDB + Gemini RAG and Domain Analytics service",
        version="2.0.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health")
    def health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "chromaCount": store.count(),
            "embedModel": settings.gemini_embed_model,
            "chatModel": settings.gemini_chat_model,
            "geminiConfigured": bool(settings.gemini_api_key),
            "supportedDomains": list(VALID_DOMAINS),
        }

    @application.post("/ingest")
    async def ingest(payload: IngestRequest) -> Dict[str, Any]:
        normalized_domain = payload.domain.strip().lower()
        if normalized_domain not in VALID_DOMAINS:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid domain '{payload.domain}'. Must be one of: {', '.join(VALID_DOMAINS)}",
            )

        try:
            docs_raw = [entry.model_dump() for entry in payload.documents]

            # Execute Domain Analytics Engine and Mnemosyne Vector Pipeline in parallel
            rag_task = asyncio.to_thread(
                engine.ingest,
                session_id=payload.sessionId,
                documents=docs_raw,
                static_summary=payload.staticSummary,
                domain=normalized_domain,
            )
            analytics_task = asyncio.to_thread(
                analyzer.analyze,
                domain=normalized_domain,
                documents=docs_raw,
                static_summary=payload.staticSummary,
                enable_ai=True,
            )

            rag_result, analytics_result = await asyncio.gather(rag_task, analytics_task)

            return {
                **rag_result,
                "domain": analytics_result["domain"],
                "page2Data": analytics_result["page2Data"],
                "page3Data": analytics_result["page3Data"],
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Ingestion failed: {exc}") from exc

    @application.post("/chat")
    def chat(payload: ChatRequest) -> Dict[str, Any]:
        try:
            history_raw = [turn.model_dump() for turn in payload.history]
            return engine.chat(
                session_id=payload.sessionId,
                question=payload.question,
                history=history_raw,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Chat generation failed: {exc}") from exc

    @application.post("/search")
    def search(payload: SearchRequest) -> Dict[str, Any]:
        try:
            results = store.search(
                session_id=payload.sessionId,
                query=payload.query,
                top_k=payload.topK,
            )
            return {"results": results}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Search failed: {exc}") from exc

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    cfg = get_settings()
    uvicorn.run("app.main:app", host="0.0.0.0", port=cfg.port, reload=True)
