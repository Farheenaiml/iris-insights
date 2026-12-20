# IRIS Insights

IRIS Insights compares a baseline large language model (LLM) answer with Vector RAG and GraphRAG answers. It is a React/Vite frontend backed by a FastAPI service that uses Groq for generation, Sentence Transformers and FAISS for vector retrieval, and a NetworkX medical knowledge graph for graph retrieval.

> **Free-tier note:** Render and Vercel can host the demo at no hosting cost, subject to their current limits. The Render Blueprint enables lightweight BM25 keyword retrieval to avoid loading PyTorch and the sentence-transformer model on its 512 MiB instance; local development retains semantic FAISS retrieval by default. Free Render services sleep when idle and have an ephemeral filesystem. Treat this deployment as a best-effort demo, not a production or clinical service. Groq and Tavily API usage may have separate quotas or charges.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Technology](#technology)
- [Repository layout](#repository-layout)
- [Run locally](#run-locally)
- [Configuration](#configuration)
- [API](#api)
- [Deploy the backend to Render](#deploy-the-backend-to-render-first)
- [Deploy the frontend to Vercel](#deploy-the-frontend-to-vercel-second)
- [Troubleshooting](#troubleshooting)
- [Security and limitations](#security-and-limitations)

## Features

- Compare a baseline Groq completion with Vector RAG and GraphRAG.
- Display generated answers, token counts, latency, estimated cost, graph relationships, and comparison metrics.
- Upload PDF and plain-text files for per-request retrieval context.
- Optionally enrich text answers with web search when `TAVILY_API_KEY` is configured.
- Expose a FastAPI OpenAPI page for interactive API exploration.

Image analysis is currently unavailable. Uploaded files are processed in memory; they are not a persistent document store.

## Architecture

```mermaid
flowchart LR
    Visitor[Visitor browser]
    UI[React + Vite frontend]
    API[FastAPI backend]
    Base[Baseline LLM]
    RAG[Retrieval pipeline]
    Embed[Sentence Transformer embeddings]
    FAISS[(FAISS vector index)]
    Extract[Medical entity and relation extractor]
    Graph[(NetworkX medical graph)]
    Gen[Groq answer generator]
    Groq[Groq API]
    Tavily[Tavily web search - optional]
    Upload[PDF or TXT upload]

    Visitor --> UI
    UI -->|multipart POST /api/query| API
    Upload --> UI
    API -->|baseline prompt| Base
    API --> RAG
    API -. optional search .-> Tavily
    Base --> Groq
    RAG --> Embed
    Embed --> FAISS
    RAG --> Extract
    Extract --> Groq
    Extract --> Graph
    RAG --> Gen
    Gen --> Groq
    FAISS --> RAG
    Graph --> RAG
    API -->|comparison response| UI
```

### Request flow

1. The browser sends the query and optional file as `multipart/form-data` to `POST /api/query`.
2. The backend produces a baseline answer. If available, Tavily search results are added as context.
3. Vector RAG retrieves relevant chunks and asks Groq to answer from that context. Local development uses sentence-transformer embeddings and FAISS; the Render free-tier configuration uses BM25 keyword ranking over the same checked-in chunk metadata to avoid loading PyTorch.
4. GraphRAG extracts query entities, looks for related nodes and edges, then asks Groq to answer from the matched triples. If the graph has no match, it falls back to vector context.
5. The backend returns all three answers, metrics, and GraphRAG visualization data to the frontend.

The checked-in files under `backend/rag_index/` provide the initial vector and graph indexes. Re-indexing uses a source dataset under `data/`; that dataset is not included in this repository.

## Technology

| Area | Technologies |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts |
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| Generation and search | Groq Chat Completions (`openai/gpt-oss-20b`), optional Tavily |
| Retrieval | Sentence Transformers (`all-MiniLM-L6-v2`) and FAISS locally; BM25 on Render free tier; NetworkX graph |
| Hosting | Vercel (frontend), Render (backend) |

## Repository layout

```text
.
|-- backend/
|   |-- main.py                 # FastAPI app and comparison endpoint
|   |-- requirements.txt
|   |-- rag/                    # Embeddings, retrieval, generation, and graph logic
|   `-- rag_index/              # Checked-in starter FAISS and graph indexes
|-- public/                     # Static frontend assets
|-- src/                        # React application
|-- render.yaml                 # Render Blueprint for the backend
|-- .env.example                # Local frontend API URL example
`-- README.md
```

## Run locally

### Prerequisites

- Node.js 18 or newer and npm.
- Python 3.10 or newer (Python 3.12 is recommended).
- A Groq API key. A Tavily API key is optional.

### 1. Configure the backend

From the repository root, create and activate a virtual environment:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On macOS or Linux, use `python3 -m venv .venv`, `source .venv/bin/activate`, and `cp .env.example .env` instead.

Edit `backend/.env` and set `GROQ_API_KEY`. Set `TAVILY_API_KEY` only if you want web search. Keep these values private.

Start the backend from the `backend/` directory:

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The API health check is at <http://localhost:8000/health>; interactive API docs are at <http://localhost:8000/docs>.

### 2. Configure and start the frontend

In a second terminal at the repository root:

```powershell
Copy-Item .env.example .env.local
npm ci
npm run dev
```

Open <http://localhost:8080>. The root `.env.example` points the frontend at the local API. Vite reads `VITE_API_URL` at build time.

### 3. Validate changes

```powershell
npm test
npm run lint
npm run build
```

For backend syntax validation:

```powershell
cd backend
python -m compileall -q main.py rag
```

## Configuration

| Variable | Where | Required | Purpose |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | Backend | Yes | Authenticates baseline, RAG, and graph-generation requests to Groq. |
| `TAVILY_API_KEY` | Backend | No | Enables web-search context for text queries. |
| `CORS_ORIGINS` | Backend | No | Comma-separated browser origins allowed to call the API. Defaults to local Vite origins. |
| `IRIS_LIGHTWEIGHT_RETRIEVAL` | Backend | No | Set to `true` to use BM25 keyword retrieval instead of loading the sentence-transformer model. Render's free-tier Blueprint enables this; local semantic retrieval remains the default. |
| `VITE_API_URL` | Frontend build | Yes for deployment | Base URL of the backend, without a trailing slash. Defaults to `http://localhost:8000` for local development. |

`VITE_API_URL` is bundled into public browser code; it must contain only the API base URL, never a secret. Do not put Groq or Tavily keys in Vercel or in any `VITE_` variable.

Example production backend configuration:

```text
GROQ_API_KEY=<set privately in Render>
CORS_ORIGINS=https://your-project.vercel.app
IRIS_LIGHTWEIGHT_RETRIEVAL=true
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness check used by Render. |
| `GET` | `/docs` | Interactive OpenAPI documentation. |
| `POST` | `/api/query` | Compare baseline, Vector RAG, and GraphRAG. Accepts `query` and optional `file` as multipart form fields. |
| `GET` | `/api/rag/status` | Return index and graph counts. |
| `POST` | `/api/rag/query` | Run a direct Vector RAG query. JSON body: `{"query":"...","top_k":5}`. |
| `POST` | `/api/rag/index` | Build indexes from a dataset under `data/`. JSON body supports `file_name` and `max_docs`. |

## Deploy the backend to Render first

The root-level [`render.yaml`](./render.yaml) defines a Python web service on Render's free plan. Use a Render Blueprint so the service is created from this file.

1. Push the repository to GitHub and confirm `render.yaml` is in the repository root.
2. Sign in to [Render](https://dashboard.render.com/) and choose **New + > Blueprint**.
3. Connect the GitHub repository and select the branch containing `render.yaml`.
4. Review the Blueprint. When prompted, enter `GROQ_API_KEY` using Render's secret environment-variable field. Never put the key in `render.yaml`.
5. Create the Blueprint and wait for the service build/deploy to finish.
6. Copy the service URL, for example `https://iris-insights-api.onrender.com`.
7. Check `https://<your-render-service>.onrender.com/health` returns `{"status":"ok"}`. Use `/docs` to inspect the API.
8. After deploying Vercel (next section), set Render's `CORS_ORIGINS` environment variable to the exact Vercel production origin, such as `https://your-project.vercel.app`. Add additional allowed origins as a comma-separated list. Save the change and redeploy the backend.
9. Optionally add `TAVILY_API_KEY` in the Render dashboard to enable web search. Save and redeploy after changing environment variables.

Render's free web service sleeps after inactivity, so the first request can take about a minute while it starts. Its filesystem is ephemeral; runtime changes and uploaded data are lost on restart or spin-down. The prebuilt indexes in this repository are present on each fresh deploy, but uploaded files and newly generated index changes are not durable.

The Render Blueprint sets `IRIS_LIGHTWEIGHT_RETRIEVAL=true`, so ordinary and uploaded-document retrieval use BM25 keyword ranking without importing PyTorch or loading the sentence-transformer model. Local development retains semantic FAISS retrieval by default. Set the variable to `false` only on a host with enough memory for PyTorch and the embedding model. The free tier still has limited memory and cannot guarantee this workload will stay online.

## Deploy the frontend to Vercel second

1. Sign in to [Vercel](https://vercel.com/) and choose **Add New > Project**.
2. Import the same GitHub repository.
3. Set the project **Root Directory** to the repository root. Vercel should detect Vite automatically.
4. Use the build command `npm run build` and output directory `dist` if Vercel does not fill them automatically.
5. In **Project Settings > Environment Variables**, add:

   ```text
   Name:  VITE_API_URL
   Value: https://<your-render-service>.onrender.com
   ```

   Do not add a trailing slash. Select the environments you intend to use (Production and, if needed, Preview).
6. Deploy the project. After deployment, open its Vercel URL and submit a test query.
7. If the browser reports a CORS error, set `CORS_ORIGINS` on Render to the exact Vercel origin (scheme and hostname, no path or trailing slash), then redeploy the backend.

Changing `VITE_API_URL` requires a new Vercel deployment because Vite embeds it in the frontend build.

## Troubleshooting

| Symptom | Likely cause and action |
| --- | --- |
| Groq returns `401 invalid_api_key` | Check `GROQ_API_KEY` in Render's backend environment settings. Update it privately and redeploy. |
| Groq returns `404 model_not_found` | The backend should use `openai/gpt-oss-20b`. Check the deployed commit and Render deploy logs. |
| Browser reports a CORS error | Set Render `CORS_ORIGINS` to the exact Vercel origin and redeploy the backend. |
| Frontend calls `localhost:8000` after deployment | Set Vercel `VITE_API_URL` to the Render URL and redeploy Vercel. |
| First request is slow | The free Render service may be waking from sleep; the first request can take about a minute. |
| Render deploy fails or restarts | Inspect Render build/runtime logs and confirm `IRIS_LIGHTWEIGHT_RETRIEVAL=true` is set for the free instance. |
| Search context is absent | `TAVILY_API_KEY` is optional; add a valid key to Render to enable Tavily search. |
| Image upload is rejected | Image analysis is not implemented; use PDF or text uploads. |

## Security and limitations

- Keep all API credentials in local environment files or hosting-provider secret settings. Never commit `.env` files.
- The frontend is public and the API currently has no user authentication or rate limiting. Do not use it to process private or sensitive documents.
- CORS is restricted by `CORS_ORIGINS`; set it to the frontend origins you control in deployment.
- Uploaded files are held and processed in memory for a request. The hosting filesystem is not a permanent upload store.
- API cost values are estimates based on configured model rates and token counts; provider prices and plan limits can change.
- This project is an engineering/demo tool, not a medical device or a substitute for clinical judgment.

## License

No license is currently specified. Add a `LICENSE` file before distributing or reusing this project if you want to grant explicit usage rights.
