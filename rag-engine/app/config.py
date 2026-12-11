"""Configuration loader for the AtlasMind Python RAG engine."""

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from rag-engine root if present
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH, override=False)


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    port: int
    gemini_api_key: str
    gemini_embed_model: str
    gemini_chat_model: str
    chroma_path: str
    top_k: int
    embed_batch_size: int
    chunk_max_chars: int
    chunk_overlap_chars: int


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached configuration settings."""
    return Settings(
        port=int(os.getenv("PORT", "8001")),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_embed_model=os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001").strip(),
        gemini_chat_model=os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite").strip(),
        chroma_path=os.getenv("CHROMA_PATH", "./data/chroma").strip(),
        top_k=int(os.getenv("TOP_K", "8")),
        embed_batch_size=int(os.getenv("EMBED_BATCH_SIZE", "25")),
        chunk_max_chars=int(os.getenv("CHUNK_MAX_CHARS", "1000")),
        chunk_overlap_chars=int(os.getenv("CHUNK_OVERLAP_CHARS", "150")),
    )
