"""
Grounded RAG Engine combining ChromaDB vector search with Google Gemini.
Mirrors Mnemosyne's RAGEngine grounded prompt construction and citation behavior.
"""

import json
import os
import random
import re
import time
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import types

from .config import Settings, get_settings
from .domain_analyzer import DOMAIN_META
from .preprocessor import prepare_chunks_for_ingestion
from .vector_store import ChromaVectorStore


DOMAIN_STARTER_DEFAULTS: Dict[str, List[str]] = {
    "streaming": [
        "How many total users and titles are in this streaming database?",
        "Which movies or shows have the highest watch time and views?",
        "Which users are at highest churn risk based on inactivity and ratings?",
        "Summarize common viewer complaints and praise from user reviews.",
    ],
    "ecommerce": [
        "How many customers, products, and orders are in the database?",
        "Which products generate the highest total revenue?",
        "Which products have the highest return or cancellation rates?",
        "Summarize the top customer complaints from support tickets.",
    ],
    "retail": [
        "How many stores and inventory items are tracked in this database?",
        "Which store branches lead in total sales revenue?",
        "Which SKUs are at critical risk of stockout right now?",
        "Identify slow-moving or dead-stock items tying up inventory.",
    ],
    "fintech": [
        "How many accounts and transactions are recorded in the database?",
        "Which payment method has the highest transaction volume and success rate?",
        "Summarize the critical fraud alerts and statistical outlier transactions.",
        "What are the most common payment gateway failure error codes?",
    ],
    "healthcare": [
        "How many appointments and departments are in the database?",
        "Which departments handle the highest patient appointment volume?",
        "What are the main patterns behind appointment no-shows or delays?",
        "Summarize the most frequent diagnoses and clinical notes.",
    ],
    "saas": [
        "How many workspaces and active users are in this SaaS database?",
        "Which product features have the highest user adoption and usage?",
        "Which workspaces are at risk of churn due to low seat utilization?",
        "Summarize the top feature requests and billing issues from feedback tickets.",
    ],
}


SYSTEM_INSTRUCTION = """You are AtlasMind, an expert data analyst and database assistant.
Answer user questions STRICTLY from the retrieved MongoDB database chunks and pre-computed statistical summaries provided in the context.

Rules you MUST follow:
1. Base every claim, number, count, and ranking ONLY on the provided context. Never invent or guess records, field values, or statistics.
2. Format lists, comparisons, and rankings cleanly using Markdown tables whenever appropriate.
3. Cite sources inline using [collection:_id] for document records or [collection:summary] / [database_overview:summary] for statistical/overview chunks.
4. If the retrieved context does not contain enough information to answer the question, clearly state that the retrieved database records do not contain the answer rather than guessing.
5. Keep answers concise, accurate, and directly useful for data exploration."""


class AtlasRAGEngine:
    """Orchestrates ingestion, starter question generation, and grounded RAG Q&A."""

    def __init__(
        self,
        vector_store: Optional[ChromaVectorStore] = None,
        settings: Optional[Settings] = None,
    ):
        self.settings = settings or get_settings()
        self.vector_store = vector_store or ChromaVectorStore(self.settings)
        self._genai_client: Optional[genai.Client] = None

    def _get_genai_client(self) -> genai.Client:
        if self._genai_client is None:
            api_key = self.settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "").strip()
            if not api_key:
                raise ValueError(
                    "GEMINI_API_KEY is missing. Set it in rag-engine/.env to generate answers."
                )
            self._genai_client = genai.Client(api_key=api_key)
        return self._genai_client

    def _generate_with_retry(
        self,
        contents: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        max_retries: int = 4,
    ) -> str:
        """Call Gemini chat model with exponential backoff + jitter on 429 rate limits."""
        client = self._get_genai_client()
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=2048,
        )
        for attempt in range(max_retries):
            try:
                response = client.models.generate_content(
                    model=self.settings.gemini_chat_model,
                    contents=contents,
                    config=config,
                )
                return (response.text or "").strip()
            except Exception as exc:
                msg = str(exc).lower()
                is_transient = (
                    "429" in msg
                    or "resource_exhausted" in msg
                    or "quota" in msg
                    or "503" in msg
                    or "timeout" in msg
                )
                if attempt < max_retries - 1 and is_transient:
                    delay = (2 ** attempt) + random.uniform(0.1, 0.8)
                    time.sleep(delay)
                    continue
                raise

        raise RuntimeError("Gemini generation failed after maximum retries")

    def _fallback_starter_questions(
        self, static_summary: Dict[str, Any], domain: Optional[str] = None
    ) -> List[str]:
        """Return deterministic domain-specific and schema-aware starter questions."""
        normalized_domain = (domain or "").strip().lower()
        if normalized_domain in DOMAIN_STARTER_DEFAULTS:
            return list(DOMAIN_STARTER_DEFAULTS[normalized_domain])

        questions: List[str] = [
            "How many databases and collections are there, and what are the exact row counts?"
        ]
        for db in static_summary.get("databases", []):
            for col in db.get("collections", []):
                col_name = col.get("name", "records")
                fields = [f.get("name", "") for f in col.get("fields", []) if f.get("name") != "_id"]
                numeric_fields = [
                    f.get("name", "")
                    for f in col.get("fields", [])
                    if any(t in ("number", "int", "float", "decimal") for t in f.get("types", []))
                ]
                if len(questions) < 4:
                    questions.append(f"Summarize the '{col_name}' collection and its key fields.")
                if numeric_fields and len(questions) < 4:
                    questions.append(
                        f"What are the top 10 records in '{col_name}' by {numeric_fields[0]}?"
                    )
                elif fields and len(questions) < 4:
                    questions.append(f"Show sample insights and distributions from '{col_name}'.")
                if len(questions) >= 4:
                    break
            if len(questions) >= 4:
                break

        defaults = [
            "Which collection has the most records?",
            "What are the main fields and data types across the database?",
            "Show the top ranked items or notable records in the dataset.",
        ]
        for q in defaults:
            if len(questions) >= 4:
                break
            if q not in questions:
                questions.append(q)
        return questions[:4]

    def generate_starter_questions(
        self, static_summary: Dict[str, Any], domain: Optional[str] = None
    ) -> List[str]:
        """Generate 4 domain-relevant starter questions grounded in domain + staticSummary."""
        normalized_domain = (domain or "").strip().lower()
        domain_label = DOMAIN_META.get(normalized_domain, {}).get("label", normalized_domain or "General")
        domain_examples = DOMAIN_STARTER_DEFAULTS.get(normalized_domain, [])

        compact_schema = []
        for db in static_summary.get("databases", []):
            for col in db.get("collections", []):
                compact_schema.append(
                    {
                        "database": db.get("name"),
                        "collection": col.get("name"),
                        "rowCount": col.get("rowCount"),
                        "fields": [
                            f"{f.get('name')} ({'/'.join(f.get('types', []))})"
                            for f in col.get("fields", [])[:15]
                        ],
                    }
                )

        examples_block = (
            f"Domain focus examples for '{domain_label}' (adapt to the actual collections and fields below):\n"
            + "\n".join(f"- {q}" for q in domain_examples)
            + "\n\n"
            if domain_examples
            else ""
        )

        prompt = (
            f"You are generating 4 starter chat prompts for the '{domain_label}' ({normalized_domain or 'general'}) domain.\n"
            "Given this MongoDB database schema summary, generate exactly 4 concise, natural-language English "
            "starter questions tailored STRICTLY to this domain and the actual collections/fields in the schema.\n"
            "Do NOT include questions from unrelated industries (e.g. do not ask about e-commerce orders/SKUs if the domain is streaming, fintech, healthcare, retail, or saas).\n"
            "Cover: (1) counts/overview, (2) top rankings/volume, (3) domain risks/anomalies, and (4) qualitative/text insights if text fields exist.\n"
            f"{examples_block}"
            "Return ONLY a JSON array of 4 strings.\n\n"
            f"Schema:\n{json.dumps(compact_schema, ensure_ascii=False)}"
        )

        try:
            raw = self._generate_with_retry(prompt, temperature=0.3)
            # Strip markdown code fences if present
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
            parsed = json.loads(cleaned)
            if isinstance(parsed, list):
                valid = [str(q).strip() for q in parsed if str(q).strip()]
                if len(valid) >= 4:
                    return valid[:4]
        except Exception:
            pass

        return self._fallback_starter_questions(static_summary, domain=normalized_domain)

    def ingest(
        self,
        session_id: str,
        documents: List[Dict[str, Any]],
        static_summary: Dict[str, Any],
        domain: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Preprocess, summarize, chunk, embed, and persist MongoDB documents into ChromaDB."""
        chunks = prepare_chunks_for_ingestion(
            session_id=session_id,
            documents=documents,
            static_summary=static_summary,
            max_chars=self.settings.chunk_max_chars,
            overlap_chars=self.settings.chunk_overlap_chars,
        )
        chunks_indexed = self.vector_store.upsert_chunks(session_id=session_id, chunks=chunks)
        starter_questions = self.generate_starter_questions(static_summary, domain=domain)
        return {
            "sessionId": session_id,
            "chunksIndexed": chunks_indexed,
            "starterQuestions": starter_questions,
        }

    def chat(
        self,
        session_id: str,
        question: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Answer a question purely from ChromaDB vector retrieval + Gemini."""
        retrieved = self.vector_store.search(
            session_id=session_id,
            query=question,
            top_k=self.settings.top_k,
        )

        if not retrieved:
            return {
                "answer": "No indexed database records were found for this session. Please connect a MongoDB Atlas URI first.",
                "sources": [],
                "retrievedChunks": [],
            }

        context_blocks = []
        sources: List[str] = []
        for idx, chunk in enumerate(retrieved, start=1):
            meta = chunk.get("metadata", {})
            citation = meta.get("citation") or f"[{meta.get('collection', 'unknown')}:{meta.get('docId', 'unknown')}]"
            if citation not in sources:
                sources.append(citation)
            sim = chunk.get("similarity", 0.0)
            context_blocks.append(
                f"--- Chunk {idx} | Citation: {citation} | Similarity: {sim} ---\n{chunk['text']}"
            )

        context_str = "\n\n".join(context_blocks)

        recent_turns = (history or [])[-6:]
        history_lines = []
        for turn in recent_turns:
            role = str(turn.get("role", "user")).upper()
            content = str(turn.get("content", "")).strip()
            if content:
                history_lines.append(f"{role}: {content}")
        history_str = "\n".join(history_lines)

        user_prompt_parts = []
        if history_str:
            user_prompt_parts.append(f"Recent Conversation:\n{history_str}")
        user_prompt_parts.append(f"Retrieved Database Context:\n{context_str}")
        user_prompt_parts.append(f"User Question:\n{question}")
        user_prompt = "\n\n".join(user_prompt_parts)

        answer = self._generate_with_retry(
            contents=user_prompt,
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,
        )

        if not answer:
            answer = "I could not generate a response from the retrieved database records. Please try rephrasing your question."

        return {
            "answer": answer,
            "sources": sources,
            "retrievedChunks": retrieved,
        }
