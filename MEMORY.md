# Eaglebytes Video Studio — Project Memory

**Updated:** 2026-12-26
**Repository:** `eaglebytes-studio/Multi-Agent-AI-Automation`
**Latest commit:** `b13512c` — Add multi-tenant social integrations
**Live frontend:** https://multi-agent-ai-automation.vercel.app/
**Backend:** Render service configured in `render.yaml`

This file is the single source of truth for resuming work in a fresh GitHub account or VS Code Copilot chat. Do not store credentials or tokens here.

## Current Project

Full-stack short-form video production studio:
- React + Vite frontend in `frontend/`.
- FastAPI backend in `backend/`, using SQLAlchemy with Neon/PostgreSQL in deployment and SQLite for local development.
- Production orchestration through background jobs, FFmpeg, Cloudinary, and an Activepieces webhook.
- Bearer-token API authentication; OAuth-connected accounts and production data are scoped by server-derived tenant identity.

## Completed Work (Chronological)

1. **Core automation and production pipeline**
   - Trend research, script generation/optimization, `POST /pipeline/run`, idempotency and topic deduplication, hook scoring/retries, dry-run defaults, and guarded Activepieces handoff.
   - `/pipeline/auto-produce` persists jobs and exposes polling, real metrics updates, provider readiness, and a 12-node `agent_trace`.
   - YouTube Shorts discovery filters recent videos to 60 seconds or less, ranks by view velocity/engagement, and can fall back to Gemini search grounding.

2. **Eaglebytes brand and video renderer**
   - Watermark branding is strictly Eaglebytes, using `backend/assets/eaglebytes-logo-dark.png` when available.
   - PNG overlay is scaled/alpha-adjusted on its small stream. If that attempt fails or times out, retry from clean output with the Eaglebytes drawtext watermark; never stack both marks.
   - FFmpeg uses bounded configurable timeouts, elapsed/stderr-tail logging, fast encoding flags, vertical framing, motion/transitions, and burned-in captions.
   - The completed production reference `job_id=8` was reported as a 1080x1920, ~37-second video with hook score 100 and no hook retries. Activepieces handoff was reported sent (`pipeline_run_id=19`). This is a historical successful run, not a guarantee of current provider availability.

3. **Recruiter showcase and FlowForge-inspired studio**
   - Public read-only illustrative showcase, dark studio layout, geometric Eaglebytes SVG mark, two-tone wordmark, collapsible sidebar, status/actions header, animated branching workflow canvas, 9:16 preview, metrics strip, and bottom section dock.
   - Existing polling, token settings, and PATCH metrics flow are preserved. Preview has no duplicate floating watermark.

4. **Multi-tenant OAuth and Integrations Hub (`b13512c`)**
   - Jobs, pipeline runs, metrics, agent runs, content, and connected social accounts are scoped to tenant IDs derived server-side from API credentials. Do not accept client-supplied tenant ownership.
   - Legacy `API_ACCESS_TOKEN` maps to `DEFAULT_TENANT_ID`; optional `TENANT_API_KEYS` is a JSON map of bearer keys to tenant IDs.
   - Added account listing, OAuth connect/callback, refresh, and disconnect routes for YouTube, Instagram, Facebook, and LinkedIn. OAuth states are short-lived and single-use. Access/refresh credentials are Fernet-encrypted at rest and never included in responses.
   - `/pipeline/auto-produce` accepts `target_account_ids`, validates ownership/status, persists selected IDs, and includes account ID/platform/handle metadata in the Activepieces handoff.
   - Frontend has platform cards and connected-channel account selection with reconnect/disconnect controls.
   - Backend tests include cross-tenant access checks, OAuth callback/refresh with mocked provider calls, encrypted-secret checks, and selected-account handoff checks.
   - **Boundary:** OAuth account linking and metadata handoff are implemented; the account IDs do not themselves perform native social publishing. Provider publishing actions and account mappings still need verification/configuration in Activepieces.

## Runtime and Configuration

- Backend local: from `backend/`, run `py -3 -m uvicorn main:app --reload`.
- Backend tests: from `backend/`, run `py -3 test_main.py`.
- Frontend: from `frontend/`, run `npm run dev` or `npm run build`.
- Production frontend API URL: `VITE_API_BASE_URL=https://multi-agent-api-vkeu.onrender.com`.
- Production database: set `DATABASE_URL` to Neon. Render startup intentionally fails without it.
- Publishing remains gated by platform flags, media readiness, a public media URL, and `ACTIVEPIECES_WEBHOOK_URL`. Keep Activepieces' `dry_run == false` publishing guard enabled.
- OAuth requires a stable `OAUTH_ENCRYPTION_KEY` (Fernet key), `OAUTH_REDIRECT_BASE_URL`, `FRONTEND_BASE_URL`, and provider client credentials. Provider callback URLs must be registered exactly as `{OAUTH_REDIRECT_BASE_URL}/integrations/{platform}/callback`.
- Local `.env.example` defaults platform flags off. Do not commit real credentials or use live/paid provider calls without approval.

## Remaining Backlog / Operational Limits

1. Verify each provider's OAuth app scopes, redirect configuration, account profile access, and refresh behavior with authorized test accounts.
2. Configure and verify actual YouTube/Instagram/Facebook/LinkedIn publishing actions and target-account mappings in Activepieces before enabling real posts. The webhook handoff currently sends non-secret account metadata, not decrypted social tokens.
3. Consider a durable worker queue. Production currently uses FastAPI in-process `BackgroundTasks`; jobs persist, but workers do not survive restarts. Startup recovery/reaper marks interrupted or stale active work failed rather than resuming it.
4. Confirm current Render/Vercel environment and provider readiness before a live run; historical readiness and successful job results may no longer reflect deployment configuration.
5. Keep public showcase data explicitly illustrative unless backed by verified live jobs/analytics. Do not invent metrics.

## Safety and Compatibility Notes

- Preserve existing FastAPI routes and response contracts where possible; keep `/pipeline/auto-produce/{job_id}/metrics` tenant-scoped.
- `dry_run` defaults to true. Never trigger a real publish, deployment, commit, or push without explicit user approval.
- `ACTIVEPIECES_WEBHOOK_URL` is user-managed in Render (`sync: false`). The Render hostname alone is not evidence of a service mismatch.
- `/health` is public and reports database health only. Protected API routes require a valid bearer token outside local SQLite development.
- Revoke/rotate any credential previously exposed in an inspection or UI snapshot. Never reproduce it in code, logs, memory, or chat.

## Verification History

- Most recent SaaS implementation: `py -3 test_main.py` passed (`OK sqlite pysqlite`); `npm run build` passed; `git diff --check` passed.
- Renderer, showcase, and prior UI changes also passed their targeted backend tests/build checks as recorded at the time.
