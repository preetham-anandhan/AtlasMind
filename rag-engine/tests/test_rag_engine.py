"""Unit and FastAPI integration tests for the AtlasMind Python RAG engine."""

from pathlib import Path
import sys
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Settings
from app.domain_analyzer import DomainAnalyzer, VALID_DOMAINS
from app.main import create_app
from app.preprocessor import (
    build_collection_summary_chunks,
    chunk_segments_with_overlap,
    format_document_fields,
    prepare_chunks_for_ingestion,
    sanitize_metadata,
)
from app.rag_engine import AtlasRAGEngine
from app.vector_store import ChromaVectorStore


def _make_fake_embedding(text: str) -> list[float]:
    """Deterministic 8-dim normalized-like vector based on keywords for offline testing."""
    lower = text.lower()
    vec = [
        1.0 if "inception" in lower or "movie" in lower else 0.1,
        1.0 if "views" in lower or "top 10" in lower or "watched" in lower else 0.1,
        1.0 if "overview" in lower or "row count" in lower or "exact" in lower else 0.1,
        1.0 if "user" in lower or "alice" in lower else 0.1,
        0.5,
        0.3,
        0.2,
        0.1,
    ]
    return vec


def test_sanitize_metadata():
    raw = {
        "sessionId": "s1",
        "rowCount": 42,
        "ratio": 0.95,
        "active": True,
        "tags": ["a", "b"],
        "nested": {"k": "v"},
        "empty": None,
    }
    sanitized = sanitize_metadata(raw)
    assert sanitized["sessionId"] == "s1"
    assert sanitized["rowCount"] == 42
    assert sanitized["ratio"] == 0.95
    assert sanitized["active"] is True
    assert sanitized["tags"] == "a, b"
    assert sanitized["nested"] == '{"k": "v"}'
    assert sanitized["empty"] == ""


def test_overlapping_chunking_preserves_prefix():
    doc = {
        "_id": "m1",
        "title": "Inception",
        "description": "A " + ("very detailed plot point about dreams inside dreams. " * 25),
        "views": 1420,
        "rating": 4.8,
    }
    doc_id, prefix, segments = format_document_fields("app_db", "movies", doc)
    assert doc_id == "m1"
    assert prefix == "Database: app_db | Collection: movies | _id: m1 | "
    chunks = chunk_segments_with_overlap(segments, prefix, max_chars=350, overlap_chars=80)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk.startswith(prefix)


def test_collection_summary_and_top10_rankings():
    docs = [
        {"_id": f"id_{i}", "title": f"Movie {i}", "views": i * 100, "genre": "Sci-Fi"}
        for i in range(1, 16)
    ]
    fields = [
        {"name": "_id", "types": ["string"]},
        {"name": "title", "types": ["string"]},
        {"name": "views", "types": ["number"]},
        {"name": "genre", "types": ["string"]},
    ]
    chunks = build_collection_summary_chunks(
        session_id="sess-1",
        db_name="app_db",
        col_name="movies",
        docs=docs,
        row_count=15,
        fields=fields,
    )
    combined = " ".join(c["text"] for c in chunks)
    assert "Exact Total Row Count: 15" in combined
    assert "Top 10 in movies by highest 'views'" in combined
    assert "#1 Movie 15" in combined
    assert "#10 Movie 6" in combined


def test_chroma_persistence_reindexing_and_fastapi_endpoints(tmp_path):
    settings = Settings(
        port=8001,
        gemini_api_key="test-key",
        gemini_embed_model="gemini-embedding-001",
        gemini_chat_model="gemini-3.8-flash",
        chroma_path=str(tmp_path / "chroma"),
        top_k=5,
        embed_batch_size=10,
        chunk_max_chars=1000,
        chunk_overlap_chars=150,
    )
    store = ChromaVectorStore(settings=settings)
    store.embed_texts = MagicMock(
        side_effect=lambda texts, task_type="RETRIEVAL_DOCUMENT": [
            _make_fake_embedding(t) for t in texts
        ]
    )

    engine = AtlasRAGEngine(vector_store=store, settings=settings)
    engine._generate_with_retry = MagicMock(
        side_effect=[
            '["How many movies exist?", "Which movie is watched most?", "What genres exist?", "Show top movies"]',
            "There are 2 movies, and **Inception** has the highest views (1420) [movies:summary].",
        ]
    )

    app = create_app(vector_store=store, rag_engine=engine)
    client = TestClient(app)

    payload = {
        "sessionId": "test-session",
        "domain": "streaming",
        "databases": ["app_db"],
        "staticSummary": {
            "databaseCount": 1,
            "totalCollections": 1,
            "totalDocuments": 2,
            "fetchedDocuments": 2,
            "databases": [
                {
                    "name": "app_db",
                    "collections": [
                        {
                            "name": "movies",
                            "rowCount": 2,
                            "fetchedCount": 2,
                            "fields": [
                                {"name": "_id", "types": ["string"]},
                                {"name": "title", "types": ["string"]},
                                {"name": "views", "types": ["number"]},
                            ],
                        }
                    ],
                }
            ],
        },
        "documents": [
            {
                "database": "app_db",
                "collection": "movies",
                "document": {"_id": "1", "title": "Inception", "views": 1420},
            },
            {
                "database": "app_db",
                "collection": "movies",
                "document": {"_id": "2", "title": "Interstellar", "views": 980},
            },
        ],
    }

    ingest_res = client.post("/ingest", json=payload)
    assert ingest_res.status_code == 200
    ingest_data = ingest_res.json()
    assert ingest_data["chunksIndexed"] == 4  # 1 overview + 1 summary + 2 docs
    assert len(ingest_data["starterQuestions"]) == 4
    assert ingest_data["domain"] == "streaming"
    assert "page2Data" in ingest_data
    assert "page3Data" in ingest_data
    assert "slices" in ingest_data["page2Data"]
    assert len(ingest_data["page3Data"]["kpis"]) == 4

    # Re-ingest same sessionId should replace rather than duplicate
    engine._generate_with_retry.side_effect = [
        '["Q1", "Q2", "Q3", "Q4"]',
        "Inception is watched most with 1420 views [movies:1].",
    ]
    reingest_res = client.post("/ingest", json=payload)
    assert reingest_res.status_code == 200
    assert store.count() == 4

    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json()["chromaCount"] == 4

    search_res = client.post(
        "/search",
        json={"sessionId": "test-session", "query": "Which movie is watched most?", "topK": 3},
    )
    assert search_res.status_code == 200
    results = search_res.json()["results"]
    assert len(results) == 3
    assert "similarity" in results[0]

    chat_res = client.post(
        "/chat",
        json={
            "sessionId": "test-session",
            "question": "Which movie is watched most?",
            "history": [],
        },
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    assert "Inception" in chat_data["answer"]
    assert len(chat_data["sources"]) > 0
    assert len(chat_data["retrievedChunks"]) > 0


def test_domain_analyzer_all_five_domains():
    analyzer = DomainAnalyzer(
        settings=Settings(
            port=8001,
            gemini_api_key="test-key",
            gemini_embed_model="gemini-embedding-001",
            gemini_chat_model="gemini-3.5-flash-lite",
            chroma_path="./tmp_test_chroma",
            top_k=8,
            embed_batch_size=25,
            chunk_max_chars=1000,
            chunk_overlap_chars=150,
        )
    )
    domain_datasets = {
        "streaming": [
            {"database": "db", "collection": "movies", "document": {"_id": "m1", "title": "Dune", "genre": "Sci-Fi", "views": 5400, "rating": 4.9}},
            {"database": "db", "collection": "movies", "document": {"_id": "m2", "title": "Heat", "genre": "Crime", "views": 2100, "rating": 4.5}},
            {"database": "db", "collection": "users", "document": {"_id": "u1", "name": "Alice", "tier": "Premium", "inactive_days": 45, "status": "at_risk"}},
            {"database": "db", "collection": "users", "document": {"_id": "u2", "name": "Bob", "tier": "Basic", "inactive_days": 2, "status": "active"}},
        ],
        "ecommerce": [
            {"database": "db", "collection": "orders", "document": {"_id": "o1", "sku": "SKU-100", "category": "Electronics", "total": 499.0, "customer_id": "c1", "status": "delivered"}},
            {"database": "db", "collection": "orders", "document": {"_id": "o2", "sku": "SKU-200", "category": "Apparel", "total": 89.0, "customer_id": "c1", "status": "returned"}},
            {"database": "db", "collection": "orders", "document": {"_id": "o3", "sku": "SKU-100", "category": "Electronics", "total": 520.0, "customer_id": "c2", "status": "cancelled"}},
        ],
        "retail": [
            {"database": "db", "collection": "sales", "document": {"_id": "s1", "store": "North", "category": "Grocery", "revenue": 1200.0, "quantity": 40}},
            {"database": "db", "collection": "inventory", "document": {"_id": "i1", "product": "Milk 1L", "stock": 2, "reorder_level": 20}},
            {"database": "db", "collection": "inventory", "document": {"_id": "i2", "product": "Winter Coat", "stock": 600, "reorder_level": 10}},
        ],
        "fintech": [
            {"database": "db", "collection": "transactions", "document": {"_id": f"t{i}", "method": "UPI" if i % 2 == 0 else "Card", "amount": 50.0 + i, "status": "success"}}
            for i in range(1, 15)
        ] + [
            {"database": "db", "collection": "transactions", "document": {"_id": "t_outlier", "method": "Card", "amount": 9500.0, "status": "failed", "error_code": "INSUFFICIENT_FUNDS"}},
        ],
        "healthcare": [
            {"database": "db", "collection": "appointments", "document": {"_id": "a1", "department": "Cardiology", "doctor": "Dr. Rao", "status": "completed", "turnaround": 25, "diagnosis": "Arrhythmia"}},
            {"database": "db", "collection": "appointments", "document": {"_id": "a2", "department": "Radiology", "doctor": "Dr. Kim", "status": "no_show", "turnaround": 120, "diagnosis": "MRI Scan"}},
        ],
        "saas": [
            {"database": "db", "collection": "workspaces", "document": {"_id": "w1", "name": "Acme Corp", "plan": "Enterprise", "mrr": 1200.0, "dau": 85, "feature": "Workflows", "seats_dropped": 0, "status": "active"}},
            {"database": "db", "collection": "workspaces", "document": {"_id": "w2", "name": "Beta Labs", "plan": "Pro", "mrr": 299.0, "dau": 4, "feature": "Exports", "seats_dropped": 6, "status": "downgraded"}},
        ],
    }

    assert len(VALID_DOMAINS) == 6

    for dom in VALID_DOMAINS:
        result = analyzer.analyze(
            domain=dom,
            documents=domain_datasets[dom],
            static_summary={"databaseCount": 1, "totalCollections": 1, "totalDocuments": len(domain_datasets[dom])},
            enable_ai=False,
        )
        assert result["domain"] == dom
        p2 = result["page2Data"]
        p3 = result["page3Data"]
        assert "ALL" in p2["slices"]
        assert len(p2["slices"]["ALL"]["kpis"]) == 4
        assert len(p2["slices"]["ALL"]["primaryData"]) >= 1
        assert len(p3["kpis"]) == 4
        assert "severityCounts" in p3
        assert len(p3["anomalies"]) >= 1

    # Verify FinTech Z>2.5 outlier detection caught the $9500 transaction
    ft = analyzer.analyze("fintech", domain_datasets["fintech"], {"totalCollections": 1}, enable_ai=False)
    assert ft["page3Data"]["anomalies"][0]["id"] == "t_outlier"
    assert abs(ft["page3Data"]["anomalies"][0]["zScore"]) > 2.5


def test_domain_specific_starter_questions_fallback(tmp_path):
    settings = Settings(
        port=8001,
        gemini_api_key="",
        gemini_embed_model="gemini-embedding-001",
        gemini_chat_model="gemini-3.5-flash-lite",
        chroma_path=str(tmp_path / "chroma"),
        top_k=8,
        embed_batch_size=25,
        chunk_max_chars=1000,
        chunk_overlap_chars=150,
    )
    store = ChromaVectorStore(settings=settings)
    engine = AtlasRAGEngine(vector_store=store, settings=settings)
    engine._generate_with_retry = MagicMock(side_effect=RuntimeError("offline"))

    summary = {"databases": [{"name": "db", "collections": [{"name": "records", "rowCount": 10, "fields": []}]}]}

    expected_keywords = {
        "streaming": "streaming",
        "ecommerce": "revenue",
        "retail": "stockout",
        "fintech": "fraud",
        "healthcare": "appointments",
        "saas": "workspaces",
    }

    for dom, keyword in expected_keywords.items():
        qs = engine.generate_starter_questions(summary, domain=dom)
        assert len(qs) == 4
        combined = " ".join(qs).lower()
        assert keyword in combined
        if dom != "ecommerce":
            assert "support tickets" not in combined
            assert "return or cancellation rates" not in combined


