# Project Memory

## 1. Project Overview
- **Goal:** Full-stack multi-agent content automation dashboard for researching trends, generating and optimizing scripts, and coordinating publishing workflows.
- **Live frontend:** https://multi-agent-ai-automation.vercel.app/
- **Backend:** Render web service; see `render.yaml` for deployment configuration.

## 2. Tech Stack & Environment
- **OS / Shell:** Windows / PowerShell
- **Frontend:** React + Vite (JavaScript)
- **Backend:** Python + FastAPI
- **Database:** Neon PostgreSQL for the main application; SQLite is also supported by the backend, including pipeline-run storage.
- **Automation:** Activepieces webhook workflow
- **Commands:**
  - Frontend dev: `cd frontend; npm run dev`
  - Frontend build: `cd frontend; npm run build`
  - Backend dev (from `backend`): `python -m uvicorn main:app --reload`
  - Backend integration test (from `backend`): `python test_main.py`

## 3. Folder Structure & Key Files
- `backend/agents.py` — LLM and outbound integration logic.
- `backend/discovery.py` — YouTube Shorts discovery, duration/date filtering, and velocity ranking.
- `backend/media_pipeline.py` — Opt-in TTS, per-scene image, FFmpeg, and upload adapters.
- `backend/db.py` — SQLAlchemy models and database configuration.
- `backend/main.py` — FastAPI routes, authentication, CORS, health check, and pipeline endpoint.
- `backend/test_main.py` — API/integration test script.
- `frontend/src/` — React dashboard.
- `render.yaml` — Render backend configuration.

## 4. Completed Features
- [x] React/Vite command-center dashboard and deployment configuration.
- [x] FastAPI agent and dashboard API, with database persistence.
- [x] `POST /pipeline/run` with SQLite idempotency and topic deduplication, hook scoring/retries, short-form script/SEO normalization, dry-run default, platform flags, and gated Activepieces dispatch.
- [x] YouTube Shorts discovery with recent-window/60-second filtering and views-per-hour/engagement ranking; Gemini grounding fallback on missing key, quota, or discovery errors.
- [x] Optional `auto_render` background path with swappable HTTP TTS/visual/upload adapters and a 1080x1920 FFmpeg command builder. Rendering is disabled unless opted in and all media endpoints/keys are configured; explicit `media_url` bypasses rendering.
- [x] Authenticated `GET /pipeline/runs/{run_id}` for async render status and resulting media URL.
- [x] Authenticated `GET /api/agents` exposes boolean `platform_flags` alongside agent configuration.
- [x] Activepieces draft has a Router with `dry_run == false` and platform conditions for Facebook, Instagram Reels, and YouTube Shorts.
- [x] Existing Facebook, Instagram, and YouTube publishing steps are skipped; workflow remains unpublished.

## 5. Current Task & Exact State
- **Working on:** Preparing all three platform routes in the Render Blueprint while keeping actual publishing gated until the Activepieces actions and media mappings are verified.
- **Last code changes:** Set `ENABLE_YT`, `ENABLE_IG`, and `ENABLE_FB` to `"true"` in `render.yaml`; documented that Blueprint choice in `README.md`. Local `.env.example` flags remain false. Authenticated `/api/agents` reports runtime `platform_flags`; frontend accepts both the prior list and current response envelope.
- **Research scope:** Existing trend research can use Gemini Google Search grounding and cites grounded sources when returned, but it does not discover/rank viral videos from social platforms.
- **Activepieces state:** The rotated Facebook Pages connection is authorized and replaced the old connection in the draft. The older Facebook Page ID `1363211850213764` is not in the rotated connection's Page list. Router branches still have no verified publishing actions; Instagram Page selection is unverified; YouTube's current action is not a video-upload action. Workflow remains unpublished, publishing steps remain skipped, and no workflow test/post was made.
- **Platform-flag configuration:** `backend/main.py` maps Instagram Reels/YouTube Shorts/Facebook to `ENABLE_IG`/`ENABLE_YT`/`ENABLE_FB`; `_enabled_platform` treats only trimmed, case-insensitive `1`, `true`, `yes`, or `on` as enabled, with missing/other values false. `render.yaml` now sets all three flags true; local `.env.example` keeps all false. These Blueprint values are intentional source-of-truth settings and can supersede conflicting dashboard edits on sync. Authenticated `GET /api/agents` exposes the booleans without secrets; `/health` remains a public database check. This repository change does not itself deploy to Render.
- **Credential note:** A legacy Facebook Page field briefly exposed its stored access token in a UI snapshot during inspection. The draft field was rewritten to contain only the Page ID. Do not reuse the exposed token; revoke/reconnect the affected Facebook connection if that old token is still active. Never put secrets in this file or chat.
- **Credential status:** Meta App Secret rotation is complete. Never put secrets in this file or chat.

## Activepieces Webhook JSON Schema
```json
{
  "content_item_id": "integer",
  "idempotency_key": "string",
  "topic_hash": "64-character SHA-256 hex string",
  "title": "string (SEO title, under 40 characters)",
  "description": "string",
  "hashtags": ["#Shorts", "3-5 additional hashtags"],
  "media_url": "string (non-empty public media URL)",
  "platform": "Instagram Reels | YouTube Shorts | Facebook",
  "publish_at": "UTC ISO-8601 string or null",
  "pinned_comment": "string",
  "status": "pending",
  "hook_score": "integer",
  "dry_run": "boolean",
  "video_url": "same URL as media_url (legacy alias)",
  "external_post_id": null,
  "script": {
    "title": "string",
    "hook": "string (about 3 seconds, at most 12 words)",
    "hook_duration_seconds": 3,
    "voiceover": "string (80-110 words, loopable)",
    "scenes": [
      {
        "visual": "string (vertical 9:16 B-roll prompt)",
        "voiceover": "string",
        "on_screen_caption": "string",
        "aspect_ratio": "9:16"
      }
    ],
    "description": "string",
    "hashtags": ["#Shorts", "3-5 additional hashtags"],
    "pinned_comment": "string",
    "caption": "string",
    "normalization_warnings": ["string"]
  }
}
```
Dispatch only occurs when the hook score is at least 70, a non-empty `media_url` is provided, the platform's `ENABLE_*` flag is true, and `ACTIVEPIECES_WEBHOOK_URL` (or request `webhook_url`) is configured. Otherwise the response includes `dispatch_status` and `dispatch_reason`; a valid script without media returns `ready_for_media`.

## Discovery and Media Pipeline Architecture
- YouTube Data API v3 uses `YOUTUBE_API_KEY`, searches the last 7 days, filters detail results to <=60 seconds, and ranks by `views_per_hour * (1 + engagement_ratio)`, where engagement is `(likes + comments) / views`. References include `video_id`, title, Shorts URL, channel, views, publication time, velocity score, and an originality-focused `angle_summary`.
- Missing YouTube credentials, HTTP 403/429 quota/access responses, and discovery failures fall back to Gemini Google Search grounding when `GEMINI_API_KEY` is configured. Otherwise discovery returns an empty result without blocking the existing agent.
- `auto_render` defaults to false. When true and fully configured, `/pipeline/run` queues FastAPI background work and sets the run to `rendering`; poll `GET /pipeline/runs/{run_id}`. TTS accepts JSON `{text, format:"wav"}`; scene-image generation accepts `{prompt, aspect_ratio:"9:16", format:"png"}`; adapters may return raw bytes or JSON with `audio_url`/`image_url`. The upload adapter receives multipart `file`, `title`, and `content_type`, and must return `media_url` or `url` using HTTPS.
- Required optional media settings: `MEDIA_TTS_URL`, `MEDIA_TTS_API_KEY`, `MEDIA_VISUAL_URL`, `MEDIA_VISUAL_API_KEY`, `MEDIA_UPLOAD_URL`, and `MEDIA_UPLOAD_API_KEY`. `FFMPEG_BIN` defaults to `ffmpeg`; an FFmpeg executable must be installed in the runtime. Missing settings return `ready_for_media` without provider calls. The background work is in-process, not durable across service restarts.
- The final Activepieces payload schema above is unchanged; auto-rendered media populates the existing flat `media_url`/`video_url` fields and retains the nested `script`.

## Uncommitted Changes
- `backend/agents.py` — Expands script prompting and normalizes required hook, narration, 9:16 scenes, captions, SEO metadata, hashtags, and pinned comment; defaults/truncations are recorded in `normalization_warnings`.
- `backend/main.py` — Adds optional `media_url`/`publish_at`, UTC serialization, response dispatch state/reason, delivery gates, the deployed Vercel origin in default CORS, and authenticated platform flag diagnostics in `/api/agents`.
- `backend/test_main.py` — Covers normalized scripts, flat/nested webhook contract, scheduling, idempotency, hook-failure no-dispatch, missing/blank media, deployed Vercel CORS, and `/api/agents` auth/flag values with normalized truthy and false strings.
- `frontend/src/App.jsx` — Supports both the prior `/api/agents` list response and the new `{agents, platform_flags}` envelope.
- `backend/.env.example`, `render.yaml`, `README.md` — Declare Activepieces/platform settings, set all Render Blueprint platform flags true while keeping local defaults false, and document the runtime response/config choice.
- `backend/scripts/smoke_test_render.ps1` — Accepts `-BaseUrl`, `-Topic`, `-Platform`, `-IdempotencyKey`, and `-Fresh`. With `-Fresh`, it appends a random suffix to both topic and key; it always sends `dry_run=true`, `auto_render=false`, and no `media_url`, then checks the saved content and dispatch status.
- **Prior Render result:** The fixed-key smoke request returned HTTP 200 but was deduplicated to `run_id=1` (`render-smoke-ig-001`, `hook_score=0`, `status=failed`); that result did not validate script generation.
- **Current test status:** After the Blueprint/documentation update, `py -3 test_main.py` passes (`OK sqlite pysqlite`) and `git diff --check` passes. Earlier `npm run build` in `frontend/` also passed. After commit `b56fca5` was deployed, authenticated `GET /api/agents` returned `ENABLE_IG=true`, `ENABLE_YT=false`, and `ENABLE_FB=false`. One fresh live smoke request returned HTTP 200 with `run_id=7`, `deduplicated=false`, `hook_score=75`, `retries_used=0`, `dry_run=true`, `dispatch_status=ready_for_media`, and `webhook_dispatched=false`; content item 6 was saved. All hook, script/SEO, scene, hashtag, and no-dispatch checks passed. The new Blueprint flags have not been deployed or verified live. No Activepieces request or live post was made.

## 6. Decisions & Rules (Do Not Break)
- Keep existing FastAPI routes and database behavior compatible.
- Keep `dry_run` defaulting to true and require a non-empty media URL before dispatch. Render Blueprint now enables all three platform flags; local `.env.example` still defaults all flags false. The Activepieces workflow remains unpublished and must enforce its dry-run guard.
- Ensure the Activepieces workflow enforces the dry-run guard.
- Do not unskip, test, or publish workflow actions until account access, real media, and upload mappings are verified and the user approves.
- Do not store credentials or tokens in this file.

## 7. Next Steps
1. Revoke/reconnect the Facebook connection if needed because the old saved Page token was surfaced in a UI snapshot; keep secrets out of chat.
2. Verify intended Page access and connect/select an Instagram Page if required.
3. Configure `YOUTUBE_API_KEY` and/or Gemini for live discovery; keep the API key private.
4. Configure all media adapter URLs/keys and install FFmpeg only if enabling `auto_render`; otherwise continue supplying a public `media_url`.
5. Move the correct publishing action into each matching Activepieces Router branch; replace placeholders and use a real video-upload action for YouTube.
6. Configure `ACTIVEPIECES_WEBHOOK_URL` on Render if needed. Before real publishing, verify Activepieces mappings with a test-only media asset and explicit approval; no webhook request was made for this config change.
7. Sync the updated Blueprint to Render, then call authenticated `GET /api/agents` and confirm all three platform flags are true. This change has not been deployed.
8. Confirm Render `CORS_ORIGINS` includes the deployed Vercel frontend URL.
