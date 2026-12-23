# EagleBytes Preview Release Candidate Review

**Review date:** 2026-12-20
**Repository:** `C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app`
**Branch / HEAD:** `deploy/render-neon-r2` / `8b204517ba75887054d7091fb7bfc0582696f32c`
**Executive status:** **BLOCKED — OWNER REVIEW ONLY**

This report reconciles the blocker register and prior reports with the current repository. No source file was changed for this review. No Git, deployment, infrastructure, or external operation was performed.

## A. Executive status

- **Current Preview status:** BLOCKED.
- **Confirmed critical isolation issue:** The earlier committed project page could make an absolute server-side project API request to the official Production hostname when `BACKEND_URL` was absent on Vercel. The current working tree has a locally resolved fail-closed helper, but this fix is unstaged/untracked and is not in the committed branch.
- **Deployed Preview behavior:** NOT VERIFIED. The inspected Ready Preview was `e28caf6` on `measurement/seo-ga4-setup`, predating the local isolation fixes.
- **Old deployed GTM:** Prior evidence observed analytics collection attempts from that Preview origin, but successful destination/delivery was not established.
- **Current branch:** 5 commits ahead and 0 behind `origin/deploy/render-neon-r2`; 59 committed files differ from the upstream.
- **No confirmed private Production-data exposure:** The public project handler publishes project fields; protected source/prompt fields require authorization. The confirmed issue is an environment-crossing request path, not a confirmed private-data leak.

## B. Blocker reconciliation

| Blocker | Current status | Evidence | Owner responsibility | Exact resolution | Acceptance criteria |
|---|---|---|---|---|---|
| Preview database/storage/runtime configuration | **CONFIRMED MISSING / OWNER RESOURCES NOT VERIFIED** | [PREVIEW_RESOURCE_SETUP_STATUS.md](./PREVIEW_RESOURCE_SETUP_STATUS.md), [PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md](./PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md), [OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md](./OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md) | Provision or identify isolated resources and provide redacted evidence; configure separate Preview values | Dedicated Preview PostgreSQL with SSL and pooled endpoint; separate public/private buckets; Preview-only credentials and URLs; approved exact-origin CORS; required Preview-scoped names; `SEED_DEMO=false` | Redacted resource/evidence review confirms separation and scopes; no Production credential/data/resource is reused |
| Project-page Production fallback | **FIX PRESENT LOCALLY; DEPLOYED NOT VERIFIED** | [PREVIEW_PRODUCTION_ISOLATION_AUDIT.md](./PREVIEW_PRODUCTION_ISOLATION_AUDIT.md); current `project-api-origin.js` and `app/project/[slug]/page.jsx` | Authorize a later candidate deployment | Include `project-api-origin.js` and call-site hunk; Vercel must use validated deployment-local `*.vercel.app` origin and fail closed | Focused test passes; deployed project request remains on Preview deployment; no Production request in Preview logs/browser |
| Preview GTM isolation | **FIX PRESENT LOCALLY; DEPLOYED NOT VERIFIED** | [PREVIEW_PRODUCTION_ISOLATION_AUDIT.md](./PREVIEW_PRODUCTION_ISOLATION_AUDIT.md); [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md); current `gtm-config.js` and loaders | Approve fail-closed disablement or a separately owner-approved dedicated Preview container | Include resolver/load guards and bundle it; keep Preview/GTM unset unless dedicated container ownership is verified | Passive deployed Preview inspection shows no GTM/Google Analytics load; no Production container is used |
| Homepage APIs and branding | **OLD PREVIEW FAILURES CONFIRMED; CURRENT RUNTIME UNVERIFIED** | [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md); [PREVIEW_DEFECT_REPAIR_REPORT.md](./PREVIEW_DEFECT_REPAIR_REPORT.md); current `server.js` startup checks | Supply isolated Preview configuration and authorize non-mutating verification | Provision B1 resources/configuration; deploy reviewed candidate; test public GET routes only | `/api/projects` and `/api/site-settings` return approved responses without mutation or Production fallback |
| Dynamic sitemap | **OLD 500 CONFIRMED; LOCAL IMPLEMENTATION PRESENT; DEPLOYED NOT VERIFIED** | [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md); current dynamic `server.js` and `vercel.json` | Approve Preview backend/resources and deployment | Preserve dynamic handler and rewrites; remove static sitemap so it cannot shadow dynamic output | Valid canonical XML; public routes only; private/API/noindex routes excluded; no contact redirect |
| `/llms.txt` | **OLD 500 CONFIRMED; LOCAL IMPLEMENTATION PRESENT; DEPLOYED NOT VERIFIED** | [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md); current `public/llms.txt`, `server.js`, `vercel.json` | Approve deployment/content and verify public facts | Include file/handler/bundle hunk and preserve plain-text response | HTTP success, `text/plain`, canonical URL and owner-approved public facts |
| Contact route | **OLD 404 CONFIRMED; LOCAL REDIRECT PRESENT; DEPLOYED NOT VERIFIED** | [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md); current `next.config.js` and homepage data | Authorize Preview deployment | Preserve `/contact` permanent redirect and existing `#start` enquiry section | Non-submitting deployed check shows redirect and destination section on desktop/mobile |
| Tavola | **OLD 500 CONFIRMED; LOCAL ASSETS PRESENT; CLEAN PROCESS NOT VERIFIED** | [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md); [PREVIEW_PRODUCTION_ISOLATION_AUDIT.md](./PREVIEW_PRODUCTION_ISOLATION_AUDIT.md); current fixture/assets | Decide whether demo is in scope; authorize clean local/Preview verification | If included, use one identified process/build and verify dish 02→03/assets/errors; otherwise exclude | Repeatable deployed/local interaction with no relevant console/failed-request errors |
| Portfolio poster | **ORIGINAL FAILURE NOT REPRODUCED LOCALLY** | [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md); current poster file | Authorize deployed asset check if failure persists | Verify exact Preview response/asset delivery; do not replace with unrelated media | Current Preview serves the exact poster successfully |
| 59-file branch delta | **CONFIRMED** | Current Git inventory; [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md) | Approve a separate narrow patch candidate | Do not push current branch wholesale; review exact hunks against intended base | Candidate diff contains only reviewed required files/hunks |
| `public/robots.txt` | **SEPARATE UNAPPROVED CHANGE** | Current worktree; prior readiness reports | Decide policy separately | Preserve but exclude candidate unless explicitly approved | No crawler-policy change bundled or reverted |
| Velluto/sanitized data | **MISSING** | [OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md](./OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md); [PREVIEW_RESOURCE_SETUP_STATUS.md](./PREVIEW_RESOURCE_SETUP_STATUS.md) | Supply owner-approved sanitized public export/publication decision | Review outside import/production; no private data or credentials | Optional release gate only if project content/import is in scope |

## C. Candidate file manifest

### Minimum isolation-safe candidate under review

This is a proposed hunk allow-list, not an authorization to stage or deploy. Mixed-diff files must be included by reviewed hunks only.

| File/path | Reason for inclusion | Relevant change | Dependencies | Risk | Required validation | Safe to include? |
|---|---|---|---|---|---|---|
| `project-api-origin.js` | New fail-closed project API origin helper | Accept validated Vercel `*.vercel.app` deployment host; ignore `BACKEND_URL` on Vercel; preserve local behavior | `app/project/[slug]/page.jsx`; `package.json` test script | Host handling or Vercel runtime signal could block project pages if environment metadata differs | Helper test, syntax check, deployed project GET without Production request | Yes, if included as reviewed hunk/file |
| `app/project/[slug]/page.jsx` | Removes server-side Production fallback | Uses helper and throws before fetch if no safe origin | `project-api-origin.js` | Mixed committed file contains broader project-page changes; whole-file inclusion could expand scope | Syntax/build and deployed project route test | Yes, hunk-only |
| `gtm-config.js` | Central Preview GTM policy | Fails closed for Preview/non-production Vercel; preserves Production/local behavior | All GTM call sites and `vercel.json` bundle | Unknown Vercel detection or ownership cannot prove container is dedicated; current fail-closed policy is conservative | Helper test/syntax; passive deployed network check | Yes, if fail closed remains approved |
| `app/[[...slug]]/page.jsx` | GTM call-site | Uses shared resolver instead of inline fallback | `gtm-config.js` | Mixed file; include only resolver hunk | Syntax/build; rendered GTM state | Yes, hunk-only |
| `app/project/[slug]/page.jsx` | GTM call-site | Uses shared resolver | `gtm-config.js` | Combined with project routing hunk; review jointly | Syntax/build; passive Preview check | Yes, hunk-only |
| `components/SitePageEffects.jsx` | Client loader guard | No-ops `loadTagManager` when resolved ID is empty | `gtm-config.js` | Consent update may call no-op if empty; verify no script is inserted | Focused source/syntax/deployed passive check | Yes, hunk-only |
| `public/site.js` | Remove legacy independent fallback | Loader and consent paths rely on server-provided resolved ID | `gtm-config.js`/loaders | Whole-file diff has unrelated changes; include only fallback removal | Syntax/deployed no-network check | Yes, hunk-only |
| `server.js` | GTM server loader policy and Preview route support | Shared resolver and no-op guarded loaders; dynamic sitemap/llms hunk depends on backend | `gtm-config.js`, `public/llms.txt`, infrastructure | Highly mixed, infrastructure startup can block routes | Syntax/build; no data-mutating test; deployed routes after B1 | **Hunk-only; do not whole-file include** |
| `vercel.json` | Bundle helper and preserve rewrites | Add `gtm-config.js` to function includeFiles | `server.js`, `gtm-config.js` | Rewrites and function bundle could affect runtime; review exact JSON | JSON parse; deployed rewrite check | Yes, hunk-only |
| `scripts/test-preview-isolation.js` | Network-free regression | Project origin and GTM resolver assertions | `project-api-origin.js`, `gtm-config.js`, `package.json` | Helper unit test only; no deployed proof | Run `npm run test:preview-isolation` | Yes |
| `package.json` | Exposes focused test | `test:preview-isolation` script | Test file | Minimal manifest change | Parse and execute script | Yes |
| `scripts/seo-smoke-test.js` | Focused GTM assertions/bundle inclusion | Includes helper assertions and bundle check, but file contains unsafe/full workflow code | No execution of full script in this review | Full script initializes SQLite/forms/routes | Extract or run only separately reviewed safe assertions; do not run full script here | Hunk-only; not required for minimum candidate unless test maintenance is approved |
| `next.config.js` | Contact redirect | `/contact` -> `/#start` permanent | Existing `#start` section | Redirect/runtime code is committed and mixed with other config | 308 location check and destination anchor on deployed Preview | Yes, hunk-only |
| `public/llms.txt` | Public LLM endpoint content | Plain-text approved public fact document | `server.js`, `vercel.json` includeFile | Unsupported claims or stale public facts | Owner content review and deployed status/type/content check | Yes, after content approval |

### Route/runtime files whose inclusion is gated rather than assumed

| File/path | Status | Required gate |
|---|---|---|
| `public/sitemap.xml` | **Excluded**; committed branch deletes obsolete static sitemap | Dynamic `server.js`/`vercel.json` must remain authoritative and be verified |
| `server.js` sitemap hunk | Potentially required | Backend infrastructure and dynamic route verification |
| `vercel.json` sitemap rewrite hunk | Potentially required | Preserve existing same-backend rewrite; verify XML response |
| Tavola fixture/assets | **Separate optional scope** | One identified clean process and deployed interaction; otherwise exclude |
| Canonical/organization/brand hunks | **Owner/content review** | No social identity claims or crawler policy changes |

### Explicit exclusions

- `public/robots.txt` and all crawler-policy changes.
- The entire 59-file committed delta or contiguous five-commit range.
- Homepage carousel/redesign, mobile dock/CTA, broad `public/home.js`, `public/site.css`, `public/matrix-hero.*`, `public/whatsapp-svg.svg`, and `components/ui/3d-curved-carousel.jsx`.
- Unrelated demo fixtures, reports, docs, and separate-checkout changes.
- `public/analytics.js` events unless analytics owner approval is separate.
- Pricing/SEO copy, generated files, and claims not separately approved.
- Production credentials, secrets, `.env` values, and any Velluto private/personal export.
- Any staging/commit/deployment artifact.

## D. Test results

### Commands inspected

- `npm run test:preview-isolation`: inspected and confirmed network-free; invokes assertions for project origin and GTM helpers.
- `node --check project-api-origin.js`, `node --check gtm-config.js`, `node --check scripts/test-preview-isolation.js`: targeted syntax checks.
- `git diff --check`: read-only whitespace/integrity check.
- `npm run test:seo`: **NOT RUN**. It initializes/starts a database-backed test server and exercises mutating/form/API workflows.
- `npm run test:seo:html`: **NOT RUN**. Requires a running base URL and may exercise unavailable backend/deployment paths.
- `npm run build`: **NOT RUN** in this review. It was not selected as a safe-at-minimum command because the task requests only confirmed local, read-only/side-effect-free tests and no build safety result was re-established for the exact working tree.

### Executed results

| Command | Result |
|---|---|
| `npm run test:preview-isolation` | **PASSED:** `Preview isolation checks passed.` |
| `node --check project-api-origin.js` | **PASSED** |
| `node --check gtm-config.js` | **PASSED** |
| `node --check scripts/test-preview-isolation.js` | **PASSED** |
| `git diff --check` | **PASSED**; Git emitted existing LF/CRLF normalization warnings for `package.json`, `public/site.js`, and `server.js` |

### What the tests do not prove

- No Vercel environment or deployed routing was exercised.
- No API rewrite or Next server rendering was exercised.
- No consent UI or analytics network behavior was exercised.
- No database, storage, sitemap, `llms.txt`, contact redirect, or Tavola deployment was exercised.
- No production/private-data cross-request was tested.

### Tavola and portfolio local evidence

- The 38 unique Tavola fixture refs under `public/` were checked: **0 missing**.
- The Tavola chunks directory contains all six referenced local chunk assets plus stylesheet.
- Read-only local listeners found only MySQL on port 3306 in 3000–3999; no application listener was found.
- The portfolio poster exists and has a RIFF/WebP signature; this is not deployed asset delivery evidence.

## E. Owner actions

1. Provide redacted evidence of a dedicated Preview PostgreSQL resource, SSL, pooled endpoint, and separation from Production.
2. Provide redacted evidence of separate Preview public and private buckets, Preview-only credentials, HTTPS URL/endpoint mapping, and exact approved Preview-origin CORS.
3. Confirm required variable names/scopes at Preview: database, JWT, S3 endpoint/region/credentials, public/private buckets and URL, `SEED_DEMO=false`; optional admin credentials only if admin testing is approved.
4. Never copy Production values or resource identities into Preview.
5. Approve the local Preview fail-closed GTM behavior or provide evidence of a dedicated non-Production container and owner-approved tracking policy.
6. Approve public `llms.txt` facts and contact redirect behavior.
7. Decide whether Tavola is in scope and authorize clean local/Preview verification.
8. Decide `public/robots.txt` separately; do not bundle the existing unapproved change.
9. Authorize a later Preview-only deployment tied to an exact candidate commit/patch and non-mutating browser verification.
10. Provide optional sanitized Velluto publication/media data only if project import/detail/sitemap acceptance is in scope.

## F. Next safe action

Obtain owner review of the hunk-based candidate manifest and the dedicated Preview infrastructure evidence, while keeping this worktree unchanged. Do not stage or deploy. The next technical action after owner approval should be a separately prepared, exact hunk-selected patch/diff review for the isolation files; not a push of the current five-commit/59-file branch.

## Repository evidence snapshot

Current status from read-only Git:

- No staged files.
- 9 tracked modified files: `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`, `components/SitePageEffects.jsx`, `package.json`, `public/robots.txt`, `public/site.js`, `scripts/seo-smoke-test.js`, `server.js`, `vercel.json`.
- Untracked isolation files: `gtm-config.js`, `project-api-origin.js`, `scripts/test-preview-isolation.js`.
- `public/robots.txt` remains separate and unapproved.

The 59-file committed delta and reports remain preserved.
