"""
Document preprocessing, collection analytics summarization, overlapping chunking,
and metadata sanitization — mirroring Mnemosyne's proven RAG pipeline.
"""

from collections import Counter
import json
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid


_RANKING_PRIORITY_KEYWORDS = (
    "view",
    "watch",
    "play",
    "stream",
    "revenue",
    "sales",
    "amount",
    "total",
    "price",
    "score",
    "rating",
    "rank",
    "popular",
    "count",
    "likes",
    "downloads",
    "orders",
    "points",
    "salary",
    "balance",
)

_LABEL_CANDIDATES = (
    "title",
    "name",
    "username",
    "full_name",
    "fullName",
    "email",
    "product",
    "movie",
    "slug",
    "label",
    "code",
)


def sanitize_metadata(metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitize metadata to primitive scalar types supported by ChromaDB
    (str, int, float, bool), mirroring Mnemosyne's _sanitize_metadata.
    """
    sanitized: Dict[str, Any] = {}
    for key, value in metadata.items():
        if isinstance(value, bool):
            sanitized[key] = value
        elif isinstance(value, (str, int, float)):
            sanitized[key] = value
        elif isinstance(value, (list, set, tuple)):
            sanitized[key] = ", ".join(str(item) for item in value)
        elif isinstance(value, dict):
            sanitized[key] = json.dumps(value, ensure_ascii=False)
        elif value is None:
            sanitized[key] = ""
        else:
            sanitized[key] = str(value)
    return sanitized


def clean_text(text: str) -> str:
    """Normalize whitespace and control characters while keeping exact field values."""
    if not text:
        return ""
    cleaned = re.sub(r"[\r\t]+", " ", str(text))
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _flatten_fields(data: Any, prefix: str = "") -> List[Tuple[str, str]]:
    """Flatten nested JSON/BSON dicts and lists into (field_path, string_value) pairs."""
    pairs: List[Tuple[str, str]] = []
    if isinstance(data, dict):
        for k, v in data.items():
            key_path = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                pairs.extend(_flatten_fields(v, key_path))
            elif isinstance(v, list):
                if not v:
                    pairs.append((key_path, "[]"))
                elif all(not isinstance(item, (dict, list)) for item in v):
                    joined = ", ".join(clean_text(str(item)) for item in v[:25])
                    if len(v) > 25:
                        joined += f" ... (+{len(v) - 25} more)"
                    pairs.append((key_path, joined))
                else:
                    compact = clean_text(json.dumps(v[:10], ensure_ascii=False, default=str))
                    if len(v) > 10:
                        compact += f" ... (+{len(v) - 10} more)"
                    pairs.append((key_path, compact))
            else:
                pairs.append((key_path, clean_text("" if v is None else str(v))))
    else:
        pairs.append((prefix or "value", clean_text("" if data is None else str(data))))
    return pairs


def format_document_fields(db_name: str, col_name: str, doc: Dict[str, Any]) -> Tuple[str, str, List[str]]:
    """
    Format a MongoDB document into a readable prefix and field segments.

    Returns:
        (doc_id, prefix, field_segments)
        where prefix is 'Database: <db> | Collection: <col> | _id: <id> | '
    """
    raw_id = doc.get("_id")
    doc_id = str(raw_id) if raw_id is not None else str(uuid.uuid4())
    prefix = f"Database: {db_name} | Collection: {col_name} | _id: {doc_id} | "

    field_segments: List[str] = []
    for key, val in _flatten_fields(doc):
        if key == "_id":
            continue
        if val != "":
            field_segments.append(f"{key}: {val}")

    if not field_segments:
        field_segments.append(f"_id: {doc_id}")

    return doc_id, prefix, field_segments


def chunk_segments_with_overlap(
    segments: List[str],
    prefix: str,
    max_chars: int = 1000,
    overlap_chars: int = 150,
    separator: str = " | ",
) -> List[str]:
    """
    Split readable field/sentence segments into overlapping chunks, repeating `prefix`
    on every chunk so database, collection, and _id context is never lost.
    """
    full_body = separator.join(segments)
    if len(prefix) + len(full_body) <= max_chars:
        return [f"{prefix}{full_body}"]

    body_budget = max(200, max_chars - len(prefix))
    chunks: List[str] = []
    current_parts: List[str] = []
    current_len = 0

    def _flush(parts: List[str]) -> str:
        return f"{prefix}{separator.join(parts)}"

    for segment in segments:
        # If an individual segment exceeds body_budget, split it by sentence/word boundaries
        if len(segment) > body_budget:
            if current_parts:
                chunks.append(_flush(current_parts))
                current_parts = []
                current_len = 0
            sub_chunks = _split_long_string(segment, body_budget, overlap_chars)
            for sub in sub_chunks:
                chunks.append(f"{prefix}{sub}")
            continue

        added_len = len(segment) + (len(separator) if current_parts else 0)
        if current_len + added_len > body_budget and current_parts:
            chunks.append(_flush(current_parts))

            # Build overlap tail from the end of current_parts
            overlap_parts: List[str] = []
            overlap_len = 0
            for prev in reversed(current_parts):
                step = len(prev) + (len(separator) if overlap_parts else 0)
                if overlap_len + step <= overlap_chars or not overlap_parts:
                    overlap_parts.insert(0, prev)
                    overlap_len += step
                else:
                    break

            # Ensure new segment will actually fit with overlap; otherwise drop overlap
            if overlap_len + len(separator) + len(segment) <= body_budget:
                current_parts = overlap_parts
                current_len = overlap_len
            else:
                current_parts = []
                current_len = 0

        current_parts.append(segment)
        current_len += len(segment) + (len(separator) if len(current_parts) > 1 else 0)

    if current_parts:
        chunks.append(_flush(current_parts))

    return chunks


def _split_long_string(text: str, max_len: int, overlap: int) -> List[str]:
    """Split an oversized single field value at sentence or word boundaries with overlap."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    if len(sentences) > 1 and all(len(s) <= max_len for s in sentences):
        parts: List[str] = []
        buf: List[str] = []
        buf_len = 0
        for sent in sentences:
            add = len(sent) + (1 if buf else 0)
            if buf_len + add > max_len and buf:
                parts.append(" ".join(buf))
                # Overlap last sentence if it fits
                last = buf[-1]
                if len(last) <= overlap and len(last) + 1 + len(sent) <= max_len:
                    buf = [last]
                    buf_len = len(last)
                else:
                    buf = []
                    buf_len = 0
            buf.append(sent)
            buf_len += len(sent) + (1 if len(buf) > 1 else 0)
        if buf:
            parts.append(" ".join(buf))
        return parts

    # Character/word window fallback
    results: List[str] = []
    start = 0
    step_back = min(overlap, max_len // 3)
    while start < len(text):
        end = min(len(text), start + max_len)
        if end < len(text):
            space_idx = text.rfind(" ", start + max_len // 2, end)
            if space_idx > start:
                end = space_idx
        piece = text[start:end].strip()
        if piece:
            results.append(piece)
        if end >= len(text):
            break
        start = max(start + 1, end - step_back)
    return results


def _pick_doc_label(doc: Dict[str, Any]) -> str:
    """Select a concise human-readable label for ranking summaries."""
    for key in _LABEL_CANDIDATES:
        val = doc.get(key)
        if isinstance(val, (str, int, float)) and str(val).strip():
            return clean_text(str(val))[:60]
    for k, v in doc.items():
        if k != "_id" and isinstance(v, str) and v.strip():
            return f"{k}={clean_text(v)[:45]}"
    return f"_id={doc.get('_id', 'unknown')}"


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def build_database_overview_chunk(session_id: str, static_summary: Dict[str, Any]) -> Dict[str, Any]:
    """Create a high-level summary chunk describing all databases, collections, and exact counts."""
    db_count = static_summary.get("databaseCount", len(static_summary.get("databases", [])))
    total_collections = static_summary.get("totalCollections", 0)
    total_documents = static_summary.get("totalDocuments", 0)
    fetched_documents = static_summary.get("fetchedDocuments", 0)

    lines = [
        f"Database Overview Summary | Total Databases: {db_count} | "
        f"Total Collections: {total_collections} | Total Exact Rows/Documents: {total_documents} | "
        f"Indexed Documents: {fetched_documents}"
    ]

    for db in static_summary.get("databases", []):
        db_name = db.get("name", "unknown")
        col_summaries = []
        for col in db.get("collections", []):
            col_name = col.get("name", "unknown")
            row_count = col.get("rowCount", 0)
            field_names = [f.get("name", "") for f in col.get("fields", []) if f.get("name")]
            col_summaries.append(
                f"{col_name} (exact row count: {row_count}, fields: {', '.join(field_names[:20])})"
            )
        lines.append(f"Database '{db_name}': " + "; ".join(col_summaries))

    text = " || ".join(lines)
    return {
        "id": f"{session_id}__overview__0",
        "text": text,
        "metadata": sanitize_metadata(
            {
                "sessionId": session_id,
                "database": "all",
                "collection": "database_overview",
                "docId": "summary",
                "chunkIndex": 0,
                "chunkType": "overview",
                "citation": "[database_overview:summary]",
                "rowCount": total_documents,
            }
        ),
    }


def build_collection_summary_chunks(
    session_id: str,
    db_name: str,
    col_name: str,
    docs: List[Dict[str, Any]],
    row_count: int,
    fields: List[Dict[str, Any]],
    max_chars: int = 1000,
    overlap_chars: int = 150,
) -> List[Dict[str, Any]]:
    """
    Pre-compute statistical and Top-10 ranking chunks for a collection so counting,
    aggregation, and ranking questions work accurately from ChromaDB alone.
    """
    prefix = f"Database: {db_name} | Collection: {col_name} | Summary & Analytics | "
    field_desc = ", ".join(
        f"{f.get('name')} ({'/'.join(f.get('types', []))})" for f in fields[:30]
    )

    segments: List[str] = [
        f"Exact Total Row Count: {row_count}",
        f"Documents Analyzed/Indexed: {len(docs)}",
        f"Schema Fields: {field_desc or 'none'}",
    ]

    # Collect numeric stats and categorical distributions across fetched docs
    numeric_values: Dict[str, List[Tuple[float, Dict[str, Any]]]] = {}
    categorical_values: Dict[str, Counter] = {}

    for doc in docs:
        for k, v in doc.items():
            if k == "_id":
                continue
            if _is_number(v):
                numeric_values.setdefault(k, []).append((float(v), doc))
            elif isinstance(v, str) and 0 < len(v.strip()) <= 80:
                categorical_values.setdefault(k, Counter())[v.strip()] += 1

    # Numeric aggregates (totals, averages, min, max)
    for field_name, items in list(numeric_values.items())[:10]:
        vals = [x[0] for x in items]
        total_val = sum(vals)
        avg_val = total_val / len(vals)
        segments.append(
            f"Numeric Stats for '{field_name}': count={len(vals)}, sum={total_val:.2f}, "
            f"avg={avg_val:.2f}, min={min(vals):.2f}, max={max(vals):.2f}"
        )

    # Prioritize ranking fields by keyword relevance, then by value spread
    def _rank_priority(item: Tuple[str, List[Tuple[float, Dict[str, Any]]]]) -> Tuple[int, int]:
        fname = item[0].lower()
        kw_score = sum(1 for kw in _RANKING_PRIORITY_KEYWORDS if kw in fname)
        return (kw_score, len(item[1]))

    sorted_numeric_fields = sorted(numeric_values.items(), key=_rank_priority, reverse=True)

    for field_name, items in sorted_numeric_fields[:5]:
        top_10 = sorted(items, key=lambda x: x[0], reverse=True)[:10]
        ranking_str = "; ".join(
            f"#{idx + 1} {_pick_doc_label(doc)} (_id={doc.get('_id', '?')}, {field_name}={val:g})"
            for idx, (val, doc) in enumerate(top_10)
        )
        segments.append(f"Top 10 in {col_name} by highest '{field_name}': {ranking_str}")

    # Categorical value counts (useful for "how many action movies", "status breakdown", etc.)
    for field_name, counter in list(categorical_values.items())[:6]:
        if 1 < len(counter) <= max(25, len(docs) // 2 + 1):
            top_cats = ", ".join(f"{k}: {cnt}" for k, cnt in counter.most_common(10))
            segments.append(f"Value Counts for '{field_name}': {top_cats}")

    chunk_texts = chunk_segments_with_overlap(
        segments=segments,
        prefix=prefix,
        max_chars=max_chars,
        overlap_chars=overlap_chars,
    )

    chunks: List[Dict[str, Any]] = []
    for idx, text in enumerate(chunk_texts):
        chunks.append(
            {
                "id": f"{session_id}__{db_name}__{col_name}__summary__{idx}",
                "text": text,
                "metadata": sanitize_metadata(
                    {
                        "sessionId": session_id,
                        "database": db_name,
                        "collection": col_name,
                        "docId": "summary",
                        "chunkIndex": idx,
                        "chunkType": "summary",
                        "citation": f"[{col_name}:summary]",
                        "rowCount": row_count,
                    }
                ),
            }
        )
    return chunks


def prepare_chunks_for_ingestion(
    session_id: str,
    documents: List[Dict[str, Any]],
    static_summary: Dict[str, Any],
    max_chars: int = 1000,
    overlap_chars: int = 150,
) -> List[Dict[str, Any]]:
    """
    Transform raw MongoDB ingestion payload into overview chunks, per-collection
    statistical/top-10 chunks, and overlapping document chunks.
    """
    all_chunks: List[Dict[str, Any]] = []

    # 1. Database overview chunk
    all_chunks.append(build_database_overview_chunk(session_id, static_summary))

    # Group raw documents by (database, collection)
    grouped_docs: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for entry in documents:
        db_name = entry.get("database", "default")
        col_name = entry.get("collection", "unknown")
        doc = entry.get("document", {})
        grouped_docs.setdefault((db_name, col_name), []).append(doc)

    # Build lookup for static metadata per collection
    collection_meta_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for db_info in static_summary.get("databases", []):
        db_name = db_info.get("name", "default")
        for col_info in db_info.get("collections", []):
            col_name = col_info.get("name", "unknown")
            collection_meta_map[(db_name, col_name)] = col_info

    # 2. Collection summary & top-10 ranking chunks (even for empty collections)
    seen_collections = set(collection_meta_map.keys()) | set(grouped_docs.keys())
    for db_name, col_name in sorted(seen_collections):
        col_docs = grouped_docs.get((db_name, col_name), [])
        col_meta = collection_meta_map.get((db_name, col_name), {})
        row_count = int(col_meta.get("rowCount", len(col_docs)))
        fields = col_meta.get("fields", [])

        summary_chunks = build_collection_summary_chunks(
            session_id=session_id,
            db_name=db_name,
            col_name=col_name,
            docs=col_docs,
            row_count=row_count,
            fields=fields,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )
        all_chunks.extend(summary_chunks)

    # 3. Individual document chunks with overlapping field boundaries
    for (db_name, col_name), col_docs in grouped_docs.items():
        for doc_idx, doc in enumerate(col_docs):
            doc_id, prefix, segments = format_document_fields(db_name, col_name, doc)
            chunk_texts = chunk_segments_with_overlap(
                segments=segments,
                prefix=prefix,
                max_chars=max_chars,
                overlap_chars=overlap_chars,
            )
            for chunk_idx, text in enumerate(chunk_texts):
                chunk_id = f"{session_id}__{db_name}__{col_name}__{doc_idx}__{chunk_idx}"
                all_chunks.append(
                    {
                        "id": chunk_id,
                        "text": text,
                        "metadata": sanitize_metadata(
                            {
                                "sessionId": session_id,
                                "database": db_name,
                                "collection": col_name,
                                "docId": doc_id,
                                "chunkIndex": chunk_idx,
                                "chunkType": "document",
                                "citation": f"[{col_name}:{doc_id}]",
                            }
                        ),
                    }
                )

    return all_chunks
