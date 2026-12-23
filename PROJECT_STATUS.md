# EagleBytes project status

## Current implementation phase — 2 December 2026

### Page migration — 7 December 2026

The Eaglebytes site pages are rendered by Next.js from `content/site-pages.json`, and service detail pages are rendered from `service-pages.json`. The ten project previews are converted to JSON under `app/demo/content/` and rendered by the Node.js handler, retaining their sandbox policy and static assets. All 36 checked-in `.html` files were removed. The Node fallback and SEO smoke test now use the JSON sources.

The latest user-reported Bing Webmaster Tools Live URL Inspection confirms the production homepage is indexable and no longer reports the previous robots.txt restriction. The pre-release production crawl returned HTTP 200 for all 39 listed URLs. It found an outdated 167-character homepage description, six demo pages missing descriptions, short or overlong demo descriptions, and short project/service descriptions. This metadata-only release replaces the homepage title/description with the approved copy, adds or refines unique page descriptions, and keeps rendered Open Graph, Twitter and WebPage descriptions synchronized. Canonical URLs and robots.txt, sitemap, IndexNow, DNS and Cloudflare configuration are preserved. No paid services, hosting upgrades or configuration changes are involved.

The homepage production metadata before this change was:

- Title: `Eaglebytes – Web design and development studio`
- Description: `Eaglebytes is a Kolkata website development and digital studio building custom websites, CRM software, AI automation and digital marketing for businesses across India.` (167 characters)
- Exactly one description tag was present. The mismatch with the approved title/description was the remaining reported SEO/GEO issue.

**Validation for this release:** `npm run generate:service-pages` and `npm run test:seo` passed. The smoke test checks unique descriptions and Open Graph/Twitter/WebPage synchronization across all 39 sitemap-page fixtures (including all services, demos and published-project examples), plus a dynamic project case. The static source audit passed, and `git diff --check` passed with line-ending warnings only. The pre-release production crawl returned HTTP 200 for all 39 sitemap URLs; the homepage metadata recorded above is the production baseline before this release.

The SEO/content and lead-generation release was deployed to Render as commit `7287382` on 1 December 2026. Production HTTP checks passed for the homepage, robots.txt, sitemap, all 13 service pages and public assets. Private-page noindex/no-store headers and unauthenticated admin API protection also passed.

- Added 13 static service pages with distinct titles/descriptions, visible scoped content, FAQs, canonical URLs, Service/Breadcrumb structured data, sitemap entries and links from `/services`.
- Strengthened shared Organization/WebSite/WebPage metadata and social preview tags without inventing a street address, reviews, credentials or outcomes.
- Added allow-listed analytics interaction events that remain disabled until optional analytics consent. Events contain no form field values. Actual GTM/GA4 collection still requires production verification and suitable container triggers.
- Added a hidden contact anti-spam field. When enquiry storage fails, the API returns HTTP 503 and the form explicitly offers email; it cannot guarantee durable lead capture while Neon is unavailable.
- Updated privacy disclosure and provided keyword mapping, content calendar, SEO implementation, SEM-readiness, lead-generation and deployment documents. Calendar and campaign plans are proposals, not published content or active ads.
- `npm run generate:service-pages` and `npm run test:seo` pass locally. Tests include all service routes/metadata/schema/sitemap links, consent gating, anti-spam behavior, database-outage contact handling and the existing SEO/media regressions.

**Still blocked or unverified:** Neon quota must be resolved before safely adding CRM fields, source attribution, durable deduplication or database-backed blog publishing. No schema migration was run. No Ads campaign/spend, paid service, GTM publish or DNS change was made. Google Live URL Inspection remains unverified. Bing inspection confirmation above is user-reported; simulated user-agent tests are not proof of crawler access.

See [SEO_IMPLEMENTATION_REPORT.md](./SEO_IMPLEMENTATION_REPORT.md), [KEYWORD_MAPPING.md](./KEYWORD_MAPPING.md), [CONTENT_CALENDAR.md](./CONTENT_CALENDAR.md), [SEM_CAMPAIGN_PLAN.md](./SEM_CAMPAIGN_PLAN.md), [LEAD_GENERATION_REPORT.md](./LEAD_GENERATION_REPORT.md) and [DEPLOYMENT_CHECKLIST.md](./DEPLOYMENT_CHECKLIST.md).

## Release status

Commit `d776ade` (“Optimize video delivery and technical SEO”) was pushed to `deploy/render-neon-r2`; production serves the new hashed hero and optimized assets. The release preserves the existing branding, admin/CRM, forms, analytics consent behavior, SEO routes and integrations.

Portfolio cards now use Eaglebytes-hosted images and video posters from each linked demo, avoiding failed Neon Storage cover URLs while keeping the saved project media unchanged. Velluto and Tavola use local demo images; other demos use their generated local WebP posters. `npm run test:seo`, JavaScript syntax checks and `git diff --check` passed for this change.

Project access now includes subscriber-gated text downloads for source code and prompts. Admins can attach one private ZIP archive per project (10 MiB maximum); archives are stored in the existing database and are never extracted or executed. This uses existing infrastructure only, but uploaded ZIPs consume the database's available storage quota. Smoke tests cover upload authorization, ZIP validation, subscriber gating and download responses.

With the user's approval, Cache-Control metadata was updated on seven public Neon video objects. Their Content-Length, MIME type and sampled byte ranges were verified unchanged. No database rows/schema or source video bytes were modified, and no Neon media derivatives were uploaded.

The application uses Next.js for the main website and a Node.js HTTP server for APIs, local database access, static assets and isolated project previews. Main page content and demo markup are stored as JSON; no standalone HTML source pages are required. Production uses Neon PostgreSQL and Neon Object Storage on Render, with local SQLite as a fallback and Cloudflare in front of Render.

## SEO and performance implementation

- robots.txt rules allow public pages and assets; admin, account, login and registration retain noindex/no-store protection. The latest user-reported Bing Live URL Inspection confirms homepage indexability and no longer reports a robots block.
- `/robots.txt` and `/sitemap.xml` are served by the Node server. HTTPS `www.eaglebytes.in` is canonical, and sitemap generation includes static pages and published project URLs when the database is available.
- Public pages and project pages retain titles, descriptions, Open Graph metadata, canonical URLs and JSON-LD. This local phase adds specialist service-page metadata. Optional IndexNow support uses the `INDEXNOW_KEY` environment variable.
- Portfolio video sources are deferred; WebP posters load first; responsive hashed variants initialize on viewport proximity/interaction. Reduced-motion/data-saving and one-active-video behavior are supported.
- The original hero and Neon source videos remain preserved. The built-in server delivers versioned local assets with immutable caching, validators and byte ranges, and compresses suitable text resources. MP4 is not compressed.
- Future randomized public uploads set immutable Cache-Control metadata. The seven existing public Neon video objects now have one-year immutable caching.
- GTM remains consent-gated. Self-hosted WOFF2 assets replace main-site Google Fonts stylesheet requests.

## Validation evidence

- `npm run test:seo`: passed; covers robots/sitemap, public/private metadata, project filtering, consent markup, demo deferral, manifest mapping, gzip, cache validators, ranges and redirects.
- Node syntax checks passed for changed application and tooling scripts. `git diff --check` passed with line-ending warnings only.
- Demo media preparation ran twice with an identical manifest. The inventory parsed as 246 data rows (247 lines including the header), and all 65 checked generated-asset records matched files and sizes.
- Local synthetic-data browser checks: desktop cold load 1,625,176 B with no added portfolio video requests after scrolling; mobile cold load 720,321 B, reaching 2,270,597 B after loading one mobile derivative. Reduced-motion mode initialized no video sources.
- Production Chromium checks after deploy: desktop first-party cold transfer 1,353,151 B with one desktop hero; mobile 336,390 B with one mobile hero. Full scrolling added no bytes, but `/api/projects` returned 500, so production portfolio lazy-loading was not validated.
- Production `/robots.txt` and `/sitemap.xml` returned 200; Googlebot/Bingbot are allowed. `/admin` returned `noindex,nofollow,noarchive` and `no-store`. Hashed media returned one-year immutable caching; an MP4 range request returned 206.
- Seven Neon source objects return the immutable Cache-Control header over HTTP; HEAD and range behavior were verified.

## Production blocker and limitations

`/api/projects` returns HTTP 500 and the live sitemap currently omits dynamic project URLs. A read-only connection using the configured Neon URL failed with PostgreSQL code `53000` and an account/project quota-exceeded message. This strongly suggests Neon quota exhaustion, but Render logs were unavailable to prove the local URL and service failure are identical. `/api/plans` and `/api/me` returned 200.

No paid upgrade was made. Resolve the Neon quota within the existing free-service constraints or retest after the free quota resets, then verify `/api/projects`, published project pages and dynamic sitemap entries. Until then, portfolio presentation and dynamic project SEO are degraded.

The production PageSpeed scores and baseline are user-supplied. No post-deploy Lighthouse score, FCP/LCP/TBT/CLS or safe production form/CRM test is available. The project has no configured build, lint or Lighthouse script.

## Release files

Application/configuration: `server.js`, `render.yaml`, `package.json`, `README.md`; `app/`, `components/`, `content/site-pages.json`, `app/demo/content/`; `public/admin.js`, `public/home.js`, `public/lib.js`, `public/site.js`, `public/site.css`, `public/style.css`. The converted demo content and supporting static assets replace the former HTML source pages.

Tooling: `scripts/optimize-media.js`, `scripts/prepare-demo-media.js`, `scripts/seo-smoke-test.js`.

Generated media: responsive hero derivatives/poster; seven desktop and seven mobile video variants and seven posters; extracted demo MP4s and 35 demo posters; self-hosted Archivo/Space Mono fonts and license text; fallback poster. Exact paths and bytes are in [ASSET_INVENTORY.csv](./ASSET_INVENTORY.csv).

Reports: [PERFORMANCE_REPORT.md](./PERFORMANCE_REPORT.md), [VIDEO_OPTIMIZATION_REPORT.md](./VIDEO_OPTIMIZATION_REPORT.md), [ASSET_INVENTORY.csv](./ASSET_INVENTORY.csv), [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md), and [ROLLBACK_PLAN.md](./ROLLBACK_PLAN.md).

At the time of release commit `d776ade`, the four planning files (`SEO_AUDIT.md`, `KEYWORD_STRATEGY.md`, `CONTENT_PLAN.md`, `LEAD_GENERATION_PLAN.md`) were excluded. This later implementation phase updates those plans and adds the reports listed above; none of these latest changes is in that release.
