# SEO implementation report

**Status:** Deployed to Render; production HTTP verification completed
**Date:** 1 December 2026
**Scope:** Technical SEO, service content, structured data, consent-gated measurement and regression coverage. No redesign, DNS/security change, paid service or database migration.

**Current rendering note (7 December 2026):** The site now renders main pages with Next.js from JSON and renders project previews from converted JSON in the Node.js handler. All 36 checked-in `.html` files have been removed; the earlier static-page generation details below describe the original December 1 release.

## Delivered

- Added 13 static service pages from `service-pages.json`, generated with `npm run generate:service-pages`.
- Each page has a distinct title and description, a canonical URL, a clear service-specific H1, scope/process information, FAQs and links back to Services, Portfolio and the existing enquiry form.
- Added links in `/services` server HTML and in its client-rendered service directory. Added all 13 paths to the sitemap.
- Added shared Organization, WebSite and WebPage JSON-LD with stable `@id` references, plus BreadcrumbList and Service entities for service pages and an ItemList for `/services`.
- Added Open Graph and Twitter title, description and image metadata. The preview image reuses the existing local hero poster.
- Avoided publishing a street address, reviews, ratings, certifications, case-study results, pricing or ranking guarantees that were not verified.
- Added eight allow-listed interaction-event names. They are blocked until optional analytics consent and contain only the event name, not form values. The privacy policy discloses this behavior.
- Added a hidden contact anti-spam field. A failed database write now returns HTTP 503; the form explicitly says the enquiry was not saved and offers email instead of a success-shaped response.
- Added keyword mapping, editorial calendar, SEM-readiness plan, lead-generation report and deployment checklist.

## Validation

Local commands before deployment:

- `npm run generate:service-pages` — passed; generated 13 pages.
- `npm run test:seo` — passed. Coverage includes each service response, canonical/title/description, structured data, sitemap entry, crawlable service links, HTML escaping, consent gating, event payloads, honeypot rejection, database-outage contact behavior, existing robots/sitemap/security, caching and media checks.
- Node syntax checks — passed for `server.js`, `public/site.js`, `public/home.js`, `public/analytics.js`, `scripts/generate-service-pages.js` and `scripts/seo-smoke-test.js`.

These are local application tests. They do not prove that the live site is reachable to Google or Bing, that the GTM container has triggers for the new event names, or that GA4 receives them.

## Production and crawl status

Render deployed commit `7287382` from `deploy/render-neon-r2`; the Render dashboard showed it Live. Production checks on 1 December 2026 returned HTTP 200 for `/`, `/robots.txt`, `/sitemap.xml`, all 13 service URLs, `site.css`, `site.js`, `analytics.js`, `favicon.svg` and the social-preview image. Every service page returned its expected canonical and title, and the sitemap contained all 13 service URLs. `/admin`, `/account`, `/login` and `/register` returned `noindex,nofollow,noarchive` and `no-store`; unauthenticated `/api/admin/projects` returned 401 with the same protections. The apex `robots.txt` URL redirected with HTTP 301 to the canonical `www` host.

One initial browser request during the rollout returned Render 502 while the deployment was still in progress; the subsequent browser reload returned HTTP 200 and rendered all specialist links. This was transient during rollout; no broader cause is inferred. Prior user-provided reports said Google Live URL inspection passed and Bing Live URL inspection still reported a robots.txt block. The Bing issue remains unresolved until Bing's own Live URL Inspection succeeds. A simulated crawler user-agent is not evidence of a verified crawler.

**Live spot check (7 December 2026):** `/robots.txt` remains available and points to the canonical sitemap. The live `/sitemap.xml`, however, returned only eight general site URLs and omitted all 13 public service URLs. The checked-in `public/sitemap.xml` has been updated and `npm run test:seo` now checks that static sitemap against all expected public routes. This correction is local and is not live until deployed; verify the production sitemap after deployment. Search rankings cannot be confirmed from an HTTP check and require Search Console performance data. A `meta keywords` tag was not added because Google does not use it for web ranking.

Before calling this complete in production:

1. Deploy through the existing approved Render workflow after reviewing the diff.
2. Verify canonical `www` and apex redirect behavior, `/robots.txt`, `/sitemap.xml`, all 13 service URLs and key assets over HTTPS.
3. Validate structured data with Google's and Bing's available diagnostics.
4. Submit the sitemap and run Google and Bing Live URL inspections. Record each result; do not infer crawling from HTTP 200 alone.
5. In GTM preview, test consent denial and acceptance; verify the container deliberately maps only approved event names to GA4. Confirm no form values enter analytics.

## Limitations and deferred work

- Neon quota issues block safe work on blog publishing, CRM pipeline/source fields, durable duplicate detection and attribution. No schema changes or migration were attempted.
- There is no blog CMS or article publishing workflow. Calendar topics below are editorial proposals only.
- Actual query volumes, rankings, conversion rates, client results and campaign performance are unknown. No paid keyword APIs or ad spend were used.
- No off-site link building, directory submissions, citation creation or Google Business Profile edits were performed. A verified street address and location-specific business details were not available, so no LocalBusiness/address markup was added.
- No admin reporting dashboard or full CRM pipeline was added; these remain database-dependent and outside this migration-free release.
- Search Console, Bing Webmaster Tools, GTM and GA4 production credentials/access were not used.
- Enquiry storage still depends on the database; the fallback contact email is presented to the user but the application does not send an email.
