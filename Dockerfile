FROM node:20-bookworm-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    CHROMA_PATH=/app/data/chroma \
    RAG_ENGINE_URL=http://127.0.0.1:8001 \
    GEMINI_EMBED_MODEL=gemini-embedding-001 \
    GEMINI_CHAT_MODEL=gemini-3.5-flash-lite \
    MAX_DOCS_PER_COLLECTION=2000 \
    PORT=5000

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-venv \
    python3-pip \
    ca-certificates \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Persistent ChromaDB directory
RUN mkdir -p /app/data/chroma

# 1. Install Python RAG & Domain Analytics dependencies into isolated venv
COPY rag-engine/requirements.txt ./rag-engine/requirements.txt
RUN python3 -m venv /opt/venv \
  && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
  && /opt/venv/bin/pip install --no-cache-dir -r ./rag-engine/requirements.txt

# 2. Install Node.js Express Gateway production dependencies
COPY server/package.json server/package-lock.json ./server/
RUN cd /app/server && npm ci --omit=dev

# 3. Copy backend application sources
COPY rag-engine/ ./rag-engine/
COPY server/ ./server/

EXPOSE 5000

# Run Python FastAPI (127.0.0.1:8001) in background and Node.js Express Gateway on $PORT in foreground
CMD ["sh", "-c", "/opt/venv/bin/uvicorn app.main:app --app-dir /app/rag-engine --host 127.0.0.1 --port 8001 & exec node /app/server/src/index.js"]
