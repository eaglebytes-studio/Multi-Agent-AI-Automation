# EagleBytes Selective Preview Release Manifest

**Audit continuation:** 2026-12-19

**Active checkout:** `C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app`

**Current branch / HEAD:** `deploy/render-neon-r2` / `8b204517ba75887054d7091fb7bfc0582696f32c`

**Tracked upstream:** `origin/deploy/render-neon-r2` at `b93d905137a96415126dc638a366a35881c1ff89`
**Decision:** **NO RELEASE CANDIDATE IS APPROVED FOR STAGING OR DEPLOYMENT YET.** This document defines a proposed, selective patch scope only.

No files were staged, committed, pushed, cherry-picked, reset, branched, or deployed. No Production requests, database/storage connections, form submissions, or analytics consent changes were made. All existing work was preserved.

## 1. Release scope and baseline

The active branch is **5 commits ahead and 0 behind** its tracked upstream. The committed range from the upstream to `HEAD` changes **59 files** (+3,117 / -436). Its commits are:

1. `9b37679` — Update homepage project showcase and SEO
2. `bbf10e7` — Keep carousel controls clear of mobile dock
3. `6a4adaa` — Drive homepage projects from page scrolling
4. `37f9249` — Make homepage projects open their detail pages
5. `8b20451` — Prepare EagleBytes Vercel release candidate

The full range is not a selective release: it mixes routing, SEO/schema, content, new SEO landing pages, demo changes, a homepage carousel redesign, and reports. **Do not push the branch or use any contiguous commit range.**

The exact redirect target `/#start` already exists in `content/site-pages.json` at the upstream baseline. No content-file change is needed to make that target exist. The `/contact` redirect is local code only and has not been validated on a deployed Preview.

## 2. Proposed candidate allow-list and dependencies

This is a **proposed file-and-hunk allow-list**, not authorization to stage. Several listed files contain unrelated changes and must not be copied wholesale.

| Purpose | Proposed paths and exact scope | Dependencies / release gate |
|---|---|---|
| `/contact` | `next.config.js`: only the permanent `/contact` → `/#start` redirect. | `#start` exists at the remote base. Validate the expected 308/`Location` and that the form section is present at the destination; do not submit the form. |
| Dynamic sitemap | `server.js`: only the public sitemap route, its public URL list and eligibility/private-route exclusions. Delete the obsolete `public/sitemap.xml`. Preserve the existing Vercel sitemap rewrite. | The sitemap route depends on the backend initializing; dynamic project entries also depend on Preview data. Do not restore an obsolete static sitemap. Validate XML, canonical hosts, and exclusions after Preview infrastructure is approved and ready. |
| `llms.txt` | `public/llms.txt`; `server.js`: only the plain-text response; `vercel.json`: include `public/llms.txt` in the function bundle. Preserve the existing `/:key.txt` routing. | The function bundle must contain the file and backend startup must succeed. Verify HTTP status, `text/plain`, canonical domain, and facts against visible/owner-verified site content. |
| Canonical / organization identity | `app/layout.jsx` and `app/[[...slug]]/page.jsx`: only official brand capitalization, canonical URL construction, and Organization/WebSite schema identity; `server.js`: corresponding canonical/schema and removal of unverified `sameAs` references. In `content/site-pages.json`, `service-pages.json`, `scripts/generate-service-pages.js`, and `public/site.js`, limit changes to mechanical EagleBytes capitalization and removal of unverified social-profile links. | No newly worded business claims, fabricated profiles, service coverage, pricing, or dates. The project-detail route needs the separate safety handling below. Verify generated HTML, one canonical, and schema parity across public routes. |
| Preview GTM isolation | Add `gtm-config.js`; select only the Preview resolver/loader hunks in `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`, `components/SitePageEffects.jsx`, `public/site.js`, and `server.js`; add `gtm-config.js` to `vercel.json` function `includeFiles`; retain the focused resolver and bundle assertions in `scripts/seo-smoke-test.js`. | Preview must resolve to no container when its setting is absent. If the owner elects to set a Preview ID, the owner must verify it is a dedicated non-Production container. Keep denied-by-default consent behavior. Do not run the full database/form-dependent SEO suite as a substitute for focused checks. |

### Project-detail safety exclusion

Do **not** copy the `app/project/[slug]/page.jsx` file from the branch wholesale. Its committed `apiOrigin` change falls back to `new URL(SITE_URL).origin` on Vercel when `BACKEND_URL` is unset, which can make a Preview request the Production origin. The Preview variable inspection found no Preview-scoped configuration, and this risk has not been tested by making a Production request.

If this path is needed for the identity or GTM patch, port only the independent brand/schema and GTM hunks onto the safe upstream version. Explicitly exclude the Production-origin fallback and the new server-rendered project-data changes. Preserve a Preview-local/configured backend origin. Project-page release remains **BLOCKED** until that behavior is confirmed in code review and Preview data is available.

### Shared-file hunk discipline

`server.js`, `vercel.json`, `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`, `public/site.js`, and `scripts/seo-smoke-test.js` mix candidate hunks with unrelated branch or worktree hunks. Do not stage these files wholesale. Preserve the existing branch’s unrelated work and use a separately reviewed, hunk-selected patch based on the stated upstream.

## 3. Tavola verification and release treatment

Tavola is classified as a separate optional fix, not part of the minimum route/SEO/GTM candidate above:

- The local fixture `app/demo/content/tavola.json` references six local Next JavaScript chunks and one stylesheet; all seven files exist under `public/demo/tavola/_next/static/chunks/`.
- In the already-open browser page at `http://127.0.0.1:3910/demo/tavola`, the Next control advanced from dish `02` (Charred octopus) to dish `03` (Saffron risotto) in **3 of 3** controlled cycles. The page was returned to dish 02.
- During the final controlled interaction, no console errors, page errors, or failed requests were observed. No GTM/Google Analytics resource URL was present in the page resource entries. No consent setting was changed.
- At audit time, **no process was listening on port 3910** (or the previously inconsistent ports 3200 and 3210). Thus the browser still held a loaded page, but its serving PID/source process cannot now be identified. Prior instances included a React hydration error `#418` on port 3200 and a 404/non-advancing page on port 3210.

Conclusion: the loaded 3910 client interaction is repeatable, but a clean server/build-to-browser Tavola verification is **NOT VERIFIED**. Do not claim the Preview demo is fixed from this local browser evidence. If Tavola is included in a later separate patch, include only `app/demo/content/tavola.json`, the required referenced assets, and the narrowly required `server.js` renderer hunk; then repeat the test against one identified local process and an authorized Preview deployment. Do not include unrelated demo fixtures or invent replacement behavior.

## 4. GTM Preview isolation review

The unstaged local work adds a shared resolver and guards the identified Next, legacy-site, and server-rendered initialization paths. Production fallback behavior is preserved in code; Preview with no ID resolves to no container, and loaders no-op when the ID is empty. Consent remains denied by default.

This is **not yet proof of deployed isolation**:

- The inspected Ready Preview deployment (`e28caf6`) predates this patch and was previously observed loading/attempting Google Analytics resources.
- The helper permits an explicitly configured valid, non-default Preview ID. The code cannot prove that such an ID belongs to an isolated Preview container.
- Owner confirmation is required to keep `GTM_ID` unset or verify a dedicated Preview container before any Preview deployment.

No analytics consent control was changed and no analytics event was intentionally triggered in this audit. The Tavola page’s measured tracking-resource list was empty during the controlled interaction.

## 5. Full classification of the 59 committed changed files

Classification key: **A** SEO-related; **B** Preview GTM isolation; **C** runtime/API; **D** Tavola; **E** report/documentation only; **F** unrelated or outside this release; **G** owner approval or a safety gate required. Multiple letters identify overlapping concerns. Classification does not mean the path is approved for release.

| # | Changed path | Class | Disposition |
|---:|---|:---:|---|
| 1 | `.gitignore` | F | Exclude; unrelated ignore change. |
| 2 | `INITIAL_HTML_VALIDATION.md` | E | Report only; do not deploy as application code. |
| 3 | `ISOLATED_SITEMAP_FIX_REPORT.md` | E | Report only. |
| 4 | `KEYWORD_STRATEGY.md` | E | Research/documentation only. |
| 5 | `LEAD_GENERATION_PLAN.md` | E | Planning/documentation only. |
| 6 | `NEXTJS_SEO_RENDERING_AUDIT.md` | E | Audit only. |
| 7 | `PERFORMANCE_REPORT.md` | E | Measurement report only. |
| 8 | `PRODUCTION_SITEMAP_MISMATCH_REPORT.md` | E | Audit only. |
| 9 | `PROJECT_SITEMAP_FIX_REPORT.md` | E | Report only. |
| 10 | `SEO_AUDIT.md` | E | Audit only. |
| 11 | `SEO_IMPLEMENTATION_REPORT.md` | E | Report only. |
| 12 | `SEO_MONITORING_REPORT.md` | E | Monitoring report only. |
| 13 | `SEO_RENDERING_FIX_REPORT.md` | E | Report only. |
| 14 | `app/[[...slug]]/page.jsx` | A | Canonical/schema/brand hunks relate to scope; exclude the new SEO-page behavior and include only reviewed hunks. |
| 15 | `app/demo/content/clove.json` | F | Demo metadata change; outside this release. |
| 16 | `app/demo/content/kolibri-studio.json` | F | Demo content/heading and metadata changes; outside this release. |
| 17 | `app/demo/content/natural-coffee.json` | F | Demo content/heading and metadata changes; outside this release. |
| 18 | `app/demo/content/pardus-studio.json` | F | Demo content/heading and metadata changes; outside this release. |
| 19 | `app/demo/content/premium-coffee.json` | F | Demo metadata change; outside this release. |
| 20 | `app/demo/content/ravioli-specials.json` | F | Demo metadata change; outside this release. |
| 21 | `app/demo/content/tavola.json` | D | Separate optional Tavola patch; current browser evidence is not a live-server verification. |
| 22 | `app/demo/content/trimurti-dham.json` | F | Demo content/heading and metadata changes; outside this release. |
| 23 | `app/demo/content/velluto.json` | F | Metadata-only change; **not** a sanitized Velluto export. |
| 24 | `app/demo/content/zahrya-kunafa.json` | F | Demo content/heading and metadata changes; outside this release. |
| 25 | `app/layout.jsx` | A | Brand metadata correction; retain only the necessary identity hunk. |
| 26 | `app/project/[slug]/page.jsx` | A/C/G | Project SEO/runtime changes; exclude Production-origin fallback and new SSR data-fetch changes. Only independent identity/GTM hunks may be considered. |
| 27 | `components/HomeProjects.jsx` | C/F | New API-backed homepage project carousel; not a fix required by the scoped release. |
| 28 | `components/InitialSeoPage.jsx` | A/G | New SEO landing-page feature; public copy/content requires owner review and is not required for this patch. |
| 29 | `components/ServiceLanding.jsx` | A/G | Service page feature/content changes; only capitalization-only hunks may be considered after content review. |
| 30 | `components/SiteMarkup.jsx` | A/C | Supports new server-rendered page features; exclude unless a selected route hunk proves it is a dependency. |
| 31 | `components/SitePage.jsx` | A/C | Supports new server-rendered project/SEO page features; exclude except for a demonstrated GTM dependency. |
| 32 | `components/SitePageEffects.jsx` | B/C | Branch adds project-rendering support; the separate local GTM guard is a candidate hunk. Exclude unrelated prop/render changes. |
| 33 | `components/ui/3d-curved-carousel.jsx` | F | New homepage carousel implementation; exclude. |
| 34 | `content/seo-page-content.json` | A/G | New SEO page content includes public commercial claims/pricing; owner approval required, exclude. |
| 35 | `content/site-pages.json` | A/G | Contains changed SEO/business copy; only mechanical brand casing if approved. The enquiry anchor already exists at the upstream base. |
| 36 | `next.config.js` | A/C | Contact redirect hunk is in scope; do not copy unrelated configuration changes. |
| 37 | `package.json` | A | Adds validation/test commands; include only if needed for the reviewed candidate’s validation tooling. |
| 38 | `public/admin.js` | F | Admin UI change; not needed for public Preview release. |
| 39 | `public/analytics.js` | G | Adds `contact_cta_click` and enquiry-context tracking; not required and needs explicit analytics owner approval. |
| 40 | `public/app.js` | F | Account/application UI changes; not required. |
| 41 | `public/demo/tavola/_next/static/chunks/0-x7gsl176h0-.js` | D | Tavola runtime asset; separate optional patch. |
| 42 | `public/demo/tavola/_next/static/chunks/1_wx3hr47c0_v.css` | D | Tavola stylesheet; separate optional patch. |
| 43 | `public/demo/zahrya-kunafa/css/style.css` | F | Unrelated demo styling/heading change. |
| 44 | `public/home.js` | F | Broad homepage behavior/carousel change; not required for the scoped routes. |
| 45 | `public/llms.txt` | A | Required for the `llms.txt` endpoint; verify all claims against approved facts. |
| 46 | `public/matrix-hero.css` | F | Homepage visual change; exclude. |
| 47 | `public/matrix-hero.js` | F | Homepage visual/interaction change; exclude. |
| 48 | `public/site.css` | F | Broad styling/mobile/carousel changes; not required by the candidate. |
| 49 | `public/site.js` | A/F | Identity/social-reference hunk may be selected; exclude mobile CTA and other UI changes. |
| 50 | `public/sitemap.xml` | A | Delete obsolete static sitemap so the dynamic route remains authoritative. |
| 51 | `public/style.css` | F | Unrelated UI styling. |
| 52 | `public/whatsapp-svg.svg` | F | New mobile-contact UI asset; not needed for the route redirect. |
| 53 | `scripts/generate-service-pages.js` | A/G | Service-page generation; only brand-only changes may be considered, with claims/dates excluded pending review. |
| 54 | `scripts/initial-html-smoke-test.js` | A | Validation utility; do not treat as deployed runtime code. |
| 55 | `scripts/seo-smoke-test.js` | A/B | Contains SEO tests plus database/form-dependent behavior; only focused GTM/config assertions are safe for this candidate. |
| 56 | `scripts/validate-seo-content.js` | A | Content validation utility; use only with approved content and safe local validation. |
| 57 | `server.js` | A/B/C/D | Mixed SEO/API/demo/GTM changes; use only explicitly selected sitemap, `llms.txt`, schema, and GTM hunks. |
| 58 | `service-pages.json` | A/G | Service text and metadata; only mechanical brand casing may be considered, with owner review of public claims/dates. |
| 59 | `vercel.json` | A/B/C | Preserve existing rewrites; combine only the `public/llms.txt` and `gtm-config.js` bundle inclusions needed by the candidate. |

No one of the 59 files is being staged by this manifest. `A`/`B`/`C`/`D` tags mark relevant material, not blanket file approval.

## 6. Active worktree and separate-checkout inventory

### Active worktree

There are **no staged files**. Before this manifest was created, the active checkout had these eight modified tracked files:

- `app/[[...slug]]/page.jsx` — shared GTM resolver work.
- `app/project/[slug]/page.jsx` — shared GTM resolver work only in the unstaged diff; the committed branch version separately contains the Production-origin fallback described above.
- `components/SitePageEffects.jsx` — no-op guard when the GTM ID is empty.
- `public/robots.txt` — removes disallow rules for `/admin`, `/account`, `/login`, and `/register`; **owner approval required; exclude**.
- `public/site.js` — removes legacy hard-coded GTM fallback.
- `scripts/seo-smoke-test.js` — focused resolver and bundle assertions.
- `server.js` — shared GTM resolver and empty-ID loader guard.
- `vercel.json` — adds `gtm-config.js` to function bundle.

Pre-existing untracked files before this manifest: `gtm-config.js` and these nine reports: `AUTHENTICATED_PREVIEW_VERIFICATION_REPORT.md`, `DATABASE_URL_DISCREPANCY_REPORT.md`, `OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md`, `PREVIEW_DEFECT_REPAIR_REPORT.md`, `PREVIEW_DEPLOYMENT_HEALTH_REPORT.md`, `PREVIEW_INFRASTRUCTURE_PROVISIONING_PLAN.md`, `PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md`, `PREVIEW_RESOURCE_SETUP_STATUS.md`, and `RELEASE_READINESS_REVIEW.md`. Preserve all. This manifest is the only file added by the current task.

The modified `public/robots.txt` is not part of the 59 committed-file delta, is not approved by this manifest, and must not be silently included or reverted.

### Other linked worktrees

The other linked worktrees were inspected read-only. `feat/advanced-seo`, `deploy/copilot-mobile-contact-20261218`, `release/final-checkpoint`, and `fix/project-page-h1` were clean at inspection. The separate `measurement/seo-ga4-setup` checkout is dirty and is not part of this candidate:

- Modified: `LEAD_GENERATION_PLAN.md`, `PERFORMANCE_REPORT.md`, `SEO_MEASUREMENT_SETUP.md`, `SEO_MONITORING_REPORT.md`, `app/[[...slug]]/page.jsx`, `app/layout.jsx`, `app/project/[slug]/page.jsx`, `components/HomeProjects.jsx`, `components/InitialSeoPage.jsx`, `components/ServiceLanding.jsx`, `content/seo-page-content.json`, `content/site-pages.json`, `next.config.js`, `public/admin.js`, `public/app.js`, `public/matrix-hero.js`, `public/site.js`, `scripts/generate-service-pages.js`, `scripts/seo-smoke-test.js`, `scripts/validate-seo-content.js`, `server.js`, and `service-pages.json`.
- Untracked: `content/business-profile.json` and `public/llms.txt`.
- Staged: none.

Do not import, overwrite, or deploy those separate-checkout changes as part of this manifest.

## 7. Explicit exclusions

- The entire five-commit/59-file branch range as a push or cherry-pick.
- `public/robots.txt` pending separate owner approval.
- Homepage carousel/redesign and mobile CTA work, including `components/HomeProjects.jsx`, `components/ui/3d-curved-carousel.jsx`, broad `public/home.js`, `public/site.css`, `public/matrix-hero.*`, and `public/whatsapp-svg.svg`.
- New pricing/SEO landing-page copy, service claims, or manually assigned dates pending owner review.
- `public/analytics.js` new `contact_cta_click` event pending analytics-owner approval.
- Project-route Production-origin fallback and any full-file copy that contains it.
- Other demo fixture changes, including `app/demo/content/velluto.json`; it is not the sanitized Velluto export.
- Reports as deployed application code and all separate-worktree changes.
- Any production settings, GTM container changes, database/storage resources, schema initialization, Velluto import, form submission, commit, push, or deployment.

## 8. Required validation and blockers

### Local candidate validation, after a clean selective patch is prepared

1. `npm run build`
2. `npm run validate:seo-content`
3. `npm run validate:service-pages`
4. `git diff --check`
5. Run isolated GTM helper assertions without invoking the database/form-dependent portion of `npm run test:seo`.
6. Confirm the `/contact` redirect target and `#start` section without submitting the form.
7. Check generated sitemap XML and `llms.txt` response only against a safely configured local/Preview backend.

The latest recorded local results in `PREVIEW_DEFECT_REPAIR_REPORT.md` say the build and safe validators passed. They were **not rerun during this audit** and do not verify a clean candidate or deployed Preview. `npm run test:seo` remains **BLOCKED / NOT RUN** because it initializes a SQLite schema and posts a test enquiry. `npm run test:seo:html` remains **BLOCKED / NOT RUN** because the backend/routes are unavailable and the suite may exercise database-dependent behavior. Do not bypass these safeguards.

### Preview infrastructure and owner actions

Preview end-to-end verification is blocked until the owner:

1. Provisions and confirms a dedicated Preview PostgreSQL database with SSL and pooled connection; do not reuse Production `DATABASE_URL`.
2. Provisions separate Preview public-media and private-archive buckets, credentials, `MEDIA_PUBLIC_URL`, and approved Preview CORS origins/methods.
3. Sets the required Preview variables and `SEED_DEMO=false` using the existing owner checklist; do not disclose values in reports or copy Production secrets.
4. Confirms Preview branch/deployment mapping remains isolated from Production (`main`).
5. Leaves Preview GTM unset or verifies that its configured ID belongs to a dedicated non-Production container.
6. Approves any changed public service/pricing claims before those content hunks are considered.
7. Authorizes a later Preview-only deployment and browser verification after the safe project API origin is retained.

No Velluto export is available in this checkout; its sanitized export requirements and owner approval remain separate. No DB/storage availability was tested.

## 9. Proposed patch strategy and final decision

**Patch base:** `b93d905137a96415126dc638a366a35881c1ff89`

**Source range for reviewed hunks:** `origin/deploy/render-neon-r2..8b204517ba75887054d7091fb7bfc0582696f32c`
**Strategy:** after owner approval, create a separately reviewed candidate from the base using only the file/hunk allow-list in section 2, plus the explicitly listed uncommitted GTM helper changes. Do not cherry-pick the five-commit range, push the current branch, stage whole mixed-diff files, create a branch now, or reset anything.

The candidate is **BLOCKED** for release readiness because Preview database/storage resources are missing or unverified, deployed GTM isolation is not yet demonstrated, the project route branch hunk can target Production, and no isolated Preview deployment has verified the route/status/schema behavior. Tavola’s client interaction is repeatable only in an already-loaded browser page with no process currently serving its port. The selective manifest defines the next auditable patch; it is not a release approval.
