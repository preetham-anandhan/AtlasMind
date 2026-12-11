"""
Persistent ChromaDB vector store and Gemini embedding client.
Mirrors Mnemosyne's ChromaDBStore + VectorStore (cosine HNSW, pre-computed embeddings,
and 1 - cosine_distance similarity scoring).
"""

import os
import random
import time
from typing import Any, Dict, List, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings
from google import genai
from google.genai import types

from .config import Settings, get_settings


class ChromaVectorStore:
    """Server-side persistent ChromaDB store using pre-computed Gemini embeddings."""

    COLLECTION_NAME = "atlasmind_vectors"

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        os.makedirs(self.settings.chroma_path, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=self.settings.chroma_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )
        self._genai_client: Optional[genai.Client] = None

    def _get_genai_client(self) -> genai.Client:
        if self._genai_client is None:
            api_key = self.settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "").strip()
            if not api_key:
                raise ValueError(
                    "GEMINI_API_KEY is missing. Set it in rag-engine/.env before indexing or querying."
                )
            self._genai_client = genai.Client(api_key=api_key)
        return self._genai_client

    def _embed_batch_with_retry(
        self, texts: List[str], task_type: str, max_retries: int = 5
    ) -> List[List[float]]:
        """Embed a batch of texts using gemini-embedding-001 with exponential backoff + jitter."""
        client = self._get_genai_client()
        for attempt in range(max_retries):
            try:
                response = client.models.embed_content(
                    model=self.settings.gemini_embed_model,
                    contents=texts,
                    config=types.EmbedContentConfig(
                        task_type=task_type,
                        output_dimensionality=768,
                    ),
                )
                return [list(item.values) for item in response.embeddings]
            except Exception as exc:
                msg = str(exc).lower()
                is_rate_limit = "429" in msg or "resource_exhausted" in msg or "quota" in msg or "rate" in msg
                if attempt < max_retries - 1 and is_rate_limit:
                    delay = (2 ** attempt) + random.uniform(0.1, 0.9)
                    time.sleep(delay)
                    continue
                if attempt < max_retries - 1 and ("503" in msg or "timeout" in msg or "unavailable" in msg):
                    delay = (1.5 ** attempt) + random.uniform(0.1, 0.5)
                    time.sleep(delay)
                    continue
                raise

        raise RuntimeError("Failed to embed batch after maximum retries")

    def embed_texts(self, texts: List[str], task_type: str = "RETRIEVAL_DOCUMENT") -> List[List[float]]:
        """Embed an arbitrary list of texts in configured batches."""
        if not texts:
            return []
        batch_size = max(1, self.settings.embed_batch_size)
        all_vectors: List[List[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            vectors = self._embed_batch_with_retry(batch, task_type=task_type)
            all_vectors.extend(vectors)
        return all_vectors

    def clear_session(self, session_id: str) -> None:
        """Delete any previously stored vectors for a sessionId before re-indexing."""
        existing = self._collection.get(where={"sessionId": session_id}, include=[])
        if existing and existing.get("ids"):
            self._collection.delete(where={"sessionId": session_id})

    def upsert_chunks(self, session_id: str, chunks: List[Dict[str, Any]]) -> int:
        """Clear previous vectors for sessionId, embed chunks, and persist in ChromaDB."""
        self.clear_session(session_id)
        if not chunks:
            return 0

        texts = [c["text"] for c in chunks]
        metadatas = [c["metadata"] for c in chunks]
        ids = [c["id"] for c in chunks]
        embeddings = self.embed_texts(texts, task_type="RETRIEVAL_DOCUMENT")

        # Upsert in chunks of 500 to avoid SQLite variable limits on large databases
        for start in range(0, len(ids), 500):
            end = start + 500
            self._collection.upsert(
                ids=ids[start:end],
                embeddings=embeddings[start:end],
                documents=texts[start:end],
                metadatas=metadatas[start:end],
            )
        return len(ids)

    def search(self, session_id: str, query: str, top_k: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Embed query with RETRIEVAL_QUERY and return top-K similar chunks for sessionId,
        converting cosine distance into similarity via round(1 - distance, 4).
        """
        k = top_k or self.settings.top_k
        existing = self._collection.get(where={"sessionId": session_id}, include=[])
        available = len(existing.get("ids", [])) if existing else 0
        if available == 0:
            return []

        query_vectors = self.embed_texts([query], task_type="RETRIEVAL_QUERY")
        if not query_vectors:
            return []

        results = self._collection.query(
            query_embeddings=[query_vectors[0]],
            n_results=min(k, available),
            where={"sessionId": session_id},
            include=["documents", "metadatas", "distances"],
        )

        formatted: List[Dict[str, Any]] = []
        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]
        res_ids = (results.get("ids") or [[]])[0]

        for idx, doc_text in enumerate(docs):
            distance = float(dists[idx]) if idx < len(dists) else 1.0
            similarity = round(1.0 - distance, 4)
            metadata = metas[idx] if idx < len(metas) and metas[idx] else {}
            chunk_id = res_ids[idx] if idx < len(res_ids) else ""
            formatted.append(
                {
                    "id": chunk_id,
                    "text": doc_text,
                    "metadata": metadata,
                    "similarity": similarity,
                }
            )

        formatted.sort(key=lambda item: item["similarity"], reverse=True)
        return formatted

    def count(self) -> int:
        """Return total vector count across all sessions."""
        return self._collection.count()
