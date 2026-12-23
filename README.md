# Multi-Agent AI Automation

A full-stack content automation dashboard for researching trends, generating and improving video scripts, and sending saved content to an n8n workflow. The application uses a FastAPI API, a React dashboard built with Vite, and SQLAlchemy persistence with Neon PostgreSQL for deployment.

## Features

- **Trend research (`trend-research`)** — researches a topic for a target platform. Gemini requests Google Search grounding; live sources are reported when returned.
- **Content scripts (`content-script`)** — generates structured video scripts with a title, hook, scenes, caption, and hashtags, then saves them as content items.
- **Script optimization (`optimization`)** — improves a saved script for a stated goal or stronger hooks and retention, and records the model's explanation of its changes.
- **n8n publishing (`n8n-publish`)** — sends a saved content item to a configured n8n webhook using `POST` and marks it as sent after a successful response.
- **Run tracking and analytics** — records run status, input/output payloads, errors, and latency; the dashboard summarizes runs and saved content.
- **Bearer-token protection** — protects `/api/*` endpoints when `API_ACCESS_TOKEN` is configured. A token is required when using PostgreSQL.

Gemini is preferred when both LLM keys are configured; Groq is used otherwise. Configure at least one provider to run the research, script, and optimization agents.

## Tech stack

| Area | Technologies |
| --- | --- |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, HTTPX |
| Database | PostgreSQL on Neon; SQLite is the local development default when `DATABASE_URL` is unset |
| Frontend | React, Vite |
| AI providers | Gemini or Groq |
| Workflow automation | n8n webhook |
| Deployment | Render (API), Vercel (dashboard) |

## Project structure

```text
.
├── backend/
│   ├── agents.py          # Gemini/Groq agent calls and n8n integration
│   ├── db.py              # SQLAlchemy models, engine, and sessions
│   ├── main.py            # FastAPI routes, authentication, and CORS
│   ├── requirements.txt
│   ├── test_main.py       # API and integration tests
│   └── .env.example       # Backend environment template
├── frontend/
│   ├── src/
│   │   ├── App.jsx        # Dashboard
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── .env.example       # Frontend environment template
│   ├── package.json
│   └── vite.config.js
└── render.yaml            # Render Blueprint for the API
```

## API

All `/api/*` routes and `/pipeline/run` accept `Authorization: Bearer <API_ACCESS_TOKEN>` when a token is configured. The `/health` endpoint is public and checks database connectivity.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health and database connectivity check |
| `POST` | `/pipeline/run` | Generate and score a script hook, deduplicate the run, and optionally dispatch to Activepieces |
| `GET` | `/api/agents` | List agents and whether their required provider or webhook is configured |
| `POST` | `/api/agents/{agent_name}/run` | Run an agent: `trend-research`, `content-script`, `optimization`, or `n8n-publish` |
| `GET` | `/api/runs` | List agent runs; supports `limit` and `offset` |
| `GET` | `/api/content` | List saved content items; supports `limit` |
| `GET` | `/api/dashboard/stats` | Return run and content summary metrics |

Example request for research or script generation:

```json
{
  "topic": "beginner home gardening",
  "platform": "Instagram Reels"
}
```

Optimization and publishing runs require a saved content item's ID. Optimization also accepts an optional `topic` value as its improvement goal:

```json
{
  "content_item_id": 12,
  "topic": "Make the opening more compelling"
}
```

## Local development

### Backend

Python 3.10+ is recommended. From the repository root, create and activate a virtual environment, then install the backend dependencies:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set at least one LLM provider key and an `API_ACCESS_TOKEN` in `backend/.env`, then start the API:

```powershell
Set-Location backend; python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at `http://localhost:8000`; its interactive documentation is at `http://localhost:8000/docs`. Without `DATABASE_URL`, local development uses `backend/app.db`. To use Neon locally, set `DATABASE_URL` to a PostgreSQL connection string instead.

### Frontend

In another terminal:

```powershell
cd frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

Open the Vite URL printed in the terminal (by default `http://localhost:5173`). Set `VITE_API_BASE_URL` to the backend origin; it defaults to `http://localhost:8000` during Vite development. Enter the configured API access token in the dashboard to connect to a token-protected backend.

To create a production frontend bundle, run `npm run build` from `frontend/`; Vite writes it to `frontend/dist`.

### Tests

Run the backend API and integration tests from `backend/`:

```powershell
python test_main.py
```

The test script uses a temporary SQLite database by default and stubs outbound provider and webhook requests. If `TEST_DATABASE_URL` is set, the tests use that database and drop the application's tables; never point it at a production or shared database.

## Environment variables

### Backend (`backend/.env`)

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | In production | PostgreSQL connection string from Neon. If omitted outside Render, the backend uses local SQLite. |
| `API_ACCESS_TOKEN` | In production / with PostgreSQL | Bearer token that protects all `/api/*` endpoints. Use a long, unique random value. |
| `GEMINI_API_KEY` | One provider key required | Gemini API key. Gemini is selected when both provider keys are set and enables Google Search grounding for trend research. |
| `GROQ_API_KEY` | One provider key required | Groq API key, used when Gemini is not configured. |
| `GEMINI_MODEL` | No | Optional Gemini model override. |
| `GROQ_MODEL` | No | Optional Groq model override. |
| `N8N_WEBHOOK_URL` | For publishing | Production webhook URL from the n8n Webhook node. Keep it secret. |
| `ACTIVEPIECES_WEBHOOK_URL` | No | Optional webhook for `/pipeline/run`; a request's `webhook_url` overrides it. |
| `ENABLE_YT` | No | Enable `YouTube Shorts` pipeline runs; defaults to `false`. |
| `ENABLE_IG` | No | Enable `Instagram Reels` pipeline runs; defaults to `false`. |
| `ENABLE_FB` | No | Enable `Facebook` pipeline runs; defaults to `false`. |
| `CORS_ORIGINS` | For deployed frontend | Comma-separated allowed frontend origins, including the Vercel deployment URL and optionally `http://localhost:5173`. |

`POST /pipeline/run` requires `topic`, `platform`, and `idempotency_key`; `dry_run` defaults to `true`. Hooks are regenerated up to two times if their rubric score is below 70. Runs are deduplicated by idempotency key and normalized topic hash. An enabled platform can dispatch the run to Activepieces even in dry-run mode; pass `dry_run` through in the workflow to prevent external social publishing.

Generate a token with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### Frontend (`frontend/.env`)

| Variable | Required | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | For production builds | Backend base URL, without a trailing slash (for example, the Render service URL). Locally, Vite defaults to `http://localhost:8000`. |

Only put public configuration such as the API base URL in frontend variables. Never put API tokens, provider keys, or the n8n webhook URL in the frontend.

## Deployment

### 1. Create a Neon database

Create a PostgreSQL project in Neon and copy its connection string. Keep the connection string private. Configure it as `DATABASE_URL` for the Render backend. The backend creates its tables on startup.

### 2. Deploy the API to Render

Connect the repository to Render and create a Blueprint from `render.yaml`. The Blueprint configures the `backend/` root, installs `backend/requirements.txt`, starts Uvicorn, and checks `/health`.

In the Render service environment, set:

- `DATABASE_URL` to the Neon connection string.
- `GEMINI_API_KEY` and/or `GROQ_API_KEY`.
- `N8N_WEBHOOK_URL` if publishing through n8n.
- `API_ACCESS_TOKEN` to a strong random token.
- `CORS_ORIGINS` to the exact Vercel frontend origin(s), comma-separated.

The Blueprint also declares the supported environment variables and generates an API access token. After deployment, verify `https://<render-service>.onrender.com/health` returns a healthy response.

### 3. Deploy the dashboard to Vercel

Import the repository into Vercel and set the project root directory to `frontend`. Use the Vite defaults: build command `npm run build` and output directory `dist`. Set the `VITE_API_BASE_URL` environment variable to the Render API origin, then deploy or redeploy so the variable is included in the frontend build.

Ensure Render's `CORS_ORIGINS` includes the deployed Vercel origin. Open the dashboard and enter the backend `API_ACCESS_TOKEN` to connect.

### 4. Configure n8n (optional)

Create an n8n Webhook node that accepts `POST`, activate the workflow, and set its production webhook URL as the Render `N8N_WEBHOOK_URL`. Use the dashboard's **Send to n8n** agent with a saved content item to test delivery.
