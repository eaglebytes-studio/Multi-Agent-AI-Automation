# EagleBytes Preview-to-Production Isolation Audit

**Audit time:** 2026-12-19 23:56 IST

**Repository checkout:** `C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app`

**Reviewed branch / commit:** `deploy/render-neon-r2` / `8b204517ba75887054d7091fb7bfc0582696f32c`

**Vercel project:** `aarovia1/eaglebytes`
**Result:** **The audit found a Production fallback. Local code remediation is now in place; deployment and infrastructure isolation remain NOT VERIFIED.**

During the initial audit, no environment values or secrets were inspected; no Production or external API requests, database/storage connections, browser actions that submit data, setting changes, source changes, or process termination occurred. After that audit, the user selected **“Fix all issues”** in the follow-up prompt. The local code-only remediations are recorded in section 10. No settings, deployments, databases, storage, or Production systems were changed or accessed.

## 1. Summary of findings

| Classification | Finding | Evidence and consequence |
|---|---|---|
| **WARNING — FIXED LOCALLY; deployment NOT VERIFIED** | The initial audit found the server-rendered project page could fetch project data from `https://www.eaglebytes.in` when `BACKEND_URL` was unset on Vercel. | The initial evidence was `app/project/[slug]/page.jsx:43-50`. The local follow-up now uses a validated deployment-specific `VERCEL_URL` and fails closed if unavailable; it ignores `BACKEND_URL` on Vercel. No Preview request was made, so deployed behavior remains unverified. |
| **WARNING — FIXED LOCALLY; deployment NOT VERIFIED** | The inspected Preview did not have verified GTM isolation. | The local follow-up now returns an empty GTM ID for Preview and non-production/unknown Vercel environments, even if a custom ID is configured. The inspected Preview (`e28caf6`) predates this code; prior reports observed analytics collection attempts from that deployment. |
| **NOT VERIFIED** | Database and storage isolation depends on environment configuration; the server does not establish that configured resources are Preview-specific. | `server.js:67-87`. Existing reports state `DATABASE_URL` is Production-scoped and absent from Preview/Development, with no Shared variables linked. Other resource-variable scopes were not individually verified. |
| **SAFE** | Browser API clients use relative same-origin paths; Vercel rewrites send those paths to the API handler in the same deployment. | `public/lib.js:70`, `vercel.json:10-17`, `api/server.js:33-43`. The separate server-side Production fallback found in the initial audit has been fixed locally; deployed behavior remains unverified. |
| **NOT VERIFIED** | No local Next.js/backend process was serving the inspected Tavola ports at audit time, and the open browser tabs contain different page builds. | Read-only listener check found no web listener on ports 3000–3999; port 3306 was a `mysqld` listener. Open browser pages therefore cannot be tied to a current app PID or source checkout. |
| **NOT VERIFIED** | Preview database/storage identity and Preview scopes for `BACKEND_URL`, IndexNow, and payment settings were not individually confirmed. | No values were read. Missing configuration is not evidence that a fallback is safe. |

**No confirmed authentication bypass or private Production-data exposure was found.** The inspected public project handler returns published project details to unauthenticated callers and withholds source and prompts unless access is granted (`server.js:259-261`). The confirmed issue is the cross-environment request and data dependency. No **CRITICAL** finding is confirmed by this evidence.

## 2. Complete project-page request flow

### Initial page request and server-side fetch

1. A browser requests `/project/{slug}` from its active deployment hostname.
2. Next.js invokes the server component in `app/project/[slug]/page.jsx`.
3. `getProject()` selects its API origin at `app/project/[slug]/page.jsx:43-46`:
   - If `BACKEND_URL` is set, it uses that value.
   - Otherwise, if `VERCEL === '1'`, the active branch uses `new URL(SITE_URL).origin`, where `SITE_URL` is `https://www.eaglebytes.in`.
   - Outside Vercel, it uses `http://127.0.0.1:${BACKEND_PORT || '3001'}`.
4. It makes a server-side `GET` to `/api/projects/{slug}` at `app/project/[slug]/page.jsx:47-50`. The Production-fallback request is an absolute URL, so it does not pass through the Preview deployment's same-origin API rewrite. No session cookie is sent.
5. In the Production-fallback case, the Production API handles the request. The public project handler returns published project fields; source code and prompts require authorization (`server.js:259-261`). This audit did not call the route.
6. Next.js renders the page with initial project data. After hydration, the browser refreshes project data only for an admin/subscriber through relative same-origin API paths (`public/site.js:184-191`).

### Same-origin browser API path

- The frontend API helper constructs relative `/api...` requests with same-origin credentials (`public/lib.js:70`).
- The homepage project component also uses relative `/api/projects` (`components/HomeProjects.jsx:47`).
- On Vercel, `vercel.json:10-17` rewrites `/api/:path*` to `/api/server?__path=/api/:path*` within the same deployment.
- `api/server.js:33-43` parses and validates the rewritten path, then forwards it to the server handler.
- The local Next rewrites to `BACKEND_URL` or loopback apply only when not on Vercel (`next.config.js:3-8,21-31`).

**Result:** the browser API path is deployment-local under the checked-in Vercel routing. The active branch's server-rendered project fetch is the Preview bypass: it can go directly to Production before the browser ever receives the page.

## 3. Production hostname and absolute-URL inventory

| File and lines | Use | Request/redirect behavior |
|---|---|---|
| `app/project/[slug]/page.jsx:8` | Defines `SITE_URL` as `https://www.eaglebytes.in`; used by canonical/schema URLs. | Also used as the API origin fallback at lines 43-50. This is the confirmed Preview-to-Production request path. |
| `server.js:14` | Defines the canonical `SITE_URL`; used for canonical, schema, sitemap and generated Production URLs (including lines 502, 517, 519-521, 525, 529-531, 686). | These uses are page/sitemap metadata, not project data fetches. |
| `server.js:166` | Compares request host against the `www`, apex and `eaglebytes.onrender.com` names. | Host comparison only. |
| `server.js:231-233` | IndexNow request target is `https://api.indexnow.org/indexnow`; Production host/URLs are payload data. | Outbound POST is associated with project mutations. It was not invoked. If enabled in Preview, it could submit Production URLs to IndexNow; `INDEXNOW_KEY` scope is unverified. |
| `server.js:556` | Uses `https://www.eaglebytes.in/demo/${slug}/` as the base for URL resolution. | URL parsing/base resolution only at this location; no fetch was made. |
| `server.js:666-667` | Canonical host redirect uses `https://www.eaglebytes.in`. | Redirect target when the incoming request matches the apex host or the configured HTTP-to-HTTPS canonicalization condition. A normal `*.vercel.app` Preview host does not match those Production aliases. A custom Preview alias/forwarded-host configuration was not tested. |
| `server.js:289` | Razorpay order creation targets `https://api.razorpay.com/v1/orders`. | Separate subscription flow, not project-page data retrieval. It was not invoked; `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` scopes were not inspected. |
| `server.js:704` | `MEDIA_PUBLIC_URL` may be used as a media redirect target. | Its value and scope were not inspected; it could be Production-facing if configured that way. No storage/media request was made. |
| `public/site.js:89,229,234` | `hello@eaglebytes.in` and `mailto:` links; line 166 displays an `eaglebytes.in` label for a relative live URL. | Not HTTP API targets. |
| `api/server.js:34` | Uses `http://vercel.local` as a synthetic URL-parsing base. | Not a Production hostname or outbound request. |
| `next.config.js`, `vercel.json` | No hardcoded `eaglebytes.in` hostname found in the routing configuration. | `BACKEND_URL` is configurable; Vercel API rewrites are same-deployment paths. |

## 4. Environment detection and configuration risks

No values were read. Names below are source references only.

| Variable / signal | Use and current assessment |
|---|---|
| `VERCEL` | Generic Vercel-runtime flag. `next.config.js:5,21-22` disables local rewrites when `VERCEL === '1'`; `server.js` uses the flag for startup/runtime branches. It does **not** distinguish Preview from Production, so it is insufficient to select a safe API origin. |
| `VERCEL_ENV` | The local GTM helper (`gtm-config.js:6-15`) checks exact `VERCEL_ENV === 'preview'`. This is not used to select the project API origin. If that condition does not match, the helper falls through to configured/default GTM behavior. |
| `VERCEL_URL` | The branch diff replaced its prior use with the Production `SITE_URL` fallback. The authorized local fix now uses a validated `*.vercel.app` deployment host for Vercel project-page requests and fails closed if it is missing or invalid. |
| `BACKEND_URL` | Used for local project-page SSR and local rewrites. The authorized local fix ignores it on Vercel so a Preview-scoped or mis-scoped value cannot override the deployment-local API origin. Its value and individual Vercel scope were not inspected. |
| `BACKEND_PORT` | Local loopback API fallback only when not on Vercel. |
| `DATABASE_URL` | Used for the PostgreSQL pool (`server.js:67-87`); there is no code-level Preview/Production identity check. Existing reports say Production-only and missing from Preview/Development. When absent, startup fails rather than falling back to Production. If configured in Preview with Production credentials, the application has no source-level guard to prevent that connection. No connection was attempted. |
| `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BUCKET`, `MEDIA_PUBLIC_URL`, `PRIVATE_MEDIA_BUCKET` | Used for object storage. Code does not verify that configured endpoints, credentials, or buckets belong to Preview. Values and scopes were not inspected; no storage access was attempted. |
| `GTM_ID` | The authorized local helper now returns an empty ID for Vercel Preview and non-production/unknown Vercel environments, regardless of configured ID. It preserves configured/default behavior for Vercel Production and local development. Existing reports record no Preview `GTM_ID`. |
| `NEXT_PUBLIC_*` | No references found in the traced app, API, frontend client, or routing configuration. Browser API calls are relative paths instead. |
| `INDEXNOW_KEY`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | Relevant to separate outbound side effects, not project-page retrieval. Their Preview scopes were not verified and no calls were made. |
| Other server settings | Source also references `PORT`, `JWT_SECRET`, `MAX_UPLOAD_MB`, `PRICE_MONTHLY`, `PRICE_YEARLY`, `NODE_ENV`, `DEMO_PAYMENTS`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `SEED_DEMO`, and `BIND_HOST`. No values were read. |

Existing deployment evidence identifies Vercel project `aarovia1/eaglebytes`, Production branch `main`, and `DATABASE_URL` in Production only; Preview and Development are missing that variable, and no Shared variables are linked. The report records the inspected Preview as lacking Preview-scoped configuration, but this audit did not inspect the Vercel dashboard or individual variable values. Treat `BACKEND_URL`, storage, and external-service scopes as **NOT VERIFIED**, not safe by absence.

## 5. GTM isolation

### Local source

- The initial audit found that `gtm-config.js` permitted a valid non-default ID in Preview and only recognized the exact `VERCEL_ENV === 'preview'` case.
- The authorized local change now makes `gtm-config.js` return an empty ID whenever it detects Vercel Preview or a non-production/unknown Vercel environment. It does not load a custom ID in Preview.
- `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`, `components/SitePageEffects.jsx:28-42`, `public/site.js:91-98,121`, and `server.js` use or guard the resolved ID. `vercel.json:4-7` includes the helper in the function bundle.
- Consent defaults to denied. A consent update can call `window.loadTagManager`, but the local loader returns without loading a script when the resolved ID is empty.

### Deployed status

The existing Preview deployment recorded by prior reports is `e28caf6`; it predates the local helper. The prior health report observed Google Analytics collection attempts from the Preview origin, without confirming their destination or successful delivery. **Deployed Preview isolation is WARNING / NOT VERIFIED.** No tracking settings changed and no analytics request/event was sent in this audit.

**Remediation status:** local Preview GTM is now disabled regardless of `GTM_ID`; unknown/non-production Vercel environments fail closed. Deployment and tracking-network behavior remain unverified and require an approved Preview deployment. No analytics event was sent.

## 6. Tavola process and source verification

Read-only inspection at audit time found:

- No application listener on ports `3000–3999`. The only listener in that range was `mysqld` on port `3306`, unrelated to the site. No database connection was made.
- The two `node` process entries were Copilot/CUA runtime executables, not a Next.js project server. No process was terminated.
- Shared browser tabs still showed pages at ports `3200`, `3210`, and `3300–3910`, but they are stale page contexts with no current serving PID.
- The `3210` tab loaded the older `/demo/tavola/react-interactions.js` variant, `/interaction-guard.js`, and a stylesheet. This differs from the current `app/demo/content/tavola.json` fixture, which references six local Next chunks: `2vq5a-o8h-nu9.js`, `3rxl-jt3pdxgx.js`, `turbopack-44hpjooxl8vt0.js`, `158myu8e_yme3.js`, `0-x7gsl176h0-.js`, and `1jq4o6yq14o4c.js`, plus `1_wx3hr47c0_v.css`.
- A `3200` tab showed a Next bundle set with an additional `0cz1d0mv5g_q7.js`; another open `3200/tavola-original.html` page showed `ERROR DYNAMIC_SERVER_USAGE`. An additional `3200` tab was a browser error page.
- Earlier local evidence in `SELECTIVE_PREVIEW_RELEASE_MANIFEST.md` recorded the already-loaded `3910` page advancing dish 02 to 03 in three controlled cycles. That did not identify a live serving process. This audit did not click the controls.
- The inspected local Tavola page resource lists contained no GTM/Google Analytics resource URL. No click or consent change was made during this audit.

**Conclusion:** which process served any of these tabs and whether Next dish works consistently on a clean current server are **NOT VERIFIED**. Do not treat cached browser pages as evidence of a current application process.

## 7. Severity and recommended remediation

### WARNING — Preview project page targeted Production before local remediation

**Affected files:** `app/project/[slug]/page.jsx`, `project-api-origin.js`.

The authorized local change now uses a validated Vercel deployment hostname ending in `.vercel.app`, ignores `BACKEND_URL` on Vercel, and throws explicitly when the host is missing or invalid. Local development still uses `BACKEND_URL` or loopback. `SITE_URL` remains canonical metadata only. The local test passes; deployed behavior remains **NOT VERIFIED**.

The project handler currently exposes published project data, not protected source/prompt fields, absent authorization. The current evidence supports a cross-environment data dependency, not a confirmed private-data leak.

### WARNING — GTM isolation depends on local, undeployed code and environment detection

**Affected files:** `gtm-config.js`, `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`, `components/SitePageEffects.jsx`, `public/site.js`, `server.js`, `vercel.json`, `scripts/test-preview-isolation.js`.

The local code now suppresses all Preview GTM, even if an ID is configured, and the isolated test covers Preview and unknown Vercel environments. The existing deployment is unchanged and remains unverified. No deployment or tracking change was published.

### NOT VERIFIED — database and storage environment isolation

**Potentially affected configuration:** Preview scopes for `DATABASE_URL`, `AWS_*`, `MEDIA_*`, and `PRIVATE_MEDIA_BUCKET`; source initialization/redirect behavior in `server.js:67-87,704`. `BACKEND_URL` is ignored by Vercel project-page SSR after the local fix, but its Preview scope remains unverified for other consumers.

Provision separate Preview resources and scope credentials only to Preview. The current code consumes configuration but does not validate resource identity. Do not copy Production credentials or use Production resources to make Preview appear healthy.

### NOT VERIFIED — optional external side effects

**Potentially affected file:** `server.js:231-233,289`.

Confirm IndexNow and Razorpay configuration is appropriate for Preview before enabling those flows. IndexNow payloads contain the Production domain; Razorpay order creation is a separate subscription action. No requests or credentials were accessed.

### SAFE — same-origin API routing

No change is indicated for `public/lib.js`, `vercel.json`, or `api/server.js` based on the traced browser API path. Keep the existing same-deployment rewrite. This does not remediate the independent server-side absolute URL fallback.

## 8. Exact files requiring potential changes

| File / setting | Action |
|---|---|
| `app/project/[slug]/page.jsx`, `project-api-origin.js` | **Fixed locally:** Vercel requests use a validated deployment URL, ignore `BACKEND_URL`, and fail closed without a valid deployment host. Deployment verification remains outstanding. |
| `gtm-config.js`, `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`, `components/SitePageEffects.jsx`, `public/site.js`, `server.js`, `vercel.json` | **Fixed locally:** Preview and unknown/non-production Vercel environments resolve to no GTM ID; existing loaders no-op. Not deployed. |
| `scripts/test-preview-isolation.js`, `scripts/seo-smoke-test.js`, `package.json` | Add isolated Preview-routing/GTM assertions and a safe `test:preview-isolation` command. |
| Vercel Preview settings | **Owner configuration still required:** provide isolated Preview database/storage resources and required Preview variables. No Production values may be copied. |
| `api/server.js`, `public/lib.js`, `next.config.js`, `vercel.json` routing | **No code change currently indicated** for the same-origin browser API flow. |
| `server.js` IndexNow/Razorpay handling | **Owner review only:** verify Preview scopes/disablement before those mutation-triggered external side effects are allowed. No requests were made. |

## 9. Scope and evidence limits

- Initial findings were collected read-only. The subsequent local fixes do not establish which exact commit is deployed to the Vercel Preview.
- Prior reports identify the Preview deployment as `e28caf6`, but this audit did not load the Preview site, Production site, Vercel environment values, or any API endpoint.
- No environment values, secrets, database contents, storage contents, private project files, or payment credentials were read.
- No processes were started or stopped. No Git index, branch, remote, deployment, environment setting, database, storage, or Production system was changed or accessed.

## 10. Authorized local remediation and validation

After the user selected **“Fix all issues”**, the following local code changes were made:

- `app/project/[slug]/page.jsx` now obtains its API origin through `project-api-origin.js`. On Vercel, the helper accepts only a validated `*.vercel.app` deployment hostname, ignores `BACKEND_URL`, and returns no origin if the deployment host is absent or invalid. The page then throws an explicit error before any fetch rather than falling back to Production. Local development retains `BACKEND_URL`/loopback behavior.
- `gtm-config.js` now returns an empty ID for Vercel Preview and non-production/unknown Vercel environments, regardless of configured `GTM_ID`. Production and local behavior is retained. The existing consent loader guard cannot load a container when the ID is empty.
- `scripts/test-preview-isolation.js` adds isolated, no-network tests for the deployment-origin and GTM cases. `package.json` exposes `npm run test:preview-isolation`; `scripts/seo-smoke-test.js` assertions were aligned with fail-closed Preview behavior.

Validation:

| Check | Result |
|---|---|
| `npm run test:preview-isolation` | **PASSED** |
| `node --check project-api-origin.js` | **PASSED** |
| `node --check gtm-config.js` | **PASSED** |
| `node --check scripts/test-preview-isolation.js` | **PASSED** |
| `git diff --check` | **PASSED**; Git emitted existing LF/CRLF normalization warnings for `package.json`, `public/site.js`, and `server.js`. |
| Production/network/database/storage access | **NOT PERFORMED** |
| Build and full SEO smoke suite | **NOT RUN**; a full run could exercise backend/database/form paths, and no external or database access was authorized. |

Remaining blockers: the current Vercel Preview has not been redeployed or verified; Preview `DATABASE_URL` and storage resources/scopes remain unconfigured or unverified; Tavola has no active local server process to test. No settings changes, staging, commit, push, or deployment occurred.
