# EagleBytes Final Preview Blocker Register

**Reconciliation date:** 2026-12-20

**Repository:** `C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app`

**Branch / HEAD:** `deploy/render-neon-r2` / `8b204517ba75887054d7091fb7bfc0582696f32c`

**Decision:** **PREVIEW RELEASE BLOCKED**

This register reconciles the prior reports with the current local test and read-only Git comparison. It does not authorize configuration changes, resource access, staging, commit, push, deployment, or Production activity.

Severity is release priority, not a CVSS score: **P0** blocks a safe Preview release; **P1** blocks acceptance of affected functionality; **P2** is a separate owner decision that can remain excluded from a narrowly scoped release.

## Reconciled evidence

### Isolation test

`npm run test:preview-isolation` **PASSED** when run from the repository directory. The first invocation ran from the parent folder and correctly reported a missing script there; it was rerun from the actual repository and printed `Preview isolation checks passed.`

The test is a no-network set of assertions against the pure `project-api-origin.js` and `gtm-config.js` helpers. It covers:

- On Vercel, using a valid `VERCEL_URL` deployment hostname and ignoring `BACKEND_URL`.
- Failing closed when the Vercel deployment hostname is absent or invalid, including when `BACKEND_URL` points to the official website.
- Detecting Preview from `VERCEL_ENV` alone.
- Preserving local `BACKEND_URL` normalization and the loopback default.
- Suppressing GTM in Preview even when an ID is supplied, suppressing it for unknown/non-production Vercel environments, and preserving Production and local fallback behavior.

It does **not** exercise the Next.js page, API rewrite, consent UI, actual network requests, Vercel settings, deployed code, or Preview resource identity. It is useful unit evidence, not proof of deployed isolation.

### Project-page routing and Production fallback

- The earlier committed branch version of `app/project/[slug]/page.jsx` could fall back to `https://www.eaglebytes.in` for its server-rendered project API request when Vercel lacked `BACKEND_URL`. That absolute request bypassed the deployment-local rewrite.
- The current **working tree** routes through `project-api-origin.js`: on Vercel it accepts only a validated `*.vercel.app` deployment host, ignores `BACKEND_URL`, and errors before fetching if that host is missing or invalid. `SITE_URL` remains for canonical/schema URLs, not as the API origin.
- Browser API clients use relative `/api` paths, and the checked-in Vercel rewrite routes those requests to the same deployment. This code path is supported by source inspection; it has not been observed in a deployed Preview after remediation.
- The helper and test are untracked, and the related source changes are unstaged. The committed branch still contains the original risky fallback. A push or deployment that omits the local diff would not contain the fix.

### Deployed Preview and GTM

The inspected Ready Preview was `e28caf6` on `measurement/seo-ga4-setup`, not the current branch/HEAD. It predates the local fail-closed routing and GTM changes. The earlier health report observed Google Analytics collection attempts from that Preview origin; successful delivery and destination were not confirmed. Therefore, local GTM suppression is **present in the working tree**, while deployed Preview isolation is **not verified**.

The current local GTM resolver returns no ID for Preview and other non-production/unknown Vercel environments, including if `GTM_ID` is supplied. The older `PREVIEW_RESOURCE_SETUP_STATUS.md` and `PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md` describe the prior deployed/source state where an unset ID could fall back to a built-in container. Those findings remain relevant to the old deployment, not proof of the current local resolver's behavior after deployment.

### Contact, homepage APIs, sitemap, `llms.txt`, and Tavola

- **Contact:** `/contact` returned 404 on the inspected old Preview. Current local code redirects it to `/#start`, and local content includes the `start` target. The target and redirect have not been verified together on a current Preview; no form was submitted.
- **Homepage APIs:** the old Preview reported 500s for `GET /api/projects` and `GET /api/site-settings`. The backend checks `JWT_SECRET` and requires database/storage configuration. Missing Preview variables are confirmed; startup failure is a well-supported explanation, but the repaired/current application has not been deployed and checked.
- **Sitemap:** the intended implementation is dynamic in `server.js`, routed through the backend; the obsolete static `public/sitemap.xml` is absent from the current committed branch. The old Preview returned 500. This is consistent with backend startup/configuration failure, but a valid XML response and route exclusions have not been verified after provisioning/deployment.
- **`llms.txt`:** the current committed branch includes `public/llms.txt`, a plain-text handler, and bundle configuration; the old Preview predates the fix and returned 500. The live status/content type remain unverified. Backend initialization can block the handler.
- **Tavola:** local fixture/chunks are present, but the Preview route returned 500. Prior browser tabs on ports 3200, 3210, and 3300–3910 showed inconsistent or different builds. The read-only process check found no application listener on ports 3000–3999 at audit time; the only listener in that range was `mysqld` on 3306, and the observed Node processes were Copilot/CUA runtime processes. Open tabs therefore represented loaded/stale page contexts, not a page tied to a live local app process. Why those servers had exited is unknown. A previous 3910 tab advanced dish 02 to 03, but that result is not attributable to a current serving PID/source and does not establish reliable local or deployed behavior.

### Preview infrastructure

The Vercel Project filter reported no Preview variables and no Development variables; `DATABASE_URL` was confirmed Production-only. Required Preview variable names are absent. The existence of a dedicated Preview PostgreSQL resource or Preview object-storage buckets is **not verified**: the prior authenticated provider inspection did not establish resource inventories, and no connection was made. Do not infer cloud resources are absent solely from missing Vercel variables.

The report set requires a dedicated SSL-enabled pooled Preview PostgreSQL resource; separate public-media and private-archive buckets; Preview-only credentials; correct HTTPS `MEDIA_PUBLIC_URL`; and CORS restricted to the approved Preview origin, `PUT`, and `Content-Type`. `SEED_DEMO=false` is also required. No values were read.

### Git and local changes

The current read-only Git comparison still reports `deploy/render-neon-r2` **5 commits ahead, 0 behind** `origin/deploy/render-neon-r2`. The committed upstream-to-HEAD delta is **59 files, 3,117 insertions, and 436 deletions**. The five commits are:

1. `9b37679` — Update homepage project showcase and SEO
2. `bbf10e7` — Keep carousel controls clear of mobile dock
3. `6a4adaa` — Drive homepage projects from page scrolling
4. `37f9249` — Make homepage projects open their detail pages
5. `8b20451` — Prepare EagleBytes Vercel release candidate

The complete 59-path classification is already in [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md); the current `git diff --name-status @{u}...HEAD` count matches its 59-file inventory. Do not push this contiguous range as a selective release.

At reconciliation time there were no staged files, 9 modified tracked files, and 14 untracked files. The active-worktree modifications include the local isolation changes; `gtm-config.js`, `project-api-origin.js`, and `scripts/test-preview-isolation.js` are untracked. This new register is an additional untracked report. `public/robots.txt` is a separate modified tracked file outside the 59-file committed delta; it remains untouched and requires a separate owner decision.

## Blocker register

### B1 — Preview database, storage, and runtime configuration

- **Finding:** No verified isolated Preview database/storage resources or Preview-scoped backend configuration are available. The project is not safe to treat as a functioning Preview backend.
- **Evidence source:** [PREVIEW_RESOURCE_SETUP_STATUS.md](./PREVIEW_RESOURCE_SETUP_STATUS.md), [PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md](./PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md), [DATABASE_URL_DISCREPANCY_REPORT.md](./DATABASE_URL_DISCREPANCY_REPORT.md), [PREVIEW_DEFECT_REPAIR_REPORT.md](./PREVIEW_DEFECT_REPAIR_REPORT.md).
- **Status:** **Confirmed** that Vercel Preview/Development variable scopes are empty and `DATABASE_URL` is Production-only. **Unverified** whether dedicated cloud resources already exist.
- **Severity:** **P0**
- **Owner or developer:** Owner provisions or identifies resources and configures Vercel; developer reviews redacted evidence only.
- **Exact resolution requirement:** Identify a dedicated Preview PostgreSQL resource with provider-enforced SSL and pooled connection; separate Preview public-media and private-archive buckets; Preview-only credentials; HTTPS endpoint/region and matching `MEDIA_PUBLIC_URL`; exact-origin CORS for `PUT`/`Content-Type`; Preview-only variables `DATABASE_URL`, `JWT_SECRET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BUCKET`, `MEDIA_PUBLIC_URL`, `PRIVATE_MEDIA_BUCKET`; set `SEED_DEMO=false`. `ADMIN_EMAIL`/`ADMIN_PASSWORD` are needed only if admin testing is explicitly included. Confirm no Production resource or credential is reused.
- **Resolution type:** Owner infrastructure/Vercel access; redacted evidence review. Any database/storage connectivity or schema test needs separate explicit authorization and is not required for this report.

### B2 — Selective candidate must include the project API fail-closed fix

- **Finding:** The previously committed project-page fallback could route a Vercel Preview's server-rendered project fetch to the Production hostname. The working-tree fix is not part of the committed branch.
- **Evidence source:** [PREVIEW_PRODUCTION_ISOLATION_AUDIT.md](./PREVIEW_PRODUCTION_ISOLATION_AUDIT.md), current `app/project/[slug]/page.jsx`, `project-api-origin.js`, and the passing focused test.
- **Status:** **Confirmed in the earlier committed code; fixed locally; deployed behavior unverified.**
- **Severity:** **P0**
- **Owner or developer:** Developer prepares and reviews the narrow patch; owner authorizes Preview deployment.
- **Exact resolution requirement:** Include `project-api-origin.js` and its call-site change in the approved candidate. Ensure the Preview host is a validated deployment-local `*.vercel.app` URL; do not reintroduce a Production `SITE_URL` or `BACKEND_URL` fallback. Run build and focused tests, then verify the deployed project request uses only the Preview deployment and fails closed if its host is unavailable.
- **Resolution type:** Code change and Preview deployment; no Production request is necessary or permitted for verification.

### B3 — Deployed Preview GTM/analytics isolation

- **Finding:** Local code suppresses Preview GTM, but the inspected Preview predates that code. Earlier analytics collection attempts were observed from the Preview origin.
- **Evidence source:** [PREVIEW_PRODUCTION_ISOLATION_AUDIT.md](./PREVIEW_PRODUCTION_ISOLATION_AUDIT.md), [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md), and current `gtm-config.js`/loader changes.
- **Status:** **Local fix present; old deployed state evidenced; current deployed behavior unverified.** Successful analytics delivery was not established.
- **Severity:** **P0**
- **Owner or developer:** Developer includes the resolver and all loader guards; owner authorizes Preview deployment and accepts the tracking policy.
- **Exact resolution requirement:** Keep the local Preview fail-closed changes in the candidate. After an approved Preview deployment, inspect rendered markup and passive network activity to verify no GTM/Google Analytics requests occur. Do not change consent, trigger analytics events, or configure a Production container. The current code intentionally disables GTM for all Preview and non-production/unknown Vercel environments.
- **Resolution type:** Code candidate and Preview deployment; passive browser inspection only.

### B4 — Backend API routes and dependent sitemap runtime

- **Finding:** Old Preview requests to `/api/projects` and `/api/site-settings` returned 500; `/sitemap.xml` also returned 500. The backend requires auth/database/storage configuration before serving these routes.
- **Evidence source:** [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md), [PREVIEW_DEFECT_REPAIR_REPORT.md](./PREVIEW_DEFECT_REPAIR_REPORT.md), and the Vercel scope evidence above.
- **Status:** **Observed failures confirmed on the old Preview; missing configuration confirmed; current runtime cause and post-fix responses unverified.**
- **Severity:** **P0**
- **Owner or developer:** Owner supplies isolated resources and Preview settings; developer validates code and performs only owner-authorized non-mutating Preview GET checks.
- **Exact resolution requirement:** After B1, deploy the approved code to Preview. Verify the two API GETs return expected non-error responses without creating or changing data. Verify `/sitemap.xml` returns valid XML with canonical public URLs and excludes API/private/noindex paths. Do not use Production data or restore the removed static sitemap as a workaround.
- **Resolution type:** Infrastructure/configuration and authorized Preview deployment; no source fallback should be added to conceal missing infrastructure.

### B5 — Contact route on the deployed Preview

- **Finding:** `/contact` returned 404 on the inspected Preview. Current local code redirects to `/#start`, but deployment and target behavior are not established.
- **Evidence source:** [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md), [PREVIEW_DEFECT_REPAIR_REPORT.md](./PREVIEW_DEFECT_REPAIR_REPORT.md), and [RELEASE_READINESS_REVIEW.md](./RELEASE_READINESS_REVIEW.md).
- **Status:** **Old Preview failure confirmed; local redirect/anchor present; deployed behavior unverified.**
- **Severity:** **P1**
- **Owner or developer:** Developer includes the redirect and verifies the target; owner authorizes Preview deployment.
- **Exact resolution requirement:** On the deployed Preview, make a non-submitting GET to `/contact`; verify the intended permanent redirect and final page, confirm the `#start` enquiry section exists and renders on desktop/mobile. Do not submit the form.
- **Resolution type:** Code already present locally plus Preview deployment and browser verification.

### B6 — `llms.txt` response

- **Finding:** The old Preview returned 500 for `/llms.txt`. Current local source contains the file, plain-text handler, and bundle inclusion, but that code and runtime response are not verified on the deployment.
- **Evidence source:** [PREVIEW_DEPLOYMENT_HEALTH_REPORT.md](./PREVIEW_DEPLOYMENT_HEALTH_REPORT.md), [PREVIEW_DEFECT_REPAIR_REPORT.md](./PREVIEW_DEFECT_REPAIR_REPORT.md), and [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md).
- **Status:** **Local implementation present; old Preview failure observed; deployed status/content type unverified.**
- **Severity:** **P1**
- **Owner or developer:** Developer includes and validates the endpoint; owner authorizes Preview deployment.
- **Exact resolution requirement:** After the backend is configured and candidate deployed, verify HTTP success, `text/plain`, and content accuracy against approved visible business information. Do not add unsupported claims.
- **Resolution type:** Code candidate, infrastructure/configuration from B1, and Preview deployment.

### B7 — Tavola process provenance and reliable interaction

- **Finding:** Old Preview Tavola returned 500. Local browser tabs showed different builds and no live serving application could be tied to the inspected ports.
- **Evidence source:** [PREVIEW_PRODUCTION_ISOLATION_AUDIT.md](./PREVIEW_PRODUCTION_ISOLATION_AUDIT.md), [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md), and [PREVIEW_DEFECT_REPAIR_REPORT.md](./PREVIEW_DEFECT_REPAIR_REPORT.md).
- **Status:** **Local fixture/assets present; earlier 3910 interaction was repeatable in a loaded tab but not process-attributable; clean local and deployed interaction unverified.**
- **Severity:** **P1 if Tavola is in release scope; otherwise exclude it from the candidate.**
- **Owner or developer:** Developer runs one identified clean local build/process and checks the Preview demo after authorized deployment.
- **Exact resolution requirement:** If included, verify the expected dish transition (02 to 03), required assets, console errors, and failed requests against one identified app process/build and then the intended Preview deployment. Do not mutate backend data or invent interaction behavior.
- **Resolution type:** Local process/build verification and Preview deployment. The prior listeners were absent at inspection time; why they exited is unknown.

### B8 — Sanitized project data for project-detail verification

- **Finding:** No owner-approved sanitized Velluto export/publication decision is available. The checked-in demo fixture is not a database export and does not prove Preview project records or media.
- **Evidence source:** [PREVIEW_RESOURCE_SETUP_STATUS.md](./PREVIEW_RESOURCE_SETUP_STATUS.md), [PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md](./PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md), and [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md).
- **Status:** **Missing** from the evidence set; no database was queried or imported.
- **Severity:** **P1 for project-detail/sitemap acceptance; not required for static route checks.**
- **Owner or developer:** Owner supplies and approves sanitized public content and publication status; developer validates the record shape without importing it.
- **Exact resolution requirement:** Provide approved route-safe project fields and rights-cleared public media references, or designate an approved synthetic fixture. Exclude user/subscriber data, private archives, enquiries, credentials, private prompts, and Production data. Do not import without separate authorization.
- **Resolution type:** Owner content approval; database import, if desired, requires separate explicit authorization.

### B9 — Broad branch and unreviewed working-tree changes

- **Finding:** The five-commit branch delta is 59 files and includes unrelated carousel, SEO/content, demo, and documentation work. The local safety fixes are unstaged/untracked, and a push of `HEAD` alone would omit them; pushing the full branch would include the broad committed delta.
- **Evidence source:** Current read-only `git status`, `git rev-list`, `git diff --stat/name-status @{u}...HEAD`, and [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md).
- **Status:** **Confirmed.** Five ahead, zero behind; 59 committed paths; no staged files. At audit time, 9 tracked files were modified and 14 untracked files existed before adding this register.
- **Severity:** **P0**
- **Owner or developer:** Developer prepares a clean, hunk-selected candidate and review manifest; owner explicitly authorizes any push/deployment.
- **Exact resolution requirement:** Use the manifest's selective allow-list and dependencies, include the required local isolation changes, exclude unrelated files, and review the exact candidate diff from its intended base. Do not push the contiguous five-commit range or deploy the current worktree wholesale.
- **Resolution type:** Code/release preparation and explicit deployment approval; no Git operation is authorized by this report.

### B10 — `robots.txt` remains a separate owner decision

- **Finding:** `public/robots.txt` is a modified tracked file outside the 59-file committed delta and changes crawler access.
- **Evidence source:** Current `git status`, [RELEASE_READINESS_REVIEW.md](./RELEASE_READINESS_REVIEW.md), [PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md](./PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md), and [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md).
- **Status:** **Modification confirmed; approval absent.**
- **Severity:** **P2; exclude from this Preview candidate unless separately approved.**
- **Owner or developer:** Owner decides whether the policy change is intended; developer keeps it isolated.
- **Exact resolution requirement:** Preserve the modification unchanged while preparing the candidate; do not stage or include it by accident. Obtain explicit owner decision before any future crawler-policy change.
- **Resolution type:** Owner approval; no code change or crawler-policy change is requested here.

### B11 — Latest-code release validation is incomplete

- **Finding:** The focused isolation test passes, but the latest working-tree isolation changes have not been validated by a post-change build or deployed route/network tests.
- **Evidence source:** Current `npm run test:preview-isolation` result; [PREVIEW_DEFECT_REPAIR_REPORT.md](./PREVIEW_DEFECT_REPAIR_REPORT.md); [PREVIEW_PRODUCTION_ISOLATION_AUDIT.md](./PREVIEW_PRODUCTION_ISOLATION_AUDIT.md).
- **Status:** **Focused helper tests passed.** The earlier build result is historical and does not verify the later isolation edits. Full SEO suites were intentionally not run because they may initialize schemas, submit forms, or exercise database-dependent routes.
- **Severity:** **P1**
- **Owner or developer:** Developer runs the safe, approved build and focused tests on the exact candidate; owner authorizes any tests requiring Preview resources or deployment.
- **Exact resolution requirement:** Validate the exact release candidate with `npm run build`, `npm run test:preview-isolation`, static/content validations that do not access data, and `git diff --check`. Run only non-mutating route checks against the authorized Preview after B1 and candidate deployment. Do not run database/schema/form/storage tests without separate authorization.
- **Resolution type:** Local code validation plus owner-approved Preview deployment for HTTP behavior.

## Minimum evidence required to unblock Preview

1. **Owner resource evidence:** redacted provider/resource identities proving a dedicated Preview database with SSL and pooling, separate public/private buckets, Preview-only credentials, matching public-media URL, and approved CORS. Confirm names/scopes of Preview variables only; never share values. Set `SEED_DEMO=false`.
2. **Reviewed candidate evidence:** a clean, minimal candidate based on the approved manifest that includes the project API fail-closed fix and GTM suppression, excludes the `robots.txt` modification unless approved, and excludes unrelated portions of the 59-file range.
3. **Validation evidence:** successful build and focused isolation test on that exact candidate; document that full data-mutating suites were not run unless separately authorized.
4. **Deployment identity:** explicit owner authorization and a Ready Preview URL tied to the exact candidate commit, confirming it is not Production.
5. **Non-mutating Preview checks:** verified project/API routing remains on Preview; `/contact` redirect and `#start` target work; `/api/projects`, `/api/site-settings`, `/sitemap.xml`, and `/llms.txt` return expected safe responses; GTM/Analytics are not loaded; and Tavola interaction is verified only if it is in scope. Do not submit forms or create/update records.
6. **Content evidence where needed:** approved sanitized project fixture/export and publication/media rights for project-detail and dynamic sitemap acceptance.

Until these items are satisfied, the release decision remains **BLOCKED**. No source code was changed to create this register, and no environment, database, storage, Git, deployment, or Production action was performed.
