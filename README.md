# AtlasMind — MongoDB Atlas Visual Explorer & Vector Chatbot

**AtlasMind** is a MongoDB Compass-inspired light-theme visual explorer, domain-adaptive analytics workbench, and grounded RAG chatbot for any MongoDB Atlas database. Paste a MongoDB Atlas Compass URI, select one of 6 industry domains, and AtlasMind automatically extracts schemas and exact row counts, builds interactive Recharts intelligence dashboards and Z-score anomaly radars, and vectorizes your dataset into server-side **ChromaDB** (`gemini-embedding-001` at `768` dimensions) for grounded Q&A via **`gemini-3.5-flash-lite`**.

---

## Architecture Overview

```text
React 4-Page Compass-Green UI (Vite + Tailwind + Recharts) ──HTTP──► Node.js + Express Gateway (Port 5000)
  • Landing: Atlas URI + 6 Domain Buttons below URI                    • Connects read-only to MongoDB Atlas
  • Fixed Left Sidebar (240px, 4 pages, no top tabs)                   • Extracts DBs, collections, row counts & docs
  • Page 1: Static DB & Top-10 Overview                                • Forwards payload to Python FastAPI
  • Page 2: High-Visual Domain Intelligence (Charts)                          │
  • Page 3: High-Visual Risk & Anomaly Radar (Charts)                         ▼
  • Page 4: Grounded RAG Chatbot                                       Python FastAPI Engine (Port 8001)
                                                                        ├── Domain Analytics & Outlier Engine (Pages 2 & 3)
                                                                        ├── Preprocessor, Summary Builder & Chunker
                                                                        ├── Google Gemini Free API (gemini-embedding-001
                                                                        │   + gemini-3.5-flash-lite)
                                                                        └── Server ChromaDB (PersistentClient at ./data/chroma)
```

### Visual Identity & Typography
- **MongoDB Compass Green Light Theme:** Warm stone canvas (`#F6F8F7`), pure white cards (`#FFFFFF`) with crisp `1.5px solid #64748B` borders, Forest Green (`#00684A`) primary actions, Spring Green (`#00ED64`) & Soft Mint (`#E3FCF7`) active highlights, and zero blue tones.
- **Typography:** `Space Grotesk` (headings), `DM Sans` (UI & body), and `IBM Plex Mono` (URIs, field types, row counts, `_id` citations).

### 6 Domain-Adaptive Workbench Pairs (Pages 2 & 3)

| Domain | Page 2 — Domain Intelligence Hub | Page 3 — Risk, Anomaly & Cohort Forecaster |
| :--- | :--- | :--- |
| **Streaming & Media** (`streaming`) | **Content Virality & Binge-Velocity Hub**: Top titles horizontal bar chart, genre distribution donut, rating vs. watch engagement scatter, genre filter | **Subscriber Churn & Drop-Off Radar**: Cohort risk stacked bar by tier, engagement drop-off outlier plot, severity-filtered churn risk table & retention insights |
| **E-Commerce** (`ecommerce`) | **Revenue & SKU Profitability Matrix**: Top-selling SKUs bar chart, category revenue donut, Pareto 80/20 revenue curve, category filter | **Customer RFM & Return-Risk Detector**: RFM segment bar chart (`VIP`, `Repeat`, `Promising`, `At-Risk`), order outlier scatter, refund/cancel anomaly table |
| **Retail & Inventory** (`retail`) | **Multi-Store Sales & Basket Pulse**: Branch revenue comparison bar chart, category sales donut, peak sales area chart, store filter | **Stockout Crisis & Dead-Stock Early Warning**: Inventory health bar chart, stock on-hand scatter, critical stockout & dead-inventory alert table |
| **FinTech & Banking** (`fintech`) | **Payment Gateway Health & Volume Flow**: Stacked success vs. failure bar chart by method, volume share donut, volume trend area, method filter | **Fraud Velocity & Z-Score Outlier Scanner**: Failure code breakdown bar chart, transaction `Z > 2.5` outlier scatter, flagged fraud/anomaly table |
| **Healthcare & Ops** (`healthcare`) | **Department Utilization & Peak Load Tracker**: Appointment volume by department bar chart, visit outcome donut, provider load chart, department filter | **Patient No-Show & Bottleneck Forecaster**: No-show & delay breakdown by department, turnaround outlier plot, bottleneck alert table & diagnosis trends |
| **SaaS & Product Analytics** (`saas`) | **Feature Adoption & MRR Expansion Pulse**: Plan-tier revenue donut, top active features horizontal bar, DAU/usage trend area, plan filter | **Workspace Churn & Seat-Drop Radar**: Inactive & seat-drop cohort chart by plan, usage outlier scatter, seat-downgrade risk table & retention insights |

### Mnemosyne-Style RAG Pipeline Alignment
The `rag-engine/` service mirrors the Mnemosyne (`ici-core`) RAG architecture:
- **Explicit Preprocessing**: Flattens BSON/JSON documents into `Database: <db> | Collection: <col> | _id: <id> | field: value` segments (`app/preprocessor.py`).
- **Pre-Computed Statistical & Top-10 Summary Chunks**: Generates database overview and per-collection statistical/top-10 ranking chunks so counting and ranking questions work accurately from ChromaDB alone without live MongoDB queries during chat.
- **Overlapping Chunking**: Splits long documents (`CHUNK_MAX_CHARS=1000`, `CHUNK_OVERLAP_CHARS=150`) while repeating the `Database: ... | Collection: ... | _id: ... | ` prefix on every chunk.
- **Metadata Sanitization**: Sanitizes all metadata values to primitive `str | int | float | bool` scalars (`sanitize_metadata`).
- **Cosine HNSW Persistence**: Persists pre-computed `gemini-embedding-001` (`output_dimensionality=768`) vectors in `chromadb.PersistentClient(path=CHROMA_PATH)` (`hnsw:space: cosine`) with `round(1 - cosine_distance, 4)` similarity scoring (`app/vector_store.py`).
- **Grounded Prompt Construction**: Retrieves top-K chunks (`TOP_K=8`), formats Markdown tables with `[collection:_id]` / `[collection:summary]` citations, and returns retrieved context chunks for the expandable **View Retrieved Context** drawer (`app/rag_engine.py`).

---

## Folder Structure

```text
atlasmind/
├── README.md
├── .gitignore
├── package.json                  # Root helper scripts
├── server/                       # Node.js + Express (Atlas Fetcher + API Gateway)
│   ├── package.json
│   ├── .env.example
│   ├── src/
│   │   ├── index.js
│   │   ├── services/atlasFetcher.service.js
│   │   └── routes/api.routes.js
│   └── tests/server.test.js
├── rag-engine/                   # Python FastAPI (ChromaDB + Domain Analytics + Gemini RAG)
│   ├── requirements.txt
│   ├── .env.example
│   ├── app/
│   │   ├── main.py               # FastAPI endpoints: /ingest, /chat, /search, /health
│   │   ├── config.py             # Loads .env settings
│   │   ├── domain_analyzer.py    # 6-domain analytics, Recharts series & Z-score anomaly engine
│   │   ├── preprocessor.py       # BSON/JSON flattening, summary builder & overlapping chunker
│   │   ├── vector_store.py       # Server chromadb.PersistentClient wrapper (cosine HNSW)
│   │   └── rag_engine.py         # Grounded ChromaDB + gemini-3.5-flash-lite Q&A engine
│   └── tests/test_rag_engine.py
└── client/                       # React 18 + Vite + Tailwind + Recharts Frontend
    ├── package.json
    ├── .env.example
    ├── vite.config.js
    ├── tailwind.config.js
    ├── index.html
    └── src/
        ├── main.jsx
        ├── index.css
        ├── App.jsx
        ├── constants/domains.js
        └── components/
            ├── UriLandingBox.jsx
            ├── LeftSidebar.jsx
            ├── ChartCard.jsx
            ├── Page1Overview.jsx
            ├── Page2Intelligence.jsx
            ├── Page3RiskRadar.jsx
            └── Page4Chatbot.jsx
```

---

## Local Setup & Run Instructions

### Prerequisites
- **Node.js 20+** and **npm**
- **Python 3.10+**
- A free **Google AI Studio API Key** (`GEMINI_API_KEY` from https://aistudio.google.com/apikey)
- A **MongoDB Atlas Compass URI** (`mongodb+srv://...`)

### 1. Configure Environment Files

Create `.env` files from `.env.example` templates:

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

Edit `rag-engine/.env` and set your `GEMINI_API_KEY` (default chat model is `GEMINI_CHAT_MODEL=gemini-3.5-flash-lite` and embedding model is `GEMINI_EMBED_MODEL=gemini-embedding-001`).

### 2. Install Dependencies

**Python RAG & Analytics Engine (`rag-engine/`):**
```powershell
cd rag-engine
python -m venv venv
.\venv\Scripts\Activate.ps1   # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cd ..
```

**Node.js Gateway & React Frontend:**
```bash
npm run install:all
```

### 3. Run All 3 Services Locally (3 Terminals)

**Terminal 1 — Python FastAPI Engine (Port `8001`):**
```powershell
cd rag-engine
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

**Terminal 2 — Node.js Express Gateway (Port `5000`):**
```bash
npm run dev:server
```

**Terminal 3 — React Vite Frontend (Port `5173`):**
```bash
npm run dev:client
```

Open **http://localhost:5173**, paste your MongoDB Atlas URI, select one of the 6 domains, and click **Connect & Analyze**.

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

## Single-Repo Deployment Guide (Vercel + Render / Railway)

Deploy the entire project from **one single GitHub repository** (`https://github.com/preetham-anandhan/atlasmind.git`):
- **Backend (Combined Node.js Express + Python FastAPI + ChromaDB):** Deployed from root `./Dockerfile` on **Render** or **Railway**.
- **Frontend (React + Vite):** Deployed from `client/` on **Vercel** (with `client/vercel.json` SPA catch-all rewrite).

### 1. Push Code to GitHub

```bash
git add .
git commit -m "chore: configure single-repo Docker and Vercel deployment"
git remote set-url origin https://github.com/preetham-anandhan/atlasmind.git
git push -u origin main
```

### 2. Deploy Combined Backend (`./Dockerfile`) → Render or Railway

1. Create a new **Web Service** on **Render** (Environment: **Docker**) or **Railway** connected to `https://github.com/preetham-anandhan/atlasmind.git`.
2. Leave **Root Directory** blank (`.`) so it uses the root `./Dockerfile` and `.dockerignore`.
3. Health Check Path: `/api/health` (or `/`).
4. Add these **Environment Variables**:

| Variable | Value | Purpose |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | `<your-google-ai-studio-key>` | Gemini embeddings & chat |
| `GEMINI_EMBED_MODEL` | `gemini-embedding-001` | 768-dim vector embedding model |
| `GEMINI_CHAT_MODEL` | `gemini-3.5-flash-lite` | Grounded RAG & domain insights model |
| `CHROMA_PATH` | `/app/data/chroma` | Persistent server ChromaDB directory |
| `RAG_ENGINE_URL` | `http://127.0.0.1:8001` | Internal FastAPI address inside container |
| `MAX_DOCS_PER_COLLECTION` | `2000` | Caps per-collection docs for 512 MB containers |
| `CLIENT_ORIGIN` | `https://your-vercel-app.vercel.app` | Deployed Vercel frontend origin (comma-separated if multiple) |

### 3. Deploy React Frontend (`client/`) → Vercel

1. Import `https://github.com/preetham-anandhan/atlasmind.git` in **Vercel**.
2. Set **Root Directory** to `client`.
3. Framework Preset: **Vite** (`npm run build`, output directory `dist`).
4. Add Environment Variable:

| Variable | Value |
| :--- | :--- |
| `VITE_API_BASE_URL` | `https://your-atlasmind-backend.onrender.com` *(no trailing slash)* |

5. Deploy — `client/vercel.json` automatically handles SPA route rewrites to `/index.html`.
6. Copy your live Vercel URL back into `CLIENT_ORIGIN` on Render/Railway and redeploy/restart the backend if needed.
