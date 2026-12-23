# Deployment and verification checklist

**Current release state:** Render commit `7287382` is Live. Core production HTTP checks passed on 1 December 2026; Google/Bing Live URL inspection and GTM/GA4 receipt remain manual follow-ups.

## Before deployment

- [ ] Review the complete source/content diff and confirm every service, location, capability and contact detail is accurate.
- [ ] Run `npm run validate:service-pages`; confirm the 13 service routes and `/services` links pass `npm run test:seo`.
- [ ] Run `npm run test:seo` and the Node syntax checks recorded in `SEO_IMPLEMENTATION_REPORT.md`.
- [ ] Confirm no `.env`, credentials, database snapshots or user data are in the release.
- [ ] Confirm existing Render environment variables are unchanged; do not print secret values.
- [ ] Confirm Neon availability and backups before any later schema-dependent work. This release performs no migration.
- [ ] Confirm the GTM container setup and privacy notice before relying on new event labels. No event should contain form data.
- [ ] Ensure the current production commit and rollback target are known.

## Deploy

- [ ] Use the repository's existing approved branch/Render deployment workflow.
- [ ] Do not change DNS, nameservers, Cloudflare security settings or paid-plan settings as part of this release.
- [ ] Observe Render build and startup logs for service data, static route or database errors. A Neon outage must not prevent static pages from serving.

## Production HTTP checks

The following checks passed after deployment: homepage 200 and canonical, robots.txt 200 plain text, sitemap 200 XML with all 13 service URLs, all 13 service pages 200 with expected canonicals/titles, required public assets 200, private-page noindex/no-store headers, and unauthenticated admin API 401. The apex robots URL redirected 301 to `www`.

- [ ] `https://www.eaglebytes.in/` returns 200 with canonical `https://www.eaglebytes.in/`.
- [ ] `https://eaglebytes.in/` redirects to the canonical `www` host with path/query preserved.
- [ ] `/robots.txt` returns 200 `text/plain; charset=utf-8`; public pages/assets remain allowed.
- [ ] `/sitemap.xml` returns valid XML and includes the 13 service routes plus currently available, published URLs only.
- [ ] Each service page returns 200, has unique title/description/canonical, and valid Service/Breadcrumb JSON-LD.
- [ ] `/style.css`, `/site.css`, `/site.js`, `/analytics.js`, `/favicon.svg` and the social-preview image return 200.
- [ ] `/admin`, `/account`, `/login` and `/register` retain existing authentication/`noindex`/`no-store` protections; API routes remain protected.
- [ ] Simulate a database outage only in an isolated test. Confirm the contact form reports failure and never claims the enquiry was saved.
- [ ] Use a consent-denied browser session: no GTM load or custom interaction event transmission. Then allow analytics and inspect the exact event payloads in GTM preview; no PII is permitted.

## Search-engine verification

- [ ] Submit the canonical sitemap in Google Search Console and Bing Webmaster Tools.
- [ ] Run each platform's Live URL Inspection on the homepage and at least one service page.
- [ ] Record the exact inspection result and fetch time. A spoofed user-agent and a 200 response do not prove a verified crawler can fetch the page.
- [ ] If Bing still reports a robots block, capture its reported robots URL/fetch evidence before changing robots, CDN or security settings.

## Rollback

- [ ] If pages, application startup or core functionality regress, use the normal Render rollback to the last known-good deployed revision.
- [ ] Re-run the production HTTP checks after rollback.
- [ ] Do not revert unrelated database, DNS, storage or security changes as part of an application rollback.
