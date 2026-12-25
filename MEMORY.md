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
- `backend/media_pipeline.py` — Opt-in TTS, per-scene image/video, FFmpeg, and upload adapters.
- `backend/production_pipeline.py` — Pluggable live/mock research, script, rendering, storage, and production orchestration.
- `backend/storage_pipeline.py` — Cloudinary and legacy public-media upload adapters.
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
- [x] Persisted `/pipeline/auto-produce` jobs with polling, dry-run mock providers, hook scoring/retries, FFmpeg production, Cloudinary upload, and gated Activepieces handoff.
- [x] Authenticated `GET /api/production-status` reports adapter readiness booleans without exposing credentials.
- [x] Authenticated `GET /api/agents` exposes boolean `platform_flags` and `webhook_configured` alongside agent configuration.
- [x] Activepieces draft has a Router with `dry_run == false` and platform conditions for Facebook, Instagram Reels, and YouTube Shorts.
- [x] Existing Facebook, Instagram, and YouTube publishing steps are skipped; workflow remains unpublished.
- [x] `backend/scripts/test_live_publish.ps1` provides a secure-token helper, a default no-media dry-run, and explicit live-mode webhook preflight with opt-in bypass.

## 5. Current Task & Exact State
- **Codebase status:** The auto-production endpoint and PowerShell runner are deployed; the latest user-reported Render commit is `a819921`. The current stage-observability, Gemini retry, and React production-dashboard changes are local and not deployed.
- **Latest user-reported Render readiness:** `research_configured`, `ffmpeg_configured`, and `webhook_configured` are true; all three platform flags are true. Cloudinary, legacy storage, TTS, visuals, and video generation are unconfigured, so `production_configured` is false. A live-mode request was rejected with HTTP 503 before queueing; the dry-run and polling script work.
- **Last verified deployment:** Per the live verification for commit `b25f5c3`, authenticated `GET /api/agents` reports all four agents (`trend-research`, `content-script`, `optimization`, `n8n-publish`) as `configured: true`; `platform_flags` reports `ENABLE_IG=true`, `ENABLE_YT=true`, and `ENABLE_FB=true`.
- **Latest reported live bridge state:** Render now has `ACTIVEPIECES_WEBHOOK_URL` configured; authenticated `GET /api/agents` reports `webhook_configured=true`, with `ENABLE_IG`, `ENABLE_YT`, and `ENABLE_FB` all true. `run_id=13`, `run_id=14`, and `run_id=15` each returned `dispatch_status=sent` and `webhook_dispatched=true`. These confirm delivery to the Activepieces webhook; a real Instagram media publish is still pending.
- **Latest user-reported production state (commit `5a9dd5b`):** Render reports `production_configured=true`, `tts_provider=edge`, `visual_provider=unsplash`, Cloudinary/FFmpeg/webhook configured, and `missing=[]`. Live job `job_id=3` reached `rendering`, then its polling connection dropped; the persisted SQLite job remains `rendering` with no error or media URL. The user also observed a `dry-run-...` idempotency key despite `-DryRun:$false`.
- **Latest user-reported Render logs (commit `a819921`, 2026-12-25):** Startup recovery logged `production_reaper recovered=1 reason=stale_on_startup`, clearing `job_id=3`. Live `job_id=4` (`YouTube Shorts`) encountered Gemini 429/503 responses during researching, switched from `gemini-3.5-flash-lite` to `gemini-3.1-flash-lite`, then finished researching and scripting at `14:10:18.502`; the log ended as the next stage began, so subsequent rendering/media completion is unconfirmed.
- **Earlier blocked runs:** On commit `65430ae`, `GET /api/agents` returned `webhook_configured=false`; `run_id=12` had `hook_score=100`, `dispatch_status=skipped`, `webhook_dispatched=false`, and `dispatch_reason="ACTIVEPIECES_WEBHOOK_URL is not configured."` Earlier `run_id=10` had the same reason; `run_id=11` was reported without response details.
- **Webhook configuration finding:** `/pipeline/run` uses a non-empty request `webhook_url` first, otherwise `agents.env("ACTIVEPIECES_WEBHOOK_URL")`. The shared `agents.env` helper strips leading/trailing whitespace. There is no `N8N_WEBHOOK_URL` fallback for pipeline dispatch; that variable is used by the separate n8n-publish agent. `render.yaml` declares `ACTIVEPIECES_WEBHOOK_URL` with `sync: false`, not as an empty/hardcoded value, so Blueprint sync does not supply or overwrite its dashboard value.
- **Render Blueprint audit:** `render.yaml` contains one `ACTIVEPIECES_WEBHOOK_URL` entry with `sync: false`; it is neither empty nor hardcoded. The Blueprint service name is `multi-agent-api`, with `rootDir: backend`, `uvicorn main:app`, and `/health` health check. It contains no service ID; the Render hostname's `-vkeu` suffix alone does not establish a service mismatch. No whitespace or quoting transformation is configured for this value. The deployment's false diagnostic means the running process did not receive a non-empty value; the Blueprint declaration leaves the dashboard value user-managed.
- **Frozen helper behavior:** In explicit live mode, the helper prints the `/api/agents` target URI and `platform_flags` when webhook preflight is false, then blocks before `POST /pipeline/run` by default. `-AllowUnconfiguredWebhook` is default-off and exists only for controlled troubleshooting. Live mode now also rejects common placeholder text/domains and requires the URL path to end in `.mp4` before making a request.
- **No live actions in this task:** No Activepieces request, `dry_run=false` request, or platform publish was made here.
- **Auto-production architecture:** `/pipeline/auto-produce` persists a `ProductionJob`, then uses FastAPI `BackgroundTasks` to run a provider-driven research -> script/storyboard -> media -> storage pipeline. Jobs can be polled at `/pipeline/auto-produce/{job_id}`. `GET /api/production-status` reports research, TTS, visual/video, storage, FFmpeg, webhook, and platform readiness without revealing secrets.
- **Readiness diagnostics:** `/api/production-status` and 503 auto-production preflight responses include `missing` groups with `required_env` alternatives and unconfigured `missing_env` names; requested-platform failures identify the corresponding `ENABLE_*` variable.
- **Built-in media adapters (current local worktree):** `edge-tts==7.4.2` adds opt-in `TTS_PROVIDER=edge` as a fallback behind the complete `MEDIA_TTS_URL` / `MEDIA_TTS_API_KEY` pair. It writes MP3 narration for FFmpeg, with `TTS_EDGE_VOICE` optional and defaulting to `en-US-AriaNeural`. `PEXELS_API_KEY` and `UNSPLASH_ACCESS_KEY` enable portrait stock-photo scenes when generic video/visual adapters are not configured (Pexels takes priority). Adapter readiness is exposed by `tts_provider`, `visual_provider`, and provider booleans; credentials are never included in status output.
- **Recommended Render setup for built-in providers:** Configure `CLOUDINARY_URL=cloudinary://<api_key>:<api_secret>@<cloud_name>`, `TTS_PROVIDER=edge`, and `PEXELS_API_KEY=<your-pexels-api-key>` in Render Environment. Optionally set `TTS_EDGE_VOICE=en-US-AriaNeural`; the code default is the same. Cloudinary's existing credential trio and `MEDIA_UPLOAD_*`, generic `MEDIA_TTS_*`, `MEDIA_VISUAL_*`, and `VIDEO_GEN_*` adapters remain supported. Generic adapters retain priority over the built-ins. The Render Blueprint declares the added provider variables with `sync: false`.
- **Current implementation verification:** The last hardening pass ran `Set-Location backend; py -3 test_main.py`, PowerShell parser validation, and `git diff --check`; all passed. Validation for the current stage/dashboard changes is recorded under Uncommitted Changes below. No Render, Activepieces, Cloudinary, or Unsplash request is made during these code tasks.
- **Strict auto-production dry-run:** `dry_run` defaults to true and selects mock research/script providers plus simulated rendering and upload. It returns a non-publishable `https://dry-run.invalid/...mp4` URL and does not call LLM/search/TTS/video/storage services, create a `pipeline_runs` record, or contact Activepieces. Live mode is rejected before queueing unless the platform is enabled, Activepieces is configured, TTS and visual/video adapters are configured, public storage is configured, and FFmpeg is available.
- **Media/storage adapters:** Cloudinary is the preferred uploader (`CLOUDINARY_URL` or `CLOUDINARY_CLOUD_NAME` + `CLOUDINARY_API_KEY` + `CLOUDINARY_API_SECRET`); the existing `MEDIA_UPLOAD_URL` adapter remains supported. `VIDEO_GEN_URL` + `VIDEO_GEN_API_KEY` can supply scene clips in place of scene stills. The final auto-production URL must be a direct public HTTPS `.mp4`. Optional Render credentials use `sync: false`; no secrets are stored in the repository.
- **Restart limitation:** Job records persist in SQLite/PostgreSQL, but execution uses in-process FastAPI `BackgroundTasks`; startup recovery marks all persisted active jobs failed because their workers cannot survive restart. A periodic stale-job reaper separately fails active jobs after the configured heartbeat timeout. Neither mechanism resumes work; a durable worker queue is required for restart-safe execution.
- **Research scope:** Existing trend research can use Gemini Google Search grounding and cites grounded sources when returned, but it does not discover/rank viral videos from social platforms.
- **Activepieces state:** The rotated Facebook Pages connection is authorized and replaced the old connection in the draft. The older Facebook Page ID `1363211850213764` is not in the rotated connection's Page list. Router branches still have no verified publishing actions; Instagram Page selection is unverified; YouTube's current action is not a video-upload action. Workflow remains unpublished, publishing steps remain skipped, and no workflow test/post was made.
- **Platform-flag configuration:** `backend/main.py` maps Instagram Reels/YouTube Shorts/Facebook to `ENABLE_IG`/`ENABLE_YT`/`ENABLE_FB`; `_enabled_platform` treats only trimmed, case-insensitive `1`, `true`, `yes`, or `on` as enabled, with missing/other values false. `render.yaml` now sets all three flags true; local `.env.example` keeps all false. These Blueprint values are intentional source-of-truth settings and can supersede conflicting dashboard edits on sync. Authenticated `GET /api/agents` exposes the booleans without secrets; `/health` remains a public database check. This repository change does not itself deploy to Render.
- **Publish readiness audit:** `API_ACCESS_TOKEN` is required by `require_token` for `/pipeline/run`; Render's Blueprint generates it. `ACTIVEPIECES_WEBHOOK_URL` is an optional Blueprint secret (`sync: false`) but is required for server-side webhook dispatch unless a request-specific `webhook_url` is supplied. Platform dispatch requires its matching enabled flag. YouTube discovery's `YOUTUBE_API_KEY` is not a publishing prerequisite.
- **Dispatch safety:** A hook score below 70, missing media, a disabled platform, or a missing webhook URL prevents the backend webhook call. However, FastAPI does not gate webhook calls on `dry_run`; it forwards the boolean. The Activepieces Router's `dry_run == false` filter must remain enabled to prevent real platform actions. The new helper refuses a media URL in its default dry-run mode, which ensures that helper run cannot call Activepieces; intentional live mode requires `-DryRun:$false` and an HTTPS media URL.
- **Optional rendering:** `/pipeline/run` keeps `auto_render=false` by default and its explicit `media_url` behavior is unchanged. For auto-production, live media requires a configured TTS adapter (generic `MEDIA_TTS_*` or opted-in `TTS_PROVIDER=edge`), a visual/video adapter (generic `MEDIA_VISUAL_*` or `VIDEO_GEN_*`, or fallback `PEXELS_API_KEY` / `UNSPLASH_ACCESS_KEY`), public storage (Cloudinary or legacy `MEDIA_UPLOAD_*`), and installed FFmpeg. `FFMPEG_BIN` defaults to `ffmpeg`. The auto-production dry-run does not require these providers.
- **Status helper:** `backend/scripts/poll_auto_produce.ps1 -StatusOnly` reads `/api/production-status` with the same hidden token prompt; normal polling treats `hook_failed` as terminal.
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
- Optional live media settings: choose generic `MEDIA_TTS_*` or built-in `TTS_PROVIDER=edge`; choose generic `MEDIA_VISUAL_*` / `VIDEO_GEN_*` or built-in `PEXELS_API_KEY`; choose Cloudinary or legacy `MEDIA_UPLOAD_*`. `FFMPEG_BIN` defaults to `ffmpeg`; an FFmpeg executable must be installed in the runtime. Missing settings return `ready_for_media` without provider calls. The background work is in-process, not durable across service restarts.
- The final Activepieces payload schema above is unchanged; auto-rendered media populates the existing flat `media_url`/`video_url` fields and retains the nested `script`.

## Uncommitted Changes
- Current pass brands the dashboard as **Eaglebytes Faceless Video Factory**, adds configurable FFmpeg image-overlay/drawtext watermarking, a multilingual auto-production language field and Edge voice map, and deterministic mojibake cleanup for provider/user-facing script text.
- `ProductionJob` now persists language and zero-default views/likes/shares/comments/estimated earnings, with additive SQLite/PostgreSQL migration. Authenticated `PATCH /pipeline/auto-produce/{job_id}/metrics` updates only supplied verified values; dashboard stats and recent-job responses aggregate actual stored metrics. Confirmed published totals require a posted/external-post state.
- The UI now includes the 9-stage responsive workflow, Eaglebytes logo/fallback previews, language and watermark controls, six production KPIs, selected-job stage path, and a token-authenticated metrics editor. `poll_auto_produce.ps1` supports optional language selection and polls up to eight minutes with retries.
- Logo assets are intentionally not fabricated or bundled. Place an authorized dark PNG at `backend/assets/eaglebytes-logo-dark.png` and `frontend/public/eaglebytes-logo-dark.png`; the dashboard uses the `/eaglebytes-logo-dark.png` path with a letter fallback. FFmpeg uses image overlay when available and Eaglebytes text otherwise.
- **Verification:** Backend regression tests, frontend production build, PowerShell syntax parse, and `git diff --check` passed. Local browser inspection confirmed the workflow and dry-run form render; the API was offline, so no production job was submitted.
- **No live actions:** No Render, Activepieces, Cloudinary, Edge TTS, or Unsplash calls were made; no deployment, commit, or push was performed.

## 6. Decisions & Rules (Do Not Break)
- Keep existing FastAPI routes and database behavior compatible.
- Keep `dry_run` defaulting to true and require a non-empty media URL before dispatch. Render Blueprint now enables all three platform flags; local `.env.example` still defaults all flags false. The Activepieces workflow remains unpublished and must enforce its dry-run guard.
- Ensure the Activepieces workflow enforces the dry-run guard.
- Do not unskip, test, or publish workflow actions until account access, real media, and upload mappings are verified and the user approves.
- Keep `/pipeline/run` backwards-compatible for explicit `media_url` calls; auto-production is a separate upstream endpoint.
- Keep auto-production dry-run strictly side-effect-free and live publishing behind explicit `dry_run: false` plus all adapter/webhook/platform preflights.
- Do not deploy, call Activepieces, use paid providers, run live auto-production, commit, or push without explicit user approval.
- Do not store credentials or tokens in this file.

## 7. Next Steps
1. Review and explicitly approve deploying the auto-production code before configuring new optional Render provider credentials.
2. Keep the existing Activepieces Router `dry_run == false` guard enabled; only run a live auto-production request after the user explicitly approves it.
