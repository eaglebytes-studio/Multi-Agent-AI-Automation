# Eaglebytes Video Studio — Project Memory & Handover

**Last Updated:** 2026-12-26
**Current GitHub Remote:** https://github.com/eaglebytes-studio/Multi-Agent-AI-Automation.git
**Current Commit Reference:** a817a97 (backend watermark fix) + latest frontend redesign

## 1. Completed Work (What Is Done)
- **End-to-End Video Pipeline Working (`job_id=8` completed):**
  - Stages: `researching` -> `scripting` -> `tts` -> `visuals` -> `ffmpeg` -> `webhook` -> `completed`
  - Hook score: `100` (`retries_used: 0`), duration: `37s`, resolution: `1080x1920`
  - Sample output URL: `https://res.cloudinary.com/raqvtmcl/video/upload/v1798271780/diy-mini-herb-garden-e090e4c2a0cb.mp4`
  - Activepieces handoff confirmed: `pipeline_run_id: 19`, `dispatch_status: "sent"`, `webhook_dispatched: true`
- **Strict Eaglebytes Brand Watermark (Commit `a817a97`):**
  - Uses strictly `backend/assets/eaglebytes-logo-dark.png` (no automation-tool branding or overrides).
  - Pre-scaled & alpha-adjusted on its small overlay stream to fix FFmpeg timeout (`job_id=7`).
  - Fallback: clean `"Eaglebytes"` `drawtext` retry on timeout/failure with configurable `FFMPEG_TIMEOUT_SECONDS` and elapsed/stderr-tail logging.
  - Updated files: `README.md`, `backend/.env.example`, `backend/main.py`, `backend/media_pipeline.py`, `backend/test_main.py`, `render.yaml`.
  - Verification passed: `py -3 test_main.py`, `git diff --check`.
- **Frontend Studio Redesign:**
  - Compact dark-mode studio (`frontend/src/App.jsx`, `frontend/src/styles.css`, `frontend/index.html`) with 6-stage workflow, 2-column workspace, 9:16 preview card, KPI strip, and existing API/token/polling/metrics integrations.
  - Verification passed: `npm run build` in `frontend/`.

## 2. Known Issues & Remaining Backlog (Start Here Next)
1. **Header Logo & SaaS Shell Redesign:**
   - Replace text-inside-box logo with a crisp SVG geometric icon (no text inside the icon).
   - Two-tone wordmark: `"Eagle"` in white (`#FFFFFF`) + `"bytes"` in orange (`#F97316`) + `"VIDEO STUDIO"` subtitle.
   - Adopt left-sidebar SaaS shell (`Dashboard`, `Automation`, `Active Workflows`, `AI Agents`, `Execution Logs`, `Integrations`, `Settings`).
2. **Continuous Animated Branching Workflow Canvas:**
   - Show visible curved SVG Bezier connectors with continuous dashed-stroke flow (`@keyframes flowDash`) + glowing `<animateMotion>` pulse dots even in idle/view mode.
   - Scale pipeline visibility to **12 connected nodes** (`10 AI Agents · 2 Media Workers`) with `agent_trace` (`agent_id`, `role`, `status`, `latency_ms`) emitted from backend.
3. **Eliminate Double Watermark & Upgrade Video Quality:**
   - Remove floating watermark overlay on top of the 9:16 video player UI.
   - Guarantee exactly **ONE** watermark pass in `backend/media_pipeline.py` (never stack PNG overlay + `drawtext` on the same output).
   - Upgrade video motion: prioritize animated video B-roll/motion clips ahead of smooth alternating Ken Burns (`zoompan`) fallback, add `0.35s` `xfade` transitions and bold burned-in vertical-safe captions.
4. **Multi-Tenant SaaS & Click-to-Connect Social Accounts:**
   - Add `tenant_id` scoping for jobs, metrics, and encrypted OAuth tokens.
   - Add `GET /integrations/{platform}/connect`, `GET /integrations/{platform}/callback`, refresh, and disconnect endpoints for YouTube Shorts (Data API v3), Instagram Reels (Meta Graph API), TikTok, and LinkedIn.
   - Add Integrations UI + `target_account_ids` selector in Create Short form.
5. **Recruiter-Ready Showcase:**
   - Public Read-Only Showcase mode so recruiters can inspect animated canvas + completed live videos without `API_ACCESS_TOKEN`.
   - Tech stack strip: `FastAPI · Multi-Agent AI · FFmpeg · Cloudinary · Activepieces · YouTube API v3 · Vercel`.

## 3. Deployment & Env Notes
- Backend (Render): `https://multi-agent-api-vkeu.onrender.com`
- Frontend (Vercel): `VITE_API_BASE_URL=https://multi-agent-api-vkeu.onrender.com`
- Test command: `.\backend\scripts\poll_auto_produce.ps1 -Niche "beginner home gardening" -Platform "YouTube Shorts" -DryRun $false`
- Backend unit tests: `py -3 test_main.py`
- Frontend build check: `npm run build` (inside `frontend/`)
