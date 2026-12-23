# EagleBytes Local Release Readiness Review

**Audit date:** 2026-12-19  
**Active worktree:** `C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app`  
**Branch / HEAD:** `deploy/render-neon-r2` / `8b204517ba75887054d7091fb7bfc0582696f32c`  
**Remote:** `origin/deploy/render-neon-r2` at `b93d905137a96415126dc638a366a35881c1ff89`  
**Readiness decision:** **NOT READY TO RELEASE**

## Executive summary

Several local fixes are present, including the contact redirect, dynamic sitemap, `llms.txt`, and Tavola runtime. The current local Tavola page on port `3910` responded to the **Next dish** control, advancing from dish 02 to dish 03. Other already-open local servers were inconsistent: port `3200` logged a React hydration error and port `3210` logged a 404 and did not advance. Treat the interaction as verified on the inspected current local page, but require one clean, pinned-build check before release.

The local GTM changes disable the built-in fallback in a Vercel Preview build when `GTM_ID` is absent, as it is in the recorded Preview metadata. The existing deployed Preview (`e28caf6`) predates this code and remains at risk; actual deployment tracking isolation has not been verified.

The backend-dependent routes remain blocked by missing Preview configuration and unverified Preview database/storage resources. The active branch is five commits ahead of its current remote and those commits span 59 files, including broad SEO/content and carousel work. Do not push the branch wholesale as a narrowly scoped defect release.

## 1. Confirmed local fixes and their verification limits

| Area | Local finding | Status / limits |
|---|---|---|
| Contact | `next.config.js` permanently redirects `/contact` to `/#start`. The homepage content has an element whose `id` is `start`; a local browser check found one matching section on `127.0.0.1:3210/#start`. | **FIX PRESENT LOCALLY.** The `/contact` HTTP redirect response itself was not requested during this audit. No form was submitted. |
| Sitemap | `server.js` has a dynamic `/sitemap.xml` handler; `vercel.json` routes the path to the API function. The local tree has no `public/sitemap.xml`, so a static file does not shadow the dynamic route. The generator excludes private/API routes and filters project entries. | **FIX PRESENT LOCALLY.** Runtime XML response remains blocked/unverified while the backend cannot initialize. Do not restore the old static sitemap. |
| `llms.txt` | `public/llms.txt` exists in local `HEAD`; `server.js` serves it as `text/plain`, and the Vercel function bundle includes it. | **FIX PRESENT LOCALLY.** Actual HTTP status/content type was not re-tested because the backend is blocked. The current remote branch lacks this file. |
| Tavola | Current fixture references six local Next chunks, all six exist. On the local `3910` page, the selected dish and index changed from `Charred octopus` / `02 of 08` to `Saffron risotto` / `03 of 08` after clicking **Next dish**. The fixture and served chunk paths match local `HEAD`. | **INTERACTION VERIFIED ON ONE LOCAL INSTANCE.** Port `3200` also advanced, but its prior page log includes React hydration error `#418`. Port `3210` did not advance and reported a 404. Resolve the inconsistent local instances with one clean, pinned build before release. No reservation/order was submitted. |
| GTM | The local helper returns no ID for Preview when `GTM_ID` is missing, invalid, or equal to the built-in fallback; the page/server loaders no-op when the resolved ID is empty. The legacy script’s independent fallback was removed. | **FIX PRESENT LOCALLY; DEPLOYMENT NOT VERIFIED.** Focused assertions and the build are documented in the defect repair report. |
| Portfolio poster | The reported WebP exists and is valid locally and in the inspected Preview commit. | **NOT REPRODUCED LOCALLY.** Do not replace it without verifying a current Preview asset response. |

These contact, sitemap, `llms.txt`, and Tavola changes are already in local `HEAD`; they are not current unstaged modifications. The inspected Preview deployment is still the older `e28caf6` deployment on `measurement/seo-ga4-setup`, so local presence does not establish that the deployed Preview has them.

## 2. Outstanding defects and infrastructure blockers

### Backend and Preview resources

The prior Preview health report records failures for `/api/projects`, `/api/site-settings`, `/sitemap.xml`, `/llms.txt`, and `/demo/tavola`. A local homepage at port `3210` also showed 500 responses for projects and site settings. The code checks `JWT_SECRET` during backend startup and then requires database and storage configuration; a startup failure prevents these handlers from running.

The latest `DATABASE_URL_DISCREPANCY_REPORT.md` supersedes the earlier conflicting variable summary: `DATABASE_URL` is Production-scoped only and missing from Preview and Development; no Shared variables are linked. The authenticated Preview report also records no Preview-scoped settings. A dedicated Preview PostgreSQL identity, SSL/pooling, separate public/private buckets, Preview credentials, URL mapping, and CORS have not been verified.

**Release blocker:** do not treat sitemap/API/LLM responses or database-backed functionality as repaired at runtime until Preview resources are identified, approved, configured, and the relevant deployment is tested safely. Do not test against Production, initialize a schema, seed data, or access storage under this review.

Other outstanding items:

- The sanitized, owner-approved Velluto export is missing.
- The poster delivery failure remains unexplained outside the local filesystem check.
- The form submission path has not been exercised, and must not be exercised without separate safe-Preview authorization.
- The active Preview deployment has not received or verified the local fixes.

## 3. GTM isolation and risk

The current local code uses `VERCEL_ENV === 'preview'` to suppress the built-in fallback and allows a valid, non-default `GTM_ID`. The recorded Vercel Preview scope has no `GTM_ID`; with the updated code, that means no GTM container is loaded in Preview.

This does **not** make the already deployed Preview safe: its commit predates this change, and the existing health report observed analytics collection attempts from that Preview origin. Their destination and successful delivery were not confirmed. Also, a non-default ID configured later could still identify a Production container; the code cannot establish the destination’s ownership. Owner confirmation is required before setting any Preview `GTM_ID`.

**Conclusion:** the local code change is eligible for a future Preview candidate, but Preview isolation is **not verified until that code is deployed to an approved Preview and network behavior is checked without sending Production analytics**.

## 4. Active worktree inventory

The active worktree has **no staged files**.

### Modified tracked files

| File | Actual worktree diff / disposition |
|---|---|
| `app/[[...slug]]/page.jsx` | Imports the shared GTM resolver instead of its inline fallback. Candidate GTM change. |
| `app/project/[slug]/page.jsx` | Uses the shared GTM resolver instead of its inline fallback. Candidate GTM change. |
| `components/SitePageEffects.jsx` | Prevents loading when the resolved GTM ID is empty. Candidate GTM change. |
| `public/site.js` | Removes the legacy hard-coded fallback. Candidate GTM change. |
| `scripts/seo-smoke-test.js` | Adds resolver assertions and a function-bundle inclusion assertion. Candidate test change; the full script is not safe to run here. |
| `server.js` | Uses the shared GTM resolver and guards server-rendered loaders. Candidate GTM change. |
| `vercel.json` | Adds `gtm-config.js` to the serverless function bundle. Candidate GTM change. |
| `public/robots.txt` | Removes `Disallow` directives for `/admin`, `/account`, `/login`, and `/register`. This is pre-existing, unrelated, and **not approved or reverted**. Keep it out of a release pending separate owner review. |

### Untracked files

| File | Disposition |
|---|---|
| `gtm-config.js` | New local helper required by the candidate GTM changes. |
| `AUTHENTICATED_PREVIEW_VERIFICATION_REPORT.md` | Existing report; preserve, not application code. |
| `DATABASE_URL_DISCREPANCY_REPORT.md` | Existing report; preserve, latest scope evidence. |
| `OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md` | Existing owner checklist; preserve, not application code. |
| `PREVIEW_DEFECT_REPAIR_REPORT.md` | Existing report of fixes and validation; preserve. |
| `PREVIEW_DEPLOYMENT_HEALTH_REPORT.md` | Existing deployment observations; preserve. |
| `PREVIEW_INFRASTRUCTURE_PROVISIONING_PLAN.md` | Existing plan; preserve, not application code. |
| `PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md` | Existing readiness report; preserve. |
| `PREVIEW_RESOURCE_SETUP_STATUS.md` | Existing resource status; preserve. |
| `RELEASE_READINESS_REVIEW.md` | This newly created audit report. |

No existing report or source file was edited by this review. The only file created for this task is this report.

## 5. Branch and remote comparison

The configured upstream is `origin/deploy/render-neon-r2`. The current remote branch was read with `git ls-remote`; its hash matches the local remote-tracking ref. The active branch is **5 commits ahead and 0 behind**:

1. `9b37679` — Update homepage project showcase and SEO
2. `bbf10e7` — Keep carousel controls clear of mobile dock
3. `6a4adaa` — Drive homepage projects from page scrolling
4. `37f9249` — Make homepage projects open their detail pages
5. `8b20451` — Prepare EagleBytes Vercel release candidate

The committed delta from the current remote is **59 files changed, 3,117 insertions, and 436 deletions**. It includes the contact redirect, dynamic sitemap work and removal of the static sitemap, `llms.txt`, the recovered Tavola runtime, broad SEO/content/report changes, and homepage carousel/project-display changes. This is far broader than the focused Preview defect repair. A push of the current branch would include all five commits, not just the GTM worktree diff.

### Other linked worktrees

These are separate checkouts and are not part of the active candidate. They were inspected read-only and left untouched:

- `deploy/copilot-mobile-contact-20261218` — clean.
- `feat/advanced-seo` — clean.
- `fix/project-page-h1` — clean.
- `release/final-checkpoint` — clean; behind its upstream by nine commits.
- `measurement/seo-ga4-setup` — dirty, with no staged files. Modified files: `LEAD_GENERATION_PLAN.md`, `PERFORMANCE_REPORT.md`, `SEO_MEASUREMENT_SETUP.md`, `SEO_MONITORING_REPORT.md`, `app/[[...slug]]/page.jsx`, `app/layout.jsx`, `app/project/[slug]/page.jsx`, `components/HomeProjects.jsx`, `components/InitialSeoPage.jsx`, `components/ServiceLanding.jsx`, `content/seo-page-content.json`, `content/site-pages.json`, `next.config.js`, `public/admin.js`, `public/app.js`, `public/matrix-hero.js`, `public/site.js`, `scripts/generate-service-pages.js`, `scripts/seo-smoke-test.js`, `scripts/validate-seo-content.js`, `server.js`, and `service-pages.json`. Untracked: `content/business-profile.json` and `public/llms.txt`.

Do not treat files in the separate `measurement/seo-ga4-setup` checkout as changes in the active worktree, and do not overwrite or import them without a separate review.

## 6. Proposed future Preview release manifest

This is an allow-list for a **future, separately reviewed Preview candidate**, not authorization to stage, commit, push, deploy, or provision resources:

1. Contact behavior: `next.config.js` redirect and the committed homepage `start` section in `content/site-pages.json`.
2. Dynamic sitemap: `server.js`, `vercel.json`, and the deletion of the obsolete `public/sitemap.xml`; retain dynamic project eligibility and private/API exclusions.
3. LLM endpoint: `public/llms.txt`, its `server.js` response, and required Vercel bundle/routing configuration.
4. Tavola: `app/demo/content/tavola.json` and its six referenced `public/demo/tavola/_next/static/chunks/` JavaScript bundles (plus their required local styles/assets).
5. Preview tracking isolation: `gtm-config.js`, the seven modified GTM call-site/config/test files listed above. Keep Preview `GTM_ID` unset unless the owner confirms a dedicated non-Production container.
6. Only directly related tests and this audit documentation as appropriate for the release process; do not include unrelated owner reports as deployed runtime code.

**Important:** these items are mixed into a five-commit, 59-file branch delta, and the GTM changes are currently unstaged with a new untracked helper. The current branch is therefore **not a clean, narrowly scoped release artifact**. A future release needs a clean candidate assembled and reviewed under the project’s approved process; do not push this branch wholesale.

This manifest does not unblock `/api/projects`, `/api/site-settings`, sitemap, or `llms.txt` runtime verification. Preview infrastructure must be provisioned and authorized first.

## 7. Explicit exclusions

- The `public/robots.txt` edit; owner review required. Neither approval nor rollback is implied.
- The full 59-file branch delta as an unreviewed release, especially unrelated carousel layout/scroll behavior, broad SEO and content changes, and reporting/keyword documentation.
- All untracked historical reports as deployable application changes.
- All changes in the separate dirty `measurement/seo-ga4-setup` worktree.
- Production environment variables, GTM settings, database/storage resources, Velluto data import, schema initialization, and any production operation.
- Any form submission or database/storage test.

## 8. Existing validation record and audit limits

`PREVIEW_DEFECT_REPAIR_REPORT.md` documents the latest recorded local checks:

- `npm run build` — passed.
- `npm run validate:seo-content` — passed (8 primary routes and 13 service routes).
- `npm run validate:service-pages` — passed (13 pages).
- `git diff --check`, JavaScript syntax checks, focused GTM assertions, route/config assertions, and poster-file checks — passed.
- `npm run test:seo` and `npm run test:seo:html` — intentionally not run because they can initialize a SQLite schema, submit a test enquiry, or exercise database-dependent routes.

These checks were not rerun during this audit. No database-backed tests, schema initialization, form submission, storage transfer, Production request, deployment, commit, or push was performed. Local browser interaction tests above were limited to the non-persistent Tavola **Next dish** control and homepage anchor presence.

## 9. Recommended next action

Keep the current Preview blocked. First obtain owner-approved evidence for a dedicated Preview database and storage resources, required Preview-scoped variables, `SEED_DEMO=false`, and GTM isolation, as listed in the provisioning plan. Then prepare a clean, narrowly scoped Preview candidate from the allow-list, resolve the inconsistent local Tavola server results with a pinned build, and independently validate the relevant routes after explicit deployment authorization. Review the `robots.txt` change separately with the owner; do not bundle it by default.
