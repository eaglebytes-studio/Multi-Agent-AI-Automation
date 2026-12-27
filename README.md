# Eaglebytes Faceless Video Factory

A full-stack content automation dashboard for researching trends, writing multilingual short-form scripts, rendering Eaglebytes-branded 9:16 videos, and handing approved output to an Activepieces workflow. It uses FastAPI, React/Vite, and SQLAlchemy persistence with Neon PostgreSQL for deployment.

## Features

- **Trend research (`trend-research`)** — researches a topic for a target platform. Gemini requests Google Search grounding; live sources are reported when returned.
- **Viral Shorts discovery** — when `YOUTUBE_API_KEY` is configured, finds recent YouTube videos, filters to 60 seconds or less, and ranks by views/hour adjusted for engagement. If the key is missing or the API is unavailable/quota-limited, discovery falls back to Gemini Search grounding when Gemini is configured.
- **Content scripts (`content-script`)** — generates structured video scripts with a title, hook, scenes, caption, and hashtags, then saves them as content items.
- **Script optimization (`optimization`)** — improves a saved script for a stated goal or stronger hooks and retention, and records the model's explanation of its changes.
- **n8n publishing (`n8n-publish`)** — sends a saved content item to a configured n8n webhook using `POST` and marks it as sent after a successful response.
- **Run tracking and analytics** — records run status, input/output payloads, errors, and latency; the dashboard summarizes runs and saved content.
- **Eaglebytes video factory** — language-aware Edge neural voiceovers, portrait visuals, FFmpeg captions and watermark, and public Cloudinary upload.
- **Verified performance metrics** — jobs start at zero; an authenticated webhook/operator `PATCH` can sync views, likes, shares, comments, and reported USD earnings.
- **Bearer-token protection** — protects `/api/*` endpoints when `API_ACCESS_TOKEN` is configured. A token is required when using PostgreSQL.
- **Optional faceless-media renderer** — `auto_render: true` opts into background TTS, per-scene 9:16 images, FFmpeg assembly, and upload. Without all provider settings, the pipeline remains in `ready_for_media` and makes no media-provider calls.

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
│   ├── discovery.py       # YouTube Shorts discovery, filtering, and velocity ranking
│   ├── media_pipeline.py  # Optional speech/image/FFmpeg/upload adapters
│   ├── text_normalization.py # Provider text repair and UTF-8 normalization
│   ├── assets/            # Optional Eaglebytes watermark PNG
│   ├── main.py            # FastAPI routes, authentication, and CORS
│   ├── requirements.txt
│   ├── test_main.py       # API and integration tests
│   └── .env.example       # Backend environment template
├── frontend/
│   ├── src/
│   │   ├── App.jsx        # Dashboard
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── public/            # Optional Eaglebytes dashboard PNGs
│   ├── .env.example       # Frontend environment template
│   ├── package.json
│   └── vite.config.js
└── render.yaml            # Render Blueprint for the API
```

## API

All `/api/*` routes and `/pipeline/*` routes accept `Authorization: Bearer <API_ACCESS_TOKEN>` when a token is configured. The `/health` endpoint is public and checks database connectivity.

`GET /api/agents` returns the configured agents, `platform_flags`, and a `webhook_configured` boolean. The latter reflects whether the running process sees a non-empty `ACTIVEPIECES_WEBHOOK_URL` after trimming whitespace; the URL itself is never returned.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health and database connectivity check |
| `POST` | `/pipeline/run` | Generate and score a script hook, deduplicate the run, and optionally dispatch to Activepieces |
| `GET` | `/pipeline/runs/{run_id}` | Read the status and media URL of an asynchronous render |
| `POST` | `/pipeline/auto-produce` | Persist and run the research-to-video production job (dry-run by default; optional supported `language`) |
| `GET` | `/pipeline/auto-produce/{job_id}` | Poll an auto-production job |
| `PATCH` | `/pipeline/auto-produce/{job_id}/metrics` | Sync verified non-negative views, likes, shares, comments, and estimated USD earnings |
| `GET` | `/pipeline/auto-produce` | List recent jobs with aggregate production metrics |
| `GET` | `/api/agents` | List agents/provider configuration and read-only `ENABLE_*` platform flag booleans |
| `GET` | `/api/production-status` | Readiness booleans for research, media, storage, FFmpeg, webhook, and platform adapters |
| `POST` | `/api/agents/{agent_name}/run` | Run an agent: `trend-research`, `content-script`, `optimization`, or `n8n-publish` |
| `GET` | `/api/runs` | List agent runs; supports `limit` and `offset` |
| `GET` | `/api/content` | List saved content items; supports `limit` |
| `GET` | `/api/dashboard/stats` | Return run and content summary metrics |

Production jobs expose `views`, `likes`, `shares`, `comments`, and `estimated_earnings_usd`; all begin at `0`/`0.0`. Totals appear in `/api/dashboard/stats` and the recent-jobs response. `published` counts a production job only when its linked pipeline run is confirmed as `posted` or has an external post ID. The backend never estimates audience metrics or earnings. A publishing workflow can send actual analytics using:

```http
PATCH /pipeline/auto-produce/42/metrics
Authorization: Bearer <API_ACCESS_TOKEN>
Content-Type: application/json
```

```json
{
  "views": 1200,
  "likes": 95,
  "shares": 14,
  "comments": 7,
  "estimated_earnings_usd": 3.25
}
```

Only provided non-negative fields are updated; an empty patch is rejected. This endpoint uses the same bearer authentication as the production-job routes.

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
| `YOUTUBE_API_KEY` | No | YouTube Data API v3 key for recent Shorts discovery and engagement-velocity ranking. If unset or unavailable, Gemini grounding is used when configured. |
| `N8N_WEBHOOK_URL` | For publishing | Production webhook URL from the n8n Webhook node. Keep it secret. |
| `ACTIVEPIECES_WEBHOOK_URL` | No | Optional webhook for `/pipeline/run`; a request's `webhook_url` overrides it. |
| `ENABLE_YT` | No | Enable `YouTube Shorts` pipeline runs; Render Blueprint sets this to `true`, while the local `.env.example` defaults to `false`. |
| `ENABLE_IG` | No | Enable `Instagram Reels` pipeline runs; Render Blueprint sets this to `true`, while the local `.env.example` defaults to `false`. |
| `ENABLE_FB` | No | Enable `Facebook` pipeline runs; Render Blueprint sets this to `true`, while the local `.env.example` defaults to `false`. |
| `MEDIA_TTS_URL` / `MEDIA_TTS_API_KEY` | No | TTS adapter endpoint and bearer key. |
| `TTS_PROVIDER` | No | Set to `edge` to use the built-in Edge TTS adapter when `MEDIA_TTS_*` is not configured. |
| `TTS_EDGE_VOICE` | No | Optional Edge TTS voice; defaults to `en-US-AriaNeural`. |
| `WATERMARK_TEXT` | No | Fixed burned-in brand text: `Eaglebytes`. The renderer ignores other values. |
| `WATERMARK_IMAGE_PATH` | No | Fixed video logo: `backend/assets/eaglebytes-logo-dark.png`; other paths are ignored. |
| `WATERMARK_POSITION` | No | `top-right` by default; also supports `top-left`, `bottom-left`, and `bottom-right`. |
| `WATERMARK_OPACITY` | No | Watermark alpha from `0` to `1`; defaults to `0.8`. |
| `MEDIA_VISUAL_URL` / `MEDIA_VISUAL_API_KEY` | No | 9:16 scene-image adapter endpoint and bearer key. |
| `VIDEO_PROVIDER` | No | `auto` by default: uses Coverr first, allows Runway fallback only when explicitly enabled; supports `coverr` or `runway` to select directly. |
| `COVERR_API_KEY` | No | Coverr stock video API key for moving scene clips. |
| `RUNWAYML_API_SECRET` / `RUNWAY_FALLBACK` | No | Runway text-to-video API secret and opt-in Coverr fallback flag; Runway is otherwise used only with `VIDEO_PROVIDER=runway`. |
| `VIDEO_GEN_URL` / `VIDEO_GEN_API_KEY` | No | Optional generic scene-video API; when configured, returns raw MP4 bytes or JSON containing an HTTPS `video_url`. |
| `PEXELS_API_KEY` | No | Built-in portrait stock-photo fallback when generic visuals/video are not configured. |
| `UNSPLASH_ACCESS_KEY` | No | Built-in portrait stock-photo fallback after Pexels when generic visuals/video are not configured. |
| `CLOUDINARY_URL` or `CLOUDINARY_CLOUD_NAME` / `CLOUDINARY_API_KEY` / `CLOUDINARY_API_SECRET` | No | Preferred public MP4 storage adapter. |
| `MEDIA_UPLOAD_URL` / `MEDIA_UPLOAD_API_KEY` | No | Legacy media upload endpoint and bearer key; must return a public HTTPS URL. |
| `FFMPEG_BIN` | No | FFmpeg executable path; defaults to `ffmpeg`. |
| `VIDEO_WIDTH` / `VIDEO_HEIGHT` | No | Short-form 9:16 output dimensions; default to 720x1280, must be even dimensions, and cannot exceed 1080x1920. |
| `FFMPEG_TIMEOUT_SECONDS` | No | Maximum time per encode attempt; defaults to 300 seconds and accepts 1–1800, but must be less than `PRODUCTION_JOB_STALE_SECONDS` so the job reaper does not interrupt an active encode. If an image-watermark attempt fails or times out, the renderer retries once using the Eaglebytes text watermark. |
| `PRODUCTION_JOB_STALE_SECONDS` | No | Timeout for active production jobs without a progress heartbeat; defaults to 600 seconds. Jobs left active at process startup are marked interrupted immediately. |
| `CORS_ORIGINS` | For deployed frontend | Comma-separated allowed frontend origins, including the Vercel deployment URL and optionally `http://localhost:5173`. |

`POST /pipeline/run` requires `topic`, `platform`, and `idempotency_key`; `dry_run` defaults to `true`. `media_url` and `publish_at` are optional. Hooks are regenerated up to two times if their rubric score is below 70. Runs are deduplicated by idempotency key and normalized topic hash. A low-scoring hook is never dispatched. When media is missing and `auto_render` is false (the default), the script and SEO package are still generated and the response reports `dispatch_status: "ready_for_media"`. Set `auto_render: true` to queue rendering only when every media provider is configured; it returns `dispatch_status: "rendering"` and can be polled at `/pipeline/runs/{run_id}`. An explicit `media_url` bypasses rendering. Dispatch also requires the platform's `ENABLE_*` flag and an Activepieces webhook URL. `dry_run` is passed through to the workflow; the workflow must check it before any external publishing.

Example pipeline request:

```json
{
  "topic": "beginner home gardening",
  "platform": "Instagram Reels",
  "idempotency_key": "gardening-reels-2026-01",
  "media_url": "https://media.example/gardening.mp4",
  "publish_at": "2026-01-15T10:00:00-05:00",
  "dry_run": true,
  "auto_render": false
}
```

Viral discovery is advisory: ranked reference metadata and, when available, Gemini-grounded pattern notes are passed to script generation. The prompt requires an original concept and wording rather than copying titles, dialogue, scene text, or claims.

### End-to-end auto-production

`POST /pipeline/auto-produce` accepts `niche`, `platform`, optional `language`, `idempotency_key` and `publish_at`, and `dry_run` (default `true`). Supported voiceover languages are `en-US`, `hi-IN`, `bn-IN`, `es-ES`, `fr-FR`, and `pt-BR`. Omitting `language` follows the language prefix configured by `TTS_EDGE_VOICE`, or defaults to `en-US` / `en-US-AriaNeural`. Edge voices are selected per language; a configured `TTS_EDGE_VOICE` is used when it matches the selected language. It persists a job before scheduling research, script/storyboard generation, media assembly, storage upload, and—only for live mode—the existing Activepieces pipeline handoff. Poll the returned job ID at `GET /pipeline/auto-produce/{job_id}`; each job response includes language, metrics, `current_stage`, `stage_updated_at`, and `updated_at`. Authenticated `GET /pipeline/auto-produce?limit=25` returns recent jobs (limit 1–100) plus aggregate `totals`. `GET /api/production-status` reports configuration readiness without returning credentials.

Built-in Edge voice defaults are `en-US-AriaNeural`, `hi-IN-SwaraNeural`, `bn-IN-TanishaaNeural`, `es-ES-ElviraNeural`, `fr-FR-DeniseNeural`, and `pt-BR-FranciscaNeural`. Set `TTS_EDGE_VOICE` to use a different neural voice for its matching language.

Dry-run is deliberately side-effect-free: it uses mock research and script providers, simulates render/upload with a non-publishable `https://dry-run.invalid/...mp4` URL, and does not create a `pipeline_runs` record or call Activepieces. Live mode must be explicitly requested with `dry_run: false`; before queuing it requires the selected platform flag, the Activepieces webhook, configured TTS plus visuals or video generation, a public-storage adapter, and FFmpeg. Live mode may publish through Activepieces. The React dashboard defaults to Dry Run, shows provider/platform readiness, tracks the job stages, and polls with bounded retry backoff. Production research and script generation cap Gemini calls at two attempts per prompt, with a short bounded backoff on HTTP 429/503 before falling back to the configured Groq provider. Edge TTS, Unsplash, FFmpeg, and storage steps have explicit timeouts and update stage heartbeats. Execution uses in-process FastAPI `BackgroundTasks`; startup recovery marks all active jobs interrupted by a restart as failed, while the periodic stale-job reaper fails jobs with no progress heartbeat after `PRODUCTION_JOB_STALE_SECONDS` (default 600). Use a durable worker queue if jobs must resume after restarts.

For the simplest live-provider setup, use Cloudinary, built-in Edge TTS, and Unsplash portrait photos (or Pexels if available). No custom HTTP wrapper services are needed. For the Eaglebytes mark, place the dark transparent PNG at both `backend/assets/eaglebytes-logo-dark.png` (renderer) and `frontend/public/eaglebytes-logo-dark.png` (dashboard). The dashboard uses `/eaglebytes-logo-dark.png` in its header and watermark preview; it displays a letter fallback if the optional file is absent. A light mark can be added as `frontend/public/eaglebytes-logo-light.png` for future light-surface uses. The video renderer uses only `backend/assets/eaglebytes-logo-dark.png`; when that file is missing or its overlay fails, its drawtext fallback is fixed to `Eaglebytes`. Other image/text overrides are ignored so automation tool names cannot become video branding.

```dotenv
# Public video storage (preferred)
CLOUDINARY_URL=cloudinary://<api_key>:<api_secret>@<cloud_name>

# Built-in online TTS; no separate TTS key
TTS_PROVIDER=edge
TTS_EDGE_VOICE=en-US-AriaNeural

# Choose one portrait stock-photo provider:
UNSPLASH_ACCESS_KEY=<your-unsplash-access-key>
# Or PEXELS_API_KEY=<your-pexels-api-key>
```

In Render → Environment, set `CLOUDINARY_URL`, `TTS_PROVIDER=edge`, and either `UNSPLASH_ACCESS_KEY` or `PEXELS_API_KEY`; `TTS_EDGE_VOICE` is optional and defaults to `en-US-AriaNeural`. Get credentials from those providers; never commit them. `CLOUDINARY_URL` can instead be replaced by all three of `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET`, or by the legacy `MEDIA_UPLOAD_URL` / `MEDIA_UPLOAD_API_KEY` pair.

The generic HTTP adapters remain supported and take priority over built-ins when their complete credential pairs are configured: `MEDIA_TTS_URL` / `MEDIA_TTS_API_KEY` precedes Edge TTS; `VIDEO_GEN_URL` / `VIDEO_GEN_API_KEY` precedes `MEDIA_VISUAL_URL` / `MEDIA_VISUAL_API_KEY`, which precedes Pexels and then Unsplash. If both stock-photo keys are set, Pexels is selected first. Stock-photo keys are optional when a generic visual/video adapter is configured. The Render Blueprint declares the optional values with `sync: false`. Authenticated `GET /api/production-status` reports selected adapter names and a `missing` array without exposing secrets; live-mode 503 responses return the same missing configuration structure alongside `detail`.

After setting the values and redeploying, check authenticated `GET /api/production-status`. `storage_configured`, `tts_configured`, `visuals_configured`, the matching `pexels_configured` or `unsplash_configured` boolean, and `production_configured` should be true (assuming research, FFmpeg, webhook, and the selected platform flag are also ready). `video_gen_configured` correctly remains false unless the generic video adapter is configured. Edge TTS requires outbound connectivity to its online service; Unsplash uses its API key to search and retrieve portrait stock photos.

Example safe request:

```json
{
  "niche": "beginner home gardening",
  "platform": "Instagram Reels",
  "idempotency_key": "gardening-auto-demo-001",
  "dry_run": true
}
```

### Optional media renderer

For the backwards-compatible `/pipeline/run` endpoint, rendering remains opt-in via `auto_render`; its existing explicit `media_url` request flow is unchanged. The new `/pipeline/auto-produce` endpoint supports these media sources:

- TTS endpoint: `POST` JSON `{"text":"...","format":"wav"}`; return raw audio bytes or JSON with an HTTPS `audio_url`.
- Visual endpoint: `POST` JSON `{"prompt":"...","aspect_ratio":"9:16","format":"png"}` per scene; return raw image bytes or JSON with an HTTPS `image_url`.
- Optional generic video endpoint (`VIDEO_GEN_URL` / `VIDEO_GEN_API_KEY`): `POST` per-scene JSON with the visual prompt, 9:16 aspect ratio, MP4 format, and duration; return raw video bytes or JSON with an HTTPS `video_url`.
- Built-in fallback TTS (`TTS_PROVIDER=edge`) writes MP3 narration using `TTS_EDGE_VOICE`; FFmpeg muxes it with the scene visuals.
- Built-in Pexels (`PEXELS_API_KEY`) and Unsplash (`UNSPLASH_ACCESS_KEY`) fallbacks search portrait stock photos per scene; Pexels is chosen first if both are configured. Unsplash uses `Authorization: Client-ID` and records the selected photo's download through its API before fetching the image. Unsplash retries empty portrait searches with a short keyword query, accepts landscape/square results for FFmpeg center-crop and Ken Burns motion, and creates a dark fallback frame when no usable photo is available; the final compositor applies the single Eaglebytes watermark. FFmpeg crops/scales short-form stock photos to the configured 9:16 resolution. Configured generic HTTP visual/video adapters take priority.
- Cloudinary uploads use `CLOUDINARY_URL` or the explicit cloud-name/key/secret triplet and must return a direct public HTTPS `.mp4`. The legacy `MEDIA_UPLOAD_URL` endpoint accepts a multipart file and must return a public HTTPS `media_url` or `url`.

The renderer builds an H.264 FFmpeg composition for short-form video at 720x1280 by default, configurable with `VIDEO_WIDTH` and `VIDEO_HEIGHT` up to 1080x1920. It includes centered high-contrast captions in a lower safe-zone, one Eaglebytes watermark pass (220px image overlay or drawtext fallback with safe 48px margins), and a 30–45 second target duration. Landscape episodes and films remain 1920x1080. Encoding uses `ultrafast`, CRF 27, `fastdecode`, one thread, 24 fps, and `yuv420p`; short-form output also has a 2.5 Mbps maximum bitrate, with `+faststart`. Watermark temp files are cleaned with the render workspace. `FFMPEG_BIN` selects the executable; `FFMPEG_TIMEOUT_SECONDS` bounds each encode attempt, defaults to 300 seconds, and must be lower than `PRODUCTION_JOB_STALE_SECONDS`. A failed image-overlay encode is retried once with the Eaglebytes text mark and refreshes the job heartbeat before retrying; timeout diagnostics include elapsed time and the FFmpeg stderr tail in the render-agent trace. `render.yaml` fixes the watermark text and image path to Eaglebytes and marks optional credential, timeout, position, and opacity values as `sync: false`.

Generated scripts include a roughly three-second hook (at most 12 words), an 80–110-word loopable voiceover, 9:16 B-roll prompts, on-screen captions, an SEO title under 40 characters, a description, `#Shorts` plus 3–5 additional hashtags, and a pinned comment. Normalization warnings are returned in `script.normalization_warnings` when safe defaults or truncation were needed.

When dispatch is eligible, the Activepieces Catch Webhook receives this JSON (UTC timestamps use ISO 8601 with `Z`; absent `publish_at` is `null`):

```json
{
  "content_item_id": 42,
  "idempotency_key": "client-run-001",
  "topic_hash": "sha256-hex-digest",
  "title": "Simple Garden Trick",
  "description": "A practical gardening tip.",
  "hashtags": ["#Shorts", "#gardening", "#plants", "#beginner"],
  "media_url": "https://media.example/video.mp4",
  "platform": "YouTube Shorts",
  "publish_at": "2026-12-25T04:30:00Z",
  "pinned_comment": "What will you grow?",
  "status": "pending",
  "hook_score": 100,
  "dry_run": true,
  "video_url": "https://media.example/video.mp4",
  "external_post_id": null,
  "script": {
    "title": "Simple Garden Trick",
    "hook": "Save 20% with this simple garden trick",
    "hook_duration_seconds": 3,
    "voiceover": "An 80-110 word loopable narration.",
    "scenes": [
      {
        "visual": "Vertical 9:16 B-roll prompt",
        "voiceover": "Scene narration",
        "on_screen_caption": "Readable short caption",
        "aspect_ratio": "9:16"
      }
    ],
    "description": "A practical gardening tip.",
    "hashtags": ["#Shorts", "#gardening", "#plants", "#beginner"],
    "pinned_comment": "What will you grow?",
    "caption": "A practical gardening tip.",
    "normalization_warnings": []
  }
}
```

The top-level fields `title`, `description`, `hashtags`, `media_url`, `platform`, and `publish_at` are the flat publishing contract. Existing run identifiers, status fields, video URL alias, and nested `script` remain available for backward compatibility.

### Activepieces Router mapping and safety

Keep the Router's `dry_run == false` condition enabled on every platform branch, in addition to matching the exact `platform` value:

| Branch | Map these payload fields |
| --- | --- |
| YouTube Shorts | `title`, `description`, `hashtags`, `media_url`, `publish_at` |
| Instagram Reels | `media_url`, `description` as the caption, `hashtags` |
| Facebook Pages | `media_url`, `description`, `title` |

FastAPI passes `dry_run` through to Activepieces; it does not use that flag to suppress an otherwise eligible webhook call. FastAPI does skip the webhook when `media_url` is missing, and this helper's default dry-run mode omits `media_url` for that reason. The Activepieces Router guard remains essential for any caller that sends media with `dry_run: true`.

Run the helper from the repository root with a topic and platform. It prompts for `API_ACCESS_TOKEN` using hidden input, generates an idempotency key if omitted, and defaults to dry-run without media. Explicit live mode first checks authenticated `GET /api/agents` and stops before `POST /pipeline/run` unless `webhook_configured` is `true`; a blocked preflight prints the target URI and `platform_flags`:

```powershell
.\backend\scripts\test_live_publish.ps1 -Platform "Instagram Reels" -Topic "Fresh herbs in a sunny window"
```

To intentionally use live mode later, pass `-DryRun:$false` and a real, directly reachable HTTPS `.mp4` `-MediaUrl`; the helper rejects obvious placeholder strings/domains before making a request. This can result in an Activepieces webhook request and publishing if its branch is enabled. Repeated normalized topics are deduplicated even when the idempotency key is new.

`-AllowUnconfiguredWebhook` is an explicit troubleshooting override for the preflight only. It defaults to off; when enabled it may submit a pipeline run despite the diagnostic reporting no webhook, which can create another skipped run. It does not configure the webhook.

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
- `YOUTUBE_API_KEY` for YouTube Data API discovery (optional; Gemini grounding remains the fallback).
- For the recommended live auto-production setup, `CLOUDINARY_URL`, `TTS_PROVIDER=edge`, and `PEXELS_API_KEY`, plus an installed FFmpeg executable. Generic `MEDIA_TTS_*`, `MEDIA_VISUAL_*`, `VIDEO_GEN_*`, Cloudinary credential-trio, and legacy `MEDIA_UPLOAD_*` adapters remain supported alternatives.
- `N8N_WEBHOOK_URL` if publishing through n8n.
- `API_ACCESS_TOKEN` to a strong random token.
- `CORS_ORIGINS` to the exact Vercel frontend origin(s), comma-separated.

The Blueprint also declares the supported environment variables and generates an API access token. After deployment, verify `https://<render-service>.onrender.com/health` returns a healthy response.

### 3. Deploy the dashboard to Vercel

Import the repository into Vercel and set the project root directory to `frontend`. Use the Vite defaults: build command `npm run build` and output directory `dist`. Set the `VITE_API_BASE_URL` environment variable to the Render API origin, then deploy or redeploy so the variable is included in the frontend build.

Ensure Render's `CORS_ORIGINS` includes the deployed Vercel origin. Open the dashboard and enter the backend `API_ACCESS_TOKEN` to connect.

### 4. Configure n8n (optional)

Create an n8n Webhook node that accepts `POST`, activate the workflow, and set its production webhook URL as the Render `N8N_WEBHOOK_URL`. Use the dashboard's **Send to n8n** agent with a saved content item to test delivery.
