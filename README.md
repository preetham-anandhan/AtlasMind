# AtlasMind - MongoDB Atlas Visual Explorer and Vector Chatbot

**AtlasMind** is a MongoDB Compass-inspired light-theme visual explorer, domain-adaptive analytics workbench, and grounded RAG chatbot for MongoDB Atlas databases. Paste a MongoDB connection URI, select one of 6 industry domains, and AtlasMind extracts schemas and exact row counts, builds interactive Recharts intelligence dashboards and Z-score anomaly radars, and indexes your dataset into server-side **ChromaDB** (`gemini-embedding-001` at 768 dimensions) for grounded Q&A via **Google Gemini**.

---

## Architecture Overview

```text
React 4-Page UI (Vite + Tailwind + Recharts, Port 5173) --HTTP--> Node.js + Express Gateway (Port 5000)
  - Landing: Atlas URI + 6 Domain Buttons                          - Connects read-only to MongoDB Atlas
  - Fixed Left Sidebar (240px, 4 pages)                            - Extracts DBs, collections, counts & docs
  - Page 1: Static DB & Top-10 Overview                            - Forwards payload to Python FastAPI
  - Page 2: Domain Intelligence Hub (Charts)                             |
  - Page 3: Risk & Anomaly Radar (Charts)                                v
  - Page 4: Grounded RAG Chatbot                                   Python FastAPI Engine (Port 8001)
                                                                     - Domain Analytics & Outlier Engine (Pages 2 & 3)
                                                                     - Preprocessor, Summary Builder & Chunker
                                                                     - Google Gemini API (embeddings + chat)
                                                                     - Server ChromaDB (PersistentClient)
```

### Visual Identity and Typography

- **MongoDB Compass Green Light Theme:** Warm stone canvas (`#F6F8F7`), white cards (`#FFFFFF`) with `#64748B` borders, Forest Green (`#00684A`) primary actions, and Spring Green (`#00ED64`) / Soft Mint (`#E3FCF7`) highlights.
- **Typography:** `Space Grotesk` (headings), `DM Sans` (UI and body), and `IBM Plex Mono` (URIs, field types, row counts, `_id` citations).

### 6 Domain-Adaptive Workbench Pairs (Pages 2 and 3)

| Domain | Page 2 - Domain Intelligence Hub | Page 3 - Risk, Anomaly and Cohort Forecaster |
| :--- | :--- | :--- |
| **Streaming & Media** (`streaming`) | **Content Virality & Binge-Velocity Hub:** Top titles horizontal bar chart, genre distribution donut, rating vs. watch engagement scatter, genre filter | **Subscriber Churn & Drop-Off Radar:** Cohort risk stacked bar by tier, engagement drop-off outlier plot, severity-filtered churn risk table and retention insights |
| **E-Commerce** (`ecommerce`) | **Revenue & SKU Profitability Matrix:** Top-selling SKUs bar chart, category revenue donut, Pareto 80/20 revenue curve, category filter | **Customer RFM & Return-Risk Detector:** RFM segment bar chart (`VIP`, `Repeat`, `Promising`, `At-Risk`), order outlier scatter, refund/cancel anomaly table |
| **Retail & Inventory** (`retail`) | **Multi-Store Sales & Basket Pulse:** Branch revenue comparison bar chart, category sales donut, peak sales area chart, store filter | **Stockout Crisis & Dead-Stock Early Warning:** Inventory health bar chart, stock on-hand scatter, critical stockout and dead-inventory alert table |
| **FinTech & Banking** (`fintech`) | **Payment Gateway Health & Volume Flow:** Stacked success vs. failure bar chart by method, volume share donut, volume trend area, method filter | **Fraud Velocity & Z-Score Outlier Scanner:** Failure code breakdown bar chart, transaction `Z > 2.5` outlier scatter, flagged fraud/anomaly table |
| **Healthcare & Ops** (`healthcare`) | **Department Utilization & Peak Load Tracker:** Appointment volume by department bar chart, visit outcome donut, provider load chart, department filter | **Patient No-Show & Bottleneck Forecaster:** No-show and delay breakdown by department, turnaround outlier plot, bottleneck alert table and diagnosis trends |
| **SaaS & Product Analytics** (`saas`) | **Feature Adoption & MRR Expansion Pulse:** Plan-tier revenue donut, top active features horizontal bar, DAU/usage trend area, plan filter | **Workspace Churn & Seat-Drop Radar:** Inactive and seat-drop cohort chart by plan, usage outlier scatter, seat-downgrade risk table and retention insights |

### RAG Pipeline Design

- **Explicit Preprocessing (`app/preprocessor.py`):** Flattens BSON/JSON documents into `Database: <db> | Collection: <col> | _id: <id> | field: value` segments.
- **Statistical and Top-10 Summary Chunks:** Generates database overview and per-collection statistical/top-10 ranking chunks so counting and ranking questions can be answered from ChromaDB alone.
- **Overlapping Chunking:** Splits long documents (`CHUNK_MAX_CHARS=1000`, `CHUNK_OVERLAP_CHARS=150`) while repeating the database/collection/`_id` prefix on each chunk.
- **Metadata Sanitization:** Normalizes metadata values to primitive `str | int | float | bool` scalars.
- **Cosine HNSW Persistence (`app/vector_store.py`):** Stores `gemini-embedding-001` (`output_dimensionality=768`) vectors in `chromadb.PersistentClient(path=CHROMA_PATH)` (`hnsw:space: cosine`) with `round(1 - cosine_distance, 4)` similarity scoring.
- **Grounded Prompting (`app/rag_engine.py`):** Retrieves top-K chunks (`TOP_K=8`), formats Markdown tables with `[collection:_id]` / `[collection:summary]` citations, and returns retrieved context chunks for the expandable **View Retrieved Context** drawer.

---

## Folder Structure

```text
AtlasMind/
├── .dockerignore
├── .gitignore
├── Dockerfile                    # Combined Node.js + Python FastAPI container
├── README.md
├── package.json                  # Root helper scripts
├── seed_atlasmind_clusters.py    # Optional CLI script to seed demo Atlas clusters
├── client/                       # React 18 + Vite + Tailwind + Recharts frontend
│   ├── .env.example
│   ├── index.html
│   ├── package-lock.json
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   ├── vercel.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx
│       ├── index.css
│       ├── main.jsx
│       ├── components/
│       │   ├── ChartCard.jsx
│       │   ├── LeftSidebar.jsx
│       │   ├── Page1Overview.jsx
│       │   ├── Page2Intelligence.jsx
│       │   ├── Page3RiskRadar.jsx
│       │   ├── Page4Chatbot.jsx
│       │   └── UriLandingBox.jsx
│       └── constants/
│           └── domains.js
├── rag-engine/                   # Python FastAPI (ChromaDB + Domain Analytics + Gemini RAG)
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── domain_analyzer.py
│   │   ├── main.py               # Endpoints: /ingest, /chat, /search, /health
│   │   ├── preprocessor.py
│   │   ├── rag_engine.py
│   │   └── vector_store.py
│   └── tests/
│       └── test_rag_engine.py
└── server/                       # Node.js + Express gateway (MongoDB Atlas fetcher)
    ├── .env.example
    ├── package-lock.json
    ├── package.json
    ├── src/
    │   ├── index.js
    │   ├── routes/
    │   │   └── api.routes.js     # Endpoints: /api/health, /api/ingest-uri, /api/chat
    │   └── services/
    │       └── atlasFetcher.service.js
    └── tests/
        └── server.test.js
```

---

## Local Setup and Run Instructions

### Prerequisites

- Node.js 20+ and npm
- Python 3.10+
- A Google AI Studio API key (`GEMINI_API_KEY`)
- A MongoDB / MongoDB Atlas connection URI (`mongodb://...` or `mongodb+srv://...`)

### 1. Configure Environment Files

Create `.env` files from the `.env.example` templates:

**Windows (PowerShell):**
```powershell
Copy-Item rag-engine\.env.example rag-engine\.env
Copy-Item server\.env.example server\.env
Copy-Item client\.env.example client\.env
```

**macOS / Linux:**
```bash
cp rag-engine/.env.example rag-engine/.env
cp server/.env.example server/.env
cp client/.env.example client/.env
```

Edit `rag-engine/.env` and set `GEMINI_API_KEY`.

### 2. Install Dependencies

**Python RAG and Analytics Engine (`rag-engine/`):**
```powershell
cd rag-engine
python -m venv venv
.\venv\Scripts\Activate.ps1   # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cd ..
```

**Node.js Gateway and React Frontend:**
```bash
npm run install:all
```

### 3. Run All 3 Services Locally (3 Terminals)

**Terminal 1 - Python FastAPI Engine (Port 8001):**
```powershell
cd rag-engine
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

**Terminal 2 - Node.js Express Gateway (Port 5000):**
```bash
npm run dev:server
```

**Terminal 3 - React Vite Frontend (Port 5173):**
```bash
npm run dev:client
```

Open `http://localhost:5173`, paste your MongoDB URI, select one of the 6 domains, and click **Connect & Analyze**.

### 4. Optional: Seed Demo MongoDB Atlas Clusters

`seed_atlasmind_clusters.py` deterministically seeds 4 sample datasets (`atlasmind_streaming`, `atlasmind_ecommerce`, `atlasmind_fintech`, `atlasmind_saas`). Set one or more of `ATLAS_STREAMING_URI`, `ATLAS_ECOMMERCE_URI`, `ATLAS_FINTECH_URI`, and `ATLAS_SAAS_URI`, then run:

```bash
python seed_atlasmind_clusters.py --dry-run
python seed_atlasmind_clusters.py
```

Flags `--only`, `--streaming`, `--ecommerce`, `--fintech`, and `--saas` are also supported.

---

## Verification Commands

```powershell
# 1. Python RAG & Domain Analytics tests
cd rag-engine
.\venv\Scripts\python.exe -m pytest -v

# 2. Node.js Express Gateway tests
cd ..\server
npm test

# 3. React Frontend production build
cd ..\client
npm run build
```

---

## Environment Variables Reference

### Server (`server/.env`)

| Variable | Default | Description |
|---|---|---|
| `PORT` | `5000` | Express server port |
| `CLIENT_ORIGIN` | `*` (`http://localhost:5173` in `.env.example`) | Comma-separated allowed CORS origins |
| `RAG_ENGINE_URL` | `http://127.0.0.1:8001` | Python FastAPI base URL |
| `MAX_DOCS_PER_COLLECTION` | `2000` | Maximum documents sampled per collection |

### RAG Engine (`rag-engine/.env`)

| Variable | Default | Description |
|---|---|---|
| `PORT` | `8001` | FastAPI server port |
| `GEMINI_API_KEY` | — | Google AI Studio API key (required for embeddings and chat) |
| `GEMINI_EMBED_MODEL` | `gemini-embedding-001` | Gemini embedding model |
| `GEMINI_CHAT_MODEL` | `gemini-3.5-flash-lite` | Gemini chat model |
| `CHROMA_PATH` | `./data/chroma` | Directory for persistent ChromaDB storage |
| `TOP_K` | `8` | Number of retrieved chunks per chat query |
| `EMBED_BATCH_SIZE` | `25` | Batch size for embedding requests |
| `CHUNK_MAX_CHARS` | `1000` | Maximum characters per document chunk |
| `CHUNK_OVERLAP_CHARS` | `150` | Character overlap between consecutive chunks |

### Client (`client/.env`)

| Variable | Default | Description |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:5000` | Express gateway URL |

---

## Deployment (Docker + Vercel)

- **Combined Backend (`./Dockerfile`):** Builds a single container (`node:20-bookworm-slim` with a Python 3 venv) running `uvicorn` internally on `127.0.0.1:8001` and Express on `PORT=5000` (`EXPOSE 5000`). Set `CHROMA_PATH=/app/data/chroma`, `RAG_ENGINE_URL=http://127.0.0.1:8001`, `GEMINI_API_KEY`, and `CLIENT_ORIGIN` on Render or Railway, with health check path `/api/health`.
- **Frontend (`client/`):** Deploy to Vercel with **Root Directory** set to `client`, **Framework Preset** set to `Vite`, and `VITE_API_BASE_URL` pointing to your deployed backend URL. `client/vercel.json` handles SPA rewrites.
