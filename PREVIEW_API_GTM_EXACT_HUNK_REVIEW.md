# EagleBytes Preview API and GTM Exact Hunk Review

**Review date:** 2026-12-20
**Repository:** `C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app`
**Branch / HEAD:** `deploy/render-neon-r2` / `8b204517ba75887054d7091fb7bfc0582696f32c`
**Tracked upstream:** `origin/deploy/render-neon-r2` at `b93d905`
**Scope:** read-only hunk review of local project API-origin and GTM isolation fixes

## 1. Executive summary

Preview remains **BLOCKED**. The reviewed local fixes address the documented risks, but deployed behavior is not verified.

- The project-route fix is the confirmed issue remediation: the working-tree project page no longer has a Vercel Production-host fallback. It uses a validated deployment host and fails closed if unavailable.
- The GTM fix is conservative and fail closed in Preview and unknown Vercel environments.
- The project API helper and GTM helper are untracked. The project and GTM call-site changes are unstaged modifications.
- No isolated Preview or Production request was made. Static-code conclusions are not runtime proof.
- One project-helper issue requires owner/deployment confirmation: it trusts the system-provided `VERCEL_URL` and only validates `.vercel.app`, rather than proving it belongs to this project. That is appropriate because `VERCEL_URL` is runtime metadata, but it cannot be statically proven against Vercel project identity.
- One GTM regression risk requires confirmation: Vercel environments are expected to set `VERCEL_ENV=production`, but if it is unexpectedly absent while `VERCEL='1'`, production will resolve to no GTM instead of fallback.
- `gtm-config.js`'s CommonJS default export is imported by Next and server code. Bundling/runtime interoperability is not proven without a build/deployment check.

## 2. Repository state

Before and after this review:

- Branch: `deploy/render-neon-r2`, 5 commits ahead and 0 behind upstream.
- No staged files.
- Modified tracked files:
  - `app/[[...slug]]/page.jsx`
  - `app/project/[slug]/page.jsx`
  - `components/SitePageEffects.jsx`
  - `package.json`
  - `public/robots.txt`
  - `public/site.js`
  - `scripts/seo-smoke-test.js`
  - `server.js`
  - `vercel.json`
- Relevant untracked files:
  - `gtm-config.js`
  - `project-api-origin.js`
  - `scripts/test-preview-isolation.js`
- `public/robots.txt` remained excluded and unchanged.
- No files were staged or unstaged, created by this task except this report, committed, pushed, deployed, or externally changed.

## 3. Project API exact hunk analysis

### Hunk P1 — new `project-api-origin.js`

**File:** `project-api-origin.js`

**Original code:** There was no helper. Project-page SSR selected `BACKEND_URL`, or on Vercel derived a host/fallback from `SITE_URL`, or used loopback locally.

**New code:** Central helper detects Vercel via `VERCEL`, `VERCEL_ENV`, or `VERCEL_URL`. On Vercel it requires `VERCEL_URL` to match `*.vercel.app` and returns an HTTPS deployment origin; otherwise it returns empty. Outside Vercel it uses `BACKEND_URL` or `BACKEND_PORT` loopback.

**Why necessary:** Prevents a missing `BACKEND_URL` Preview deployment from using the canonical Production host for an absolute server-side project API fetch.

**Issue classification:** Addresses the confirmed absolute Production fallback documented in prior audits.

**Regression risk:** Medium.

- Project detail SSR fails before fetch if Vercel runtime metadata does not expose a usable `VERCEL_URL`.
- The helper accepts any hostname ending in a dotted `.vercel.app` suffix, not a project-specific allow-list.
- `VERCEL_URL` may include unexpected URL syntax or an alias; static code does not prove Vercel's exact runtime representation in this application.
- Local behavior retains `BACKEND_URL`/loopback.

**Dependencies:** `VERCEL`, `VERCEL_ENV`, `VERCEL_URL`, `BACKEND_URL`, `BACKEND_PORT`.

**Status:** **CANNOT VERIFY WITHOUT ISOLATED PREVIEW**. The fail-closed host-selection logic is reasonable but deployment metadata and project ownership cannot be proven statically.

### Hunk P2 — project page API-origin call and fail closed

**File:** `app/project/[slug]/page.jsx`

**Original code:** Constructed `apiOrigin` inline and could use `SITE_URL` when `BACKEND_URL` was absent on Vercel.

**New code:** Imports `getProjectApiOrigin`, obtains origin, throws before fetching if empty, and fetches `/api/projects/{slug}`.

**Why necessary:** Removes the cross-environment Production request and makes missing deployment metadata an explicit server error.

**Issue classification:** Confirmed issue remediation.

**Regression risk:** Medium.

- Existing public project detail functionality depends on project API availability and a valid Vercel host.
- A missing/invalid host now produces an application error instead of a fallback.
- The catch logs `error` and rethrows; could logging include request secrets or private data? The helper/page error text contains no environment values or credentials. Fetch/runtime errors may be logged by the framework and could differ, but no code intentionally includes the URL credentials or environment values. Static review found no secret in the custom error.
- Admin/private routes are not on this fetch path.

**Dependencies:** `project-api-origin.js`, `VERCEL_URL`, project API rewrite/backend, and project page rendering.

**Status:** **APPROVE FOR PREVIEW CANDIDATE REVIEW** only as a hunk, with isolated Preview runtime confirmation required before release.

### P3 — project-page GTM call

**File:** `app/project/[slug]/page.jsx`

**Original code:** Inline valid-ID-or-default GTM selection.

**New code:** Imports shared `getGtmId` and passes resolved ID to `SitePage`.

**Why necessary:** Unifies project-page GTM policy with Next catch-all pages.

**Issue classification:** GTM risk remediation, not project API.

**Regression risk:** Low/medium due shared-module/environment behavior.

**Dependencies:** `gtm-config.js`, `components/SitePage.jsx`, `components/SitePageEffects.jsx`.

**Status:** **APPROVE FOR PREVIEW CANDIDATE REVIEW** hunk-wise if the GTM module bundle/interoperability is confirmed.

## 4. Project API static verification

- **Preview cannot silently fall back to Production data:** The working-tree Vercel branch does not use `SITE_URL` or `BACKEND_URL`; a missing/invalid deployment host returns empty and throws. This is a static-code expectation, not deployed proof.
- **Missing Preview config fails closed:** Missing `VERCEL_URL` or invalid host fails closed for project SSR. Missing backend/database configuration is separate and may fail project API/SSR; it is not masked by this helper.
- **Environment selection:** Explicit but based on broad Vercel signals plus deployment host. It does not confirm project identity.
- **Production credentials:** No Production credential or URL is selected as a Vercel fallback. `BACKEND_URL` is ignored on Vercel.
- **Error handling:** Custom error contains no secret/value. Framework/fetch errors should be reviewed operationally for logging; no secret interpolation was found in the custom path.
- **Public project functionality:** Preserved when Preview's deployment host and project API are available.
- **Admin/private routes:** No intended change; helper is used only by project detail SSR.

## 5. GTM exact hunk analysis

### G1 — new `gtm-config.js`

**File:** `gtm-config.js`

**Original code:** Each Next page/server path selected a valid `GTM_ID` or built-in fallback independently.

**New code:** Single resolver:

- Valid configured ID or empty.
- Detects Vercel via `VERCEL`, `VERCEL_ENV`, or `VERCEL_URL`.
- Returns empty for Vercel environments other than exact `VERCEL_ENV=production`.
- Otherwise returns configured ID or built-in default.

**Why necessary:** Prevent Preview and unknown Vercel environments from falling back to/bypassing tracking policy.

**Issue classification:** Addresses confirmed potential risk; old deployment's fallback behavior was documented.

**Regression risk:** Medium.

- Exact `VERCEL_ENV=production` is assumed. Unknown or absent `VERCEL_ENV` on Vercel suppresses GTM.
- Local/non-Vercel behavior retains fallback.
- Configured Preview custom ID is suppressed even if dedicated and approved. That is intentional for fail closed, but owner-approved dedicated-container behavior would require policy change.
- If `VERCEL_ENV=production` but `VERCEL='0'` and no URL, it remains production due explicit env and uses configured/default ID.

**Dependencies:** `GTM_ID`, `VERCEL`, `VERCEL_ENV`, `VERCEL_URL`, call-site bundling.

**Status:** **REQUIRES CORRECTION** for explicitness? The policy is coherent fail closed, but exact environment semantics and build/bundle need confirmation. Candidate policy status could be **APPROVE FOR PREVIEW CANDIDATE REVIEW** under fail-closed Preview and owner acceptance, but do not describe it as deployed-correct. This report treats exact hunk status separately below.

### G2 — catch-all and project-page imports/calls

**Files:** `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`

**Original code:** Inline valid-ID-or-default logic.

**New code:** Shared resolver.

**Why necessary:** Ensures Next-rendered public and project pages use central policy.

**Regression risk:** Low/medium from module format, bundling and environment semantics.

**Status:** **APPROVE FOR PREVIEW CANDIDATE REVIEW** hunk-wise, **CANNOT VERIFY WITHOUT ISOLATED PREVIEW** for runtime module/environment behavior.

### G3 — client loader guard

**File:** `components/SitePageEffects.jsx`

**Original code:** `loadTagManager` loaded whenever called, with duplicate guard only.

**New code:** duplicate guard plus `!gtmId`.

**Why necessary:** Consent update cannot launch GTM if resolved ID is empty.

**Regression risk:** Low.

- Preserves consent and duplicate prevention.
- Empty ID means no script.
- `window.GTM_ID` is set to empty and `loadTagManager` no-op.

**Status:** **APPROVE FOR PREVIEW CANDIDATE REVIEW**.

### G4 — remove legacy public fallback

**File:** `public/site.js`

**Original code:** `window.GTM_ID || 'GTM-T7KT6JZ8'` local legacy constant.

**New code:** constant removed; consent path calls server-provided `window.loadTagManager`.

**Why necessary:** Avoids an independent script that could reintroduce fallback/container loading.

**Regression risk:** Low/medium.

- Depends on a server/client loader being present and `window.GTM_ID/loadTagManager` initialized.
- No fallback constant remains in this diff, but search other paths remains necessary.
- Public file is mixed-diff and only this hunk should be selected.

**Status:** **APPROVE FOR PREVIEW CANDIDATE REVIEW** hunk-wise.

### G5 — server resolver and loader guards

**File:** `server.js`

**Original code:** Valid configured ID or built-in fallback; server loader did not guard empty ID.

**New code:** Shared resolver and `|| !window.GTM_ID` in legacy/Node-injected loaders.

**Why necessary:** Align server-rendered paths with Preview fail closed and prevent consent fallback.

**Regression risk:** Medium.

- `server.js` is highly mixed and must be hunk-only.
- `gtm-config.js` must be available in serverless bundle.
- Demo pages have separate handling and may not receive the GTM loader; no claim of tracking parity.
- Shared module loading and exact environment behavior require build/deployment.

**Status:** **APPROVE FOR PREVIEW CANDIDATE REVIEW** hunk-wise; **CANNOT VERIFY WITHOUT ISOLATED PREVIEW** for runtime/bundle.

### G6 — Vercel function bundle

**File:** `vercel.json`

**Original code:** did not include `gtm-config.js`.

**New code:** adds `gtm-config.js` to `api/server.js` includeFiles.

**Why necessary:** Server bundle can require the helper.

**Regression risk:** Low if include glob syntax is valid.

**Dependencies:** `server.js` require and helper file.

**Status:** **APPROVE FOR PREVIEW CANDIDATE REVIEW** hunk-wise.

### G7 — package/test hunk

**Files:** `package.json`, `scripts/test-preview-isolation.js`

**Original code:** no preview isolation script.

**New code:** network-free helper assertions exposed via npm script.

**Why necessary:** Regression check for routing/GTM helper policy.

**Regression risk:** Low. Test only helper behavior and no network/database side effects.

**Status:** **APPROVE FOR PREVIEW CANDIDATE REVIEW**.

### G8 — SEO smoke-test GTM hunks

**File:** `scripts/seo-smoke-test.js`

**Original code:** no helper assertions/bundle check.

**New code:** focused helper assertions plus bundle inclusion assertion, but file is also database/form/application workflow script.

**Why necessary:** Can assert policy in a broader suite, but not safe to run wholesale here.

**Regression risk:** Low for assertions, high operationally if full script is run.

**Status:** **REQUIRES CORRECTION**: extract focused assertions or explicitly document safe invocation before candidate test inclusion. Do not include full script for this minimum isolation candidate.

## 6. Duplicate and built-in GTM fallback review

Additional fallback references were found in `server.js`, Next call sites, and `public/site.js`/other scripts. The working-tree policy is centralized, but static search alone cannot prove no independent path remains outside reviewed files or generated bundles.

- Next catch-all/project call sites use `getGtmId`.
- `components/SitePageEffects` no-ops empty ID.
- Server and static HTML loaders guard empty ID.
- `public/site.js` removed local fallback constant.
- `__site-config.js` can expose resolved `GTM_ID`; server helper should produce empty in Preview.
- Duplicate prevention uses `window.__gtmStarted`.

Preview cannot intentionally load the built-in container through reviewed loaders when the resolver returns empty. A separate/custom loader or unreviewed bundle could still violate this; deployed network verification is required.

## 7. Regression and dependency assessment

| Area | Expected effect | Risk |
|---|---|---|
| Homepage/catch-all | Shared resolver replaces inline fallback | Low with module bundled; Preview tracking disabled |
| Project detail | API origin changes and GTM resolver | Medium: project pages can fail closed; API host metadata and backend availability required |
| Project listing | No direct helper change; relative API path unchanged | Low; separate backend/configuration may still affect runtime |
| Contact | No direct change from these fixes | No added route impact |
| Admin/private routes | Project helper not used; GTM policy may affect tracking only | Low; server availability remains infrastructure-dependent |
| SEO/canonicals | No canonical hunk in fixes | Low; project SSR failure can affect metadata rendering |
| Sitemap/llms | No direct routing change | No code-level unblocking; backend/infrastructure remains separate |

Dependencies:

`project-api-origin.js` -> `app/project/[slug]/page.jsx` -> Vercel runtime metadata -> same deployment API route/backend.

`gtm-config.js` -> Next call sites and `server.js` -> `vercel.json` includeFiles -> rendered `window.GTM_ID/window.loadTagManager` -> consent -> GTM script.

## 8. Per-hunk decisions

| Hunk | Status | Reason |
|---|---|---|
| P1 new `project-api-origin.js` | CANNOT VERIFY WITHOUT ISOLATED PREVIEW | Fail closed and no Production fallback statically, but deployment host/project identity and Vercel metadata need runtime confirmation |
| P2 project page API call | APPROVE FOR PREVIEW CANDIDATE REVIEW | Correct confirmed fallback removal; hunk-only and Preview runtime gate |
| P3 project page GTM call | APPROVE FOR PREVIEW CANDIDATE REVIEW | Unified policy; module runtime gate |
| G1 `gtm-config.js` | REQUIRES CORRECTION / OWNER APPROVAL | Policy is correct for fail closed but exact environment semantics and approval of Preview tracking-disablement need confirmation |
| G2 Next shared resolver call sites | APPROVE FOR PREVIEW CANDIDATE REVIEW | Hunk-safe, pending module/bundle/runtime |
| G3 client loader guard | APPROVE FOR PREVIEW CANDIDATE REVIEW | Simple no-load guard |
| G4 remove public legacy fallback | APPROVE FOR PREVIEW CANDIDATE REVIEW | Hunk-safe; mixed file whole-copy must not be used |
| G5 server resolver/load guards | APPROVE FOR PREVIEW CANDIDATE REVIEW | Hunk-safe, server bundle/runtime gate |
| G6 Vercel helper include | APPROVE FOR PREVIEW CANDIDATE REVIEW | Bundle dependency is explicit |
| G7 package/test script | APPROVE FOR PREVIEW CANDIDATE REVIEW | Network-free helper tests |
| G8 SEO smoke GTM hunks | REQUIRES CORRECTION | Full script unsafe/operationally broad; extract or separately invoke focused checks |

## 9. Proposed candidate file list

Hunk-only/whole-file status:

- `project-api-origin.js` — approved whole new file for candidate review, pending runtime gate.
- `app/project/[slug]/page.jsx` — project API origin and GTM hunks only.
- `gtm-config.js` — approved new helper for candidate review, owner policy gate.
- `app/[[...slug]]/page.jsx` — resolver import/replacement hunk only.
- `components/SitePageEffects.jsx` — empty-ID loader guard hunk only.
- `public/site.js` — legacy fallback removal hunk only.
- `server.js` — resolver import/use and loader guard hunks only.
- `vercel.json` — `gtm-config.js` includeFiles hunk only.
- `package.json` — test script hunk only.
- `scripts/test-preview-isolation.js` — approved whole file for local helper tests.

No whole mixed file should be considered approved solely from these hunk statuses.

## 10. Excluded files/reasons

- `public/robots.txt`: separate unapproved crawler policy change.
- `scripts/seo-smoke-test.js`: exclude from minimum candidate until focused assertions are extracted or separately safety-reviewed.
- 59-file broad branch/commit range: unrelated redesign, SEO/content and demo changes.
- All unrelated worktree changes and reports not runtime dependencies.
- Database/storage, migration, seed, form, and external integration workflows.

## 11. Remaining owner/infrastructure blockers

- Redacted proof of isolated Preview database/storage resources and Preview-scoped credentials.
- Approval or rejection of fail-closed Preview tracking disablement.
- If dedicated Preview GTM is desired, owner confirmation of container identity and its destination isolation.
- Confirm Vercel runtime `VERCEL_ENV`/`VERCEL_URL` behavior for the exact deployment.
- Isolated Preview deployment authorization and non-mutating route/network verification.
- Sanitized project data only if project-detail/sitemap acceptance is in scope.

## 12. Exact next recommended action

Prepare an exact hunk-selected patch/diff for only P1/P2, G1/G2/G3/G4/G5/G6 and test support, without staging or committing. Before candidate assembly, obtain owner acceptance of Preview GTM fail closed and confirmation of Vercel runtime metadata semantics. Do not deploy or treat infrastructure as isolated on assumption.

## 13. Validation performed

- `npm run test:preview-isolation`: passed.
- `node --check gtm-config.js`: passed.
- `node --check project-api-origin.js`: passed.
- `node --check scripts/test-preview-isolation.js`: passed.
- `git diff --check`: passed; existing LF/CRLF normalization warnings were emitted.
- No build, database, storage, network, form, migration, or deployed Preview test was run.

## 14. Final safety confirmation

- No source files modified.
- No existing user changes discarded.
- No files staged or unstaged.
- No commits or pushes.
- No deployments.
- No database or storage access.
- No external configuration changes.
- No Production impact.
