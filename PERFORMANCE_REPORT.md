# EagleBytes performance optimization report

## Final local pre-release status — 19 December 2026

### Verified and completed locally

- The production build and SEO regression checks pass. The local contact redirect is verified by an HTTP/browser check and the built-HTML test; the local Node smoke test verifies `/llms.txt` returns HTTP 200 as `text/plain; charset=utf-8`.
- The existing enquiry flow remains in place. Local form prefill works after the `enquiry` query is removed from the URL before GTM can load.
- `git diff --check` passes; Git emitted only line-ending notices for existing modified files.

### Implemented locally, not deployed

- Contact redirect, `llms.txt`, brand/schema normalization, project metadata/indexability gating, query-string privacy handling, and consent-gated contact CTA measurement are local-only changes.
- The current source change does not constitute a production performance measurement or deployment.

### Awaiting owner approval

- Deployment, any production setting changes, GTM publishing, consent/privacy changes, and the existing local `robots.txt` difference (four removed private-route `Disallow` lines).
- No crawler directive was changed during this audit; do not deploy the pre-existing local file difference without owner approval.

### Requires production access

- Fresh live checks for routes, robots, sitemap, project pages, and enquiry API; read-only project backend and persisted Admin > Website settings access.
- Search Console, GA4 read-only, and GTM Preview access are required to verify indexing, receipt of events and production configuration.

### Requires external measurement

- The previous mobile and desktop PageSpeed Insights requests returned HTTP 429. No new performance scores, LCP/INP/CLS/FCP/TTFB lab values, or field Core Web Vitals are available.
- Retry PSI/Lighthouse when available and obtain field CWV separately from CrUX or Search Console. Do not treat historical supplied scores or browser transfer observations as new Lighthouse or field measurements.

### Blockers and next actions

- Production `/contact` and `/llms.txt` were previously observed as 404 and remain unverified since local changes; owner approval is required before deployment.
- The local-only server has no live project backend; dynamic project records and production enquiry persistence remain unverified. Resolve database availability and then verify the routes and form through an approved production check.
- Obtain PSI/CrUX, Search Console, Analytics and GTM Preview evidence before any updated performance, SEO, lead or visibility claim.

## PageSpeed Insights retry — 19 December 2026

The PageSpeed Insights API was retried for the canonical homepage with both mobile and desktop strategies. Both requests returned HTTP 429 (rate/quota response) before a Lighthouse report was returned. **No new performance score or metric can be reported from this retry.**

| Metric | Mobile lab (Lighthouse) | Desktop lab (Lighthouse) | Field Core Web Vitals (CrUX) |
|---|---|---|---|
| Performance score | Not returned (HTTP 429) | Not returned (HTTP 429) | Not applicable |
| LCP | Not returned | Not returned | No current field value available |
| INP | Not returned; not a Lighthouse lab metric | Not returned; not a Lighthouse lab metric | No current field value available |
| CLS | Not returned | Not returned | No current field value available |
| FCP | Not returned | Not returned | No current field value available |
| TTFB | Not returned | Not returned | No current field value available |

Lab measurements and field Core Web Vitals are different datasets; a failed PSI request is not a measurement and does not imply good or poor performance. The previously supplied mobile Lighthouse score of 88 remains historical user-provided context, not a result of this retry. Retry later through PSI or Lighthouse when service quota is available, and separately obtain field data from PSI/CrUX or Search Console. No credentials were used.

## Contact and `llms.txt` readiness — 19 December 2026

Independent live checks returned HTTP 404 for both `/contact` and `/llms.txt`. The worktree now adds a permanent `/contact` redirect to the homepage enquiry section and a source-backed `/llms.txt` endpoint. These are local changes only and must not be reported as production fixes until the live URLs are retested after explicit deployment approval. The existing production `/robots.txt` was checked and remains unchanged; no crawler policy is part of this release.

The fresh local production build returned HTTP 308 from `/contact` to `/#start` for desktop and mobile user agents. A browser check at 1366px and 390px confirmed the enquiry inputs and quote button render without horizontal overflow. This does not change the live 404 status or verify a production submission. `npm run test:seo` passed the isolated local enquiry-persistence assertion.

The current worktree also contains a pre-existing `public/robots.txt` difference from the tracked baseline (four `Disallow` lines removed). It was not changed during this contact-route verification and is not approved for deployment; obtain owner approval before including it in any release.

## Release status

Commit `d776ade` was pushed to `deploy/render-neon-r2`. The production site serves the new hashed hero and optimized media assets. The seven public Neon source videos also received a user-approved metadata-only Cache-Control update; no database rows/schema or source video bytes were changed.

The supplied production Lighthouse results (mobile 88, 153,888 KiB transferred, and the reported cache/render-blocking findings) remain the user-provided baseline. No new Lighthouse score is claimed.

## Root cause

The production payload is consistent with the homepage requesting all seven large Neon portfolio videos as cover media, even when those videos are below the fold. The exact seven objects and project references were resolved from the local media records. Together the source files are 126,302,694 bytes (120.452 MiB), close to the reported 123,344.7 KiB Neon transfer. Before the approved metadata update, all seven object HEAD responses had no Cache-Control value.

The application now defers portfolio video source assignment until viewport proximity or explicit interaction, uses small posters first, initializes at most one video for playback, pauses videos after leaving view, and selects one responsive derivative. The server maps known production object filenames to derivatives without changing Neon rows. The metadata change improves cache behavior on a cache miss; the deployed application change is what avoids fetching all source videos at initial page load.

The two reported `/media/hero.mp4` transfers were not conclusively explained by the original production report. The deployed page now loads a single content-hashed responsive hero asset. A production browser trace recorded one hero MP4 request in each viewport, both as `206 Partial Content`; the new request is not `/media/hero.mp4`.

## Production browser evidence after deployment

Measured in Chromium against `https://www.eaglebytes.in/` after the new homepage and assets were live. These are first-party Resource Timing totals, not Lighthouse results; third-party transfer sizes may be unavailable to Resource Timing.

| Scenario | First-party transfer | Video request | Result |
|---|---:|---|---|
| Desktop cold homepage, 1366 px viewport | 1,353,151 B | One desktop hero, 1,238,787 B transfer; HTTP 206 | Full-page scroll added no transfer. |
| Mobile cold homepage, 390 px viewport | 336,390 B | One mobile hero, 333,932 B transfer; HTTP 206 | Full-page scroll added no transfer. |
| GTM response in the existing browser consent context | 184,078 B response | `gtm.js` returned HTTP 200 | Not included in the first-party Resource Timing totals. |

**Important limitation:** `/api/projects` returned HTTP 500 in both viewports. As a result, project cards/videos were not rendered, so zero portfolio-video requests in this production run does **not** prove successful portfolio lazy loading in production. The homepage displayed its existing “work could not be loaded” error state. Local browser verification with seven synthetic project rows showed desktop full scrolling made no portfolio video requests; mobile loaded one responsive video after entering the work section.

## Production route and media checks

- `/robots.txt`: HTTP 200 and permits Googlebot and Bingbot.
- `/sitemap.xml`: HTTP 200 with the canonical homepage; dynamic project URLs were absent during this check because the published-project database query failed.
- `/admin`: HTTP 200, `X-Robots-Tag: noindex,nofollow,noarchive`, `Cache-Control: no-store`.
- Hashed hero poster: HTTP 200, `image/webp`, `Cache-Control: public, max-age=31536000, immutable`.
- Hashed optimized MP4: HTTP 206 for `Range: bytes=0-31`, `Content-Type: video/mp4`, `Accept-Ranges: bytes`, correct `Content-Range`, and immutable cache header.
- Each of the seven Neon source videos: HTTP 200 on HEAD with `Cache-Control: public, max-age=31536000, immutable` and `Content-Type: video/mp4`; each 32-byte range probe returned HTTP 206 with correct range headers.

## Neon quota issue and limits

Production `/api/projects` returned HTTP 500 and the sitemap omitted dynamic project links. A read-only connection using the configured Neon URL failed with PostgreSQL code `53000` and the message that the account or project exceeded its quota. This strongly indicates Neon quota exhaustion, but the Render service logs were unavailable to confirm that the local configured URL and service failure are identical. `/api/plans` and `/api/me` returned HTTP 200.

No paid plan upgrade was made. The database and application records were not modified. Restore the API by resolving the Neon quota within the existing free-service constraints (or after the free quota resets), then retest `/api/projects`, dynamic project pages, and sitemap inclusion. Until then, portfolio presentation and dynamic project SEO remain degraded in production.

No production Lighthouse run, FCP/LCP/TBT/CLS measurement, or database/CRM/form submission was performed. No 95+ score is claimed. See [VIDEO_OPTIMIZATION_REPORT.md](./VIDEO_OPTIMIZATION_REPORT.md), [ASSET_INVENTORY.csv](./ASSET_INVENTORY.csv), [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md), and [ROLLBACK_PLAN.md](./ROLLBACK_PLAN.md).
