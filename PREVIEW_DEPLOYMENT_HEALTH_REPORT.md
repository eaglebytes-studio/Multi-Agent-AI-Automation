# Preview Deployment Health Report

Audit date: 2026-12-19

Scope: Read-only inspection of the existing Vercel Preview deployment and its public pages.

## Executive summary

**Preview readiness: BLOCKED — not ready for acceptance.**

The Preview deployment is distinct from Production and serves the main static pages, but the contact route, sitemap, `llms.txt`, and Tavola demo return errors. Homepage project and branding requests also fail. One portfolio image does not load, and the homepage “Start a Project” link points to a missing `#start` target. Preview tracking isolation is not verified: code contains a GTM fallback, and browser events showed Google Analytics collection attempts from the Preview origin. No form was submitted; no database or storage connection, upload, download, deployment, or configuration change was made.

## Deployment identity

| Check | Result |
|---|---|
| Vercel deployment | **VERIFIED** — Ready Preview |
| Preview URL | `https://eaglebytes-38az8zlhm-aarovia1.vercel.app` |
| Branch and commit | **VERIFIED** — `measurement/seo-ga4-setup`, `e28caf6302784f4baff51b791d79027c3a67f9df` |
| Production isolation | **VERIFIED** — this deployment is Preview, not Production |
| Production branch | **VERIFIED** from prior Vercel metadata inspection — `main` |

## Route, metadata and rendering checks

The HTML page metadata below was read from the Preview responses. Canonicals point to the official `https://www.eaglebytes.in` domain. JSON-LD was parseable; no external Schema.org validator was used.

| Route | HTTP / title | H1 and canonical | Structured data / observed result |
|---|---|---|---|
| `/` | **VERIFIED — 200**; “Website & Software Development Company in India \| Eaglebytes” | One H1; `https://www.eaglebytes.in` | Organization, WebSite, WebPage. Homepage project loading failed; branding-settings request returned 500. |
| `/about` | **VERIFIED — 200**; “About Eaglebytes \| Kolkata Web and Software Studio” | One H1; `https://www.eaglebytes.in/about` | Organization, WebSite, WebPage, BreadcrumbList. |
| `/services` | **VERIFIED — 200**; “Website, Software & Digital Services in India \| Eaglebytes” | One H1; `https://www.eaglebytes.in/services` | Organization, WebSite, WebPage, ItemList, BreadcrumbList. |
| `/portfolio` | **VERIFIED — 200**; “Website and Software Projects \| Eaglebytes” | One H1; `https://www.eaglebytes.in/portfolio` | Organization, WebSite, WebPage, BreadcrumbList. One portfolio image failed to load; see below. |
| `/project/velluto-soft-serve` | **VERIFIED — 200**; “Velluto Soft Serve – Eaglebytes” | One H1; `https://www.eaglebytes.in/project/velluto-soft-serve` | Organization, WebSite, WebPage, BreadcrumbList. |
| `/contact` | **FAILED — 404**; “404: This page could not be found.” | H1 is “404”; no canonical | No JSON-LD. The generic error-page meta description is present but is not contact-page metadata. |
| `/sitemap.xml` | **FAILED — 500** | Not available | HTML server-error response instead of a sitemap. |
| `/robots.txt` | **VERIFIED — 200**, `text/plain` | Not applicable | Allows `/`, disallows `/api/`, and references `https://www.eaglebytes.in/sitemap.xml`. No crawler policy was changed. |
| `/llms.txt` | **FAILED — 500** | Not available | HTML server-error response instead of the requested text file. |
| `/demo/tavola` | **FAILED — 500** | Error page, no demo controls | The “Next dish” interaction could not be tested. |

Meta descriptions were present on the five successful HTML content pages. Examples include the homepage description (“Kolkata-based Eaglebytes builds websites and custom software for businesses across India…”) and the services description (“Explore Eaglebytes website development, custom software, CRM, AI automation, SEO and digital marketing services…”). The 404 response has generic site-wide description text, not a contact-specific description.

**Brand consistency:** Titles and the visible logo use “Eaglebytes”; the requested official styling is “EagleBytes”. This is a metadata/visible-brand consistency issue, not a runtime failure.

## Mobile, internal navigation and media

- **Mobile rendering — VERIFIED for the routes checked:** At an emulated 390×844 viewport, the homepage, About, Services, Portfolio, Velluto detail, and Contact error page showed no horizontal overflow. This is a browser layout check, not a device-lab test.
- **Homepage enquiry UI — visible, submission NOT TESTED:** The homepage contains five textboxes, a “Request my quote” button, email and telephone links. No form was submitted. A native `<form>` element was not present in the inspected DOM, so the submission path remains unverified.
- **Broken contact navigation — FAILED:** “Start a Project” links to `#start`, but no element with `id="start"` exists. The `/contact` route itself returns 404.
- **Services navigation — VERIFIED:** Homepage service links lead to `/services`, which returns 200. Individual service-detail targets were not exhaustively tested.
- **Portfolio media — FAILED:** Seven of eight rendered `<img>` elements loaded. The “Kolibri Studio project preview” image did not load from `/demo/media-posters/demo-867a45c0aade.webp`. This is a public page asset observation only; it does not establish storage-bucket health.
- **Project-link coverage — PARTIAL:** The Velluto project detail route returned 200. Other portfolio project-detail links were not exhaustively followed.

## Database-dependent features

| Feature / configuration | Status | Evidence and limits |
|---|---|---|
| Homepage project list | **BLOCKED** | The page displayed “Projects could not be loaded”; its related request returned 500. |
| Website branding settings | **BLOCKED** | The browser logged a failed branding-settings request with HTTP 500. |
| Sitemap and `llms.txt` generation | **BLOCKED** | Both public routes returned HTTP 500. Their root cause was not established. |
| Contact submission | **NOT TESTED** | Form was not submitted; whether submission requires database access was not tested. |
| Admin/authentication | **NOT TESTED** | No admin or authentication flow was exercised. Prior Vercel metadata inspection found Preview values for `DATABASE_URL`, `JWT_SECRET`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD` missing; Production values were not used or revealed. |
| Database access | **NOT TESTED** | No PostgreSQL connection, schema initialization, migration, seed, or data operation was performed. |

The observed 500 responses are confirmed; attributing them to missing Preview configuration is only a possible explanation, not a verified root cause.

## Media and storage-dependent features

- **Publicly rendered media:** The portfolio image result above is the only explicit image-load failure confirmed in this browser pass.
- **Storage buckets and credentials:** **NOT TESTED.** No storage connection, upload, download, or bucket configuration inspection occurred during this health check.
- **Storage-dependent private/archive functions:** **BLOCKED / NOT TESTED.** No private media or archive action was attempted. Prior Preview configuration inspection found no Preview-scoped variables; this report does not verify bucket identities or operational access.

## Tavola demo

`/demo/tavola` returned HTTP 500 with a server-error page and no dish controls. Navigation to the demo therefore **FAILED**; the Next dish interaction is **NOT TESTED**. No replacement content or records were created. Treat this as a Preview release blocker.

## GTM and tracking isolation

- **Code-level fallback — VERIFIED:** [server.js](./server.js), [catch-all page](<./app/[[...slug]]/page.jsx>), and [public/site.js](./public/site.js) contain a built-in GTM fallback when `GTM_ID` is unset or invalid. The code defaults consent to denied and loads the GTM script after analytics consent is allowed.
- **Preview-specific isolation — BLOCKED / NOT VERIFIED:** Preview has no verified dedicated GTM configuration in the prior environment-scope inspection. The fallback can therefore be used after consent is allowed; this audit did not verify whether that fallback is the Production container.
- **Browser evidence:** Google Analytics collection attempts to two measurement IDs were observed from the Preview origin with denied-related consent parameters. Some requests were aborted during navigation, so successful delivery was not confirmed. No GTM container script load was positively verified in this pass. The browser's pre-existing consent choice was not changed or independently verified.
- No consent controls, GTM settings, or tracking code were modified.

## Production isolation and errors

The deployment itself is confirmed Preview and associated with a non-`main` branch; the Production branch remains `main` per prior Vercel metadata inspection. This does **not** establish that Preview data services or analytics are isolated from Production.

The browser also reported that the Vercel Live feedback script was blocked by the page’s Content Security Policy. This appears to affect the Vercel feedback overlay, not the site’s core public-page rendering.

## Prioritized owner actions

1. **P0 — Restore contact navigation:** Add a working `/contact` page or redirect, and make the homepage `#start` target resolve to the enquiry section. Verify the form submission separately in an authorized Preview setup.
2. **P0 — Resolve Preview 500s:** Identify the safe Preview-only configuration needed by project and branding requests; then restore `/sitemap.xml` and `/llms.txt`. Do not test against Production data.
3. **P0 — Isolate analytics:** Remove the Production fallback from Preview or configure an owner-approved dedicated Preview container/disablement. Verify the actual network behavior only after approval.
4. **P1 — Restore Tavola:** Fix the demo route and test its Next dish interaction without creating records.
5. **P1 — Repair the missing portfolio poster** and recheck all public portfolio media.
6. **P2 — Normalize visible and metadata brand capitalization** to “EagleBytes”.
7. After Preview resources are explicitly identified and authorized, repeat database/storage-dependent checks using only those Preview resources.

## Final readiness decision

**BLOCKED — do not treat this Preview as production-ready.** Core public pages render, but contact navigation, backend-dependent content, sitemap/LLM endpoints, Tavola, one image, and tracking isolation remain unresolved or unverified.

This report is based on browser-visible Preview responses, prior read-only Vercel deployment/environment metadata, and local GTM source inspection. No form was submitted, no database or storage was accessed, no deployment or setting was changed, and no existing source or configuration file was modified.
