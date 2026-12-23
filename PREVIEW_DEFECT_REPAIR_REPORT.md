# Preview Defect Repair Report

**Audit date:** 2026-12-19  
**Local branch / commit:** `deploy/render-neon-r2` / `8b20451`  
**Preview inspected in the existing health report:** `measurement/seo-ga4-setup` / `e28caf6`  
**Preview URL:** `https://eaglebytes-38az8zlhm-aarovia1.vercel.app`

## Executive summary

The reported Preview failures are not all the same defect. The homepage API, sitemap, and other backend-served routes are blocked because the Preview deployment lacks required Preview configuration and the backend fails during startup. The local source already contains repairs for `/contact`, `llms.txt`, and the Tavola demo that are absent from the inspected Preview commit. A local GTM change was made to prevent a Preview build from falling back to the built-in container. The reported portfolio poster exists and is valid locally and in the inspected Preview commit; its delivery failure was not reproduced.

No Preview deployment or live endpoint was tested as part of this repair. No database or storage connection was made, no schema was initialized, and no contact form was submitted.

| Defect | Status |
|---|---|
| `/api/projects` and `/api/site-settings` failures | **CONFIRMED INFRASTRUCTURE BLOCKER** |
| `/contact` returns 404 on inspected Preview | **FIXED LOCALLY** |
| `/sitemap.xml` returns 500 | **CONFIRMED INFRASTRUCTURE BLOCKER** |
| `/llms.txt` returns 500 on inspected Preview | **FIXED LOCALLY**; live response remains **NOT VERIFIED** |
| Tavola demo unavailable / interaction script missing | **FIXED LOCALLY**; live interaction remains **NOT VERIFIED** |
| Kolibri portfolio poster reported broken | **NOT REPRODUCED** locally |
| Preview may load the built-in GTM fallback | **FIXED LOCALLY**; live tracking behavior remains **NOT VERIFIED** |

## 1. Homepage API errors

**Status: CONFIRMED INFRASTRUCTURE BLOCKER**

The health report identifies failures for:

- `GET /api/projects`, requested by the homepage project listing.
- `GET /api/site-settings`, requested by `public/site.js` for site settings and branding.

The Vercel rewrite sends `/api/:path*` to `api/server.js`, which loads `server.js`. The backend checks `JWT_SECRET` (minimum 24 characters) before initializing the request handlers. The authenticated Preview configuration findings record that Preview variables are absent; `DATABASE_URL` was confirmed Production-only. The startup guard therefore fails before either endpoint handler can respond. Full backend configuration also requires `DATABASE_URL`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BUCKET`, `MEDIA_PUBLIC_URL`, and `PRIVATE_MEDIA_BUCKET`. Setting only `JWT_SECRET` would not make the application fully configured.

This is a configuration failure, not evidence that either endpoint needs a fallback or that the database is reachable. No endpoint was called during this local investigation, and no database or storage connection was attempted. No code change was made to mask the startup error.

**Owner action:** provision and authorize the dedicated Preview resources and Preview-scoped settings documented in `PREVIEW_INFRASTRUCTURE_PROVISIONING_PLAN.md`. Configure `SEED_DEMO=false`; do not copy Production secrets or point Preview at Production resources.

## 2. Contact route

**Status: FIXED LOCALLY**

The inspected Preview commit `e28caf6` has no `/contact` redirect, explaining its 404. Current local source in `next.config.js` redirects `/contact` to `/#start`; the homepage content provides the `start` enquiry-section target. This retains the existing enquiry flow instead of inventing contact details or a second form.

The redirect and target were already present in local `HEAD`; they were not changed during this task. The local production build passed. No form was submitted, and the deployed Preview redirect was not re-tested.

## 3. Sitemap

**Status: CONFIRMED INFRASTRUCTURE BLOCKER**

The sitemap is intentionally generated dynamically by `server.js` and routed to the backend by `vercel.json`. There is no `public/sitemap.xml` that would shadow it. The generator includes public static/service/demo routes and eligible published project routes; it does not add API or private routes and filters out ineligible project records. The `/contact` redirect is not included as a canonical sitemap entry.

The observed Preview 500 is consistent with the backend startup failure described above: the request cannot reach the sitemap handler while required Preview configuration is absent. No static sitemap was restored, and no change was made to sitemap generation. A successful response and its final XML remain **NOT VERIFIED** until the Preview backend is correctly configured and an authorized deployment can be tested.

## 4. `llms.txt`

**Status: FIXED LOCALLY; deployed response NOT VERIFIED**

Current local source has `public/llms.txt`, reads it in the backend, serves it as plain text, and includes it in the Vercel function bundle. The inspected Preview commit predates this file/handler. Its observed 500 is also consistent with the backend failing during initialization; once initialization is repaired, that older commit would still need the local `llms.txt` change to serve the document.

The existing document uses the canonical EagleBytes domain and existing business information. Its actual HTTP status and `Content-Type` on Preview were not independently tested during this task.

## 5. Tavola demo

**Status: FIXED LOCALLY; live interaction NOT VERIFIED**

The inspected Preview commit's Tavola fixture references `/demo/tavola/react-interactions.js`, which is not present in the deployed source. Current local `app/demo/content/tavola.json` instead references the recovered Next runtime chunks under `public/demo/tavola/_next/static/chunks/`; those files exist locally. The repository history contains the earlier standalone Tavola page, and the current local fixture/runtime is the recovered implementation. The existing `SEO_MONITORING_REPORT.md` records prior local interaction checks; those checks were not repeated here.

The Preview's backend 500 prevents a meaningful interaction check against the inspected deployment. No new interaction behavior was invented. The current local changes must reach an approved Preview deployment before the fix can be verified there.

## 6. Portfolio image

**Status: NOT REPRODUCED locally**

The reported broken image is `/demo/media-posters/demo-867a45c0aade.webp`, referenced by the Kolibri project poster data. The file is a valid WebP and exists both locally and in the inspected Preview commit; the associated source video also exists. No unrelated replacement image was used.

The previous browser report recorded a failed image load, but the failure could not be reproduced from the local asset evidence. Its cause may be in Preview delivery, caching, or request behavior; that remains **NOT VERIFIED**. If it persists after an authorized deployment, verify the exact asset response from Preview before changing the project data.

## 7. GTM isolation

**Status: FIXED LOCALLY; live tracking NOT VERIFIED**

Before this change, server-rendered pages, Next pages, and the legacy site script could use the built-in GTM fallback when `GTM_ID` was unset or invalid. Consent defaults to denied, but accepting analytics consent invokes the loader. Therefore, a Preview could load the built-in container after consent; the exact destination and successful event delivery were not independently verified in this task.

Added `gtm-config.js` as the shared resolver and updated all identified initialization paths. It disables the built-in fallback in Vercel Preview, rejects invalid IDs and the built-in ID there, and permits an explicitly configured, valid, non-default Preview container. Production and local fallback behavior remain unchanged. The client and server-side consent loaders now no-op when the resolved ID is empty. The helper is included in the Vercel function bundle, and focused assertions cover Preview rejection/acceptance and Production fallback behavior.

**Owner action:** leave `GTM_ID` unset in Preview to keep tracking disabled, or configure a dedicated Preview container ID only after owner approval. Do not copy the Production container setting into Preview.

## Files changed in this task

- Added `gtm-config.js`.
- Updated `server.js`, `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`, `components/SitePageEffects.jsx`, and `public/site.js` to use or respect Preview-safe GTM resolution.
- Updated `vercel.json` to include the shared resolver in the function bundle.
- Added focused GTM assertions and the bundle inclusion assertion to `scripts/seo-smoke-test.js`.
- Added this report.

Existing local work was preserved. In particular, the pre-existing modification to `public/robots.txt` and the previously untracked Preview reports were not edited or removed.

## Validation

| Check | Result |
|---|---|
| `npm run build` | **PASSED** |
| `npm run validate:seo-content` | **PASSED** — 8 primary routes and 13 service routes |
| `npm run validate:service-pages` | **PASSED** — 13 service pages |
| `git diff --check` | **PASSED** |
| Focused GTM resolver assertions | **PASSED** |
| JavaScript syntax checks for changed runtime/test files | **PASSED** |
| Contact, sitemap, llms, route/bundle static assertions | **PASSED** |
| Poster signature and source-file checks | **PASSED** |
| `npm run test:seo` | **BLOCKED / NOT RUN** — the suite initializes a temporary SQLite schema and posts a test enquiry, both prohibited for this task |
| `npm run test:seo:html` | **BLOCKED / NOT RUN** — it requires a running site and traverses routes that depend on the unavailable backend; running it would not provide a safe test under the restrictions |

The successful build validates Next compilation and static generation; it does not validate the Vercel backend, Preview database, storage, or deployed HTTP behavior.

## Remaining owner actions and release status

1. Provision and explicitly authorize dedicated Preview PostgreSQL and storage resources, then add the required Preview-scoped settings. Keep Preview isolated from Production; set `SEED_DEMO=false`.
2. Keep Preview tracking disabled or provide an approved dedicated Preview `GTM_ID`.
3. After explicit owner approval for deployment, deploy the intended local changes to Preview only and verify `/contact`, API endpoints, sitemap, `llms.txt`, Tavola interactions, and the poster response without submitting forms or altering data.
4. Re-run the blocked test suites only after a safe, authorized test environment is available.

**Final readiness:** local code changes are prepared, but Preview is **BLOCKED** pending infrastructure and authorization. No commit, push, deployment, Production change, database/storage access, schema initialization, or form submission occurred.
