# Eaglebytes SEO, GEO and AEO Audit

**Audit date:** 18 December 2026 (IST)
**Production site:** https://www.eaglebytes.in
**Scope:** Public sitemap routes, indexing directives, initial HTML, metadata, keyword intent, structured data and lead-measurement readiness.
**Deployment status:** No changes from this pass have been deployed.

## Executive summary

The live sitemap contains 41 canonical URLs: 8 core pages, 13 service pages, 10 public demos and 10 project details. All 41 returned HTTP 200 in a direct production crawl; each had a title, meta description and canonical URL, and the titles were unique. Four known private HTML routes also return HTTP 200 and carry `noindex`, but `robots.txt` currently blocks those same routes, preventing crawlers from reliably seeing the directive.

The crawl found five indexable routes without an H1 in their initial HTML: `/solutions`, `/portfolio`, `/pricing`, `/demo/natural-coffee` and `/demo/trimurti-dham`. The Tavola demo has eight H1 elements in its HTML, but seven are marked `aria-hidden="true"` carousel alternatives; it has one accessible primary heading. The current worktree now supplies initial headings for the five missing routes and improves the marketing-page headings. The changes pass local production-build and HTML checks but have not been deployed.

The production sitemap still emits 31 stale `<lastmod>` values, all `2018-10-20`. The selected worktree now emits per-route content dates for all 8 core pages, 13 services and 10 demos, based on Git history for unchanged content and the verified 18 December content edits. The 10 production project entries remain undated because no reliable project modification timestamp is available. Unverified filesystem-derived `Last-Modified` headers remain omitted from generated HTML.

Search demand was assessed directionally with Google Trends and qualitative India SERP snapshots. No absolute query volumes, keyword-difficulty scores, Search Console performance, rankings, Core Web Vitals or AI-search visibility data were available. No city doorway pages, invented case studies, customer outcomes, reviews or credentials were added.

## Production crawl snapshot

The crawl fetched every URL listed by the live sitemap plus `/admin`, `/account`, `/login` and `/register`.

| Check | Production result |
|---|---|
| `/sitemap.xml` | HTTP 200; 41 unique canonical URLs |
| Sitemap composition | 8 core + 13 services + 10 demos + 10 projects |
| Listed route responses | 41/41 HTTP 200 |
| Titles | Present and unique across the 41 listed routes |
| Descriptions and canonicals | Present across the 41 listed routes |
| Missing initial-HTML H1 | `/solutions`, `/portfolio`, `/pricing`, `/demo/natural-coffee`, `/demo/trimurti-dham` |
| Multiple H1 elements | `/demo/tavola` has 8 total; 7 are `aria-hidden`, leaving one accessible primary H1 |
| Sitemap dates | 31 values, all `2018-10-20`; 10 project entries have no date |
| `/robots.txt` | HTTP 200; production allows general crawl, disallows `/api/` and four private HTML routes |
| Private pages | All four return HTTP 200 with `noindex`; the worktree removes their robots.txt blocks so crawlers can see it |
| Unknown route | Existing regression checks expect HTTP 404 |

The live sitemap does not contain API, admin, account, login or registration URLs. `/api/` remains disallowed. The local robots change removes only the private HTML page blocks and retains their existing noindex controls.

### Before / after in the selected worktree

| Issue | Live baseline before changes | Local worktree after changes |
|---|---|---|
| Sitemap dates | 31 dates all `2018-10-20` | 31 route-specific, source-backed dates; project records remain undated |
| Private-page crawlability | Four noindex routes blocked in `robots.txt` | All four crawlable and still `noindex`; `/api/` remains disallowed |
| Initial HTML headings | Five indexable routes lacked an H1 | All five now have meaningful server-rendered H1s |
| Listed route responses | 41/41 HTTP 200 | Local sitemap fixture: 40/40 HTTP 200 (31 public content routes + 9 checked-in fallback projects); live production recheck: 41/41 |

### Sitemap date provenance

`lastModified` is stored with each page record and validated as a real `YYYY-MM-DD` calendar date before sitemap output. The 18 December dates correspond to content changed in the selected worktree; unchanged legal pages and older demos use their 7 December Git content-history dates. No packaged file mtimes are used.

| Sitemap routes | `lastmod` |
|---|---|
| `/`, `/about`, `/services`, `/solutions`, `/portfolio`, `/pricing` | `2026-12-18` |
| `/privacy-policy`, `/terms-of-service` | `2026-12-07` |
| All 13 `/services/*` routes | `2026-12-18` |
| `/demo/natural-coffee`, `/demo/trimurti-dham` | `2026-12-18` |
| `/demo/clove`, `/demo/kolibri-studio`, `/demo/pardus-studio`, `/demo/premium-coffee`, `/demo/ravioli-specials`, `/demo/tavola`, `/demo/velluto`, `/demo/zahrya-kunafa` | `2026-12-07` |
| 10 `/project/*` routes | Omitted until reliable project modification dates exist |

### Rendering and internal links

- The home page's live H1, “Engineering Digital Experiences,” is brand-led rather than service-descriptive. The worktree changes it to “Website and software development for growing businesses.”
- The initial HTML for Solutions, Portfolio and Pricing was missing its main heading and introduction. Existing worktree SSR components provide those sections; this pass improves their headings and copy.
- Natural Coffee and Trimurti Dham demos previously put their primary content inside client-rendered applications, leaving the initial HTML without an H1. The worktree now provides the same visible heading and introduction before the client app replaces the placeholder.
- Project detail routes are included in the sitemap and have project-specific metadata and headings. The initial portfolio HTML now links to all nine records in the existing published-project fallback dataset; the client API replaces these with the current live project list after loading. The tenth live project remains discoverable through the sitemap and client-rendered list.
- Existing service pages include service-specific process, deliverables and visible FAQs. Existing project descriptions are not augmented with unverified results or testimonials.

### Metadata, semantics and schema

- Route metadata uses unique titles and descriptions, canonical links and social metadata through the existing Next.js/Node rendering paths.
- Structured data in the application includes Organization, WebSite, WebPage, Service, ItemList and BreadcrumbList entities. The code does not assert a street address, LocalBusiness location, customer reviews or aggregate ratings.
- Visible service FAQs remain useful on-page content. No `FAQPage` markup was found or added. Google limits FAQ rich results to well-known authoritative government and health sites; adding schema would not make these commercial service pages eligible.
- No extra city pages were created. The site can accurately identify Eaglebytes as Kolkata-based while targeting projects across India, as already stated on the site.
- The client-rendered portfolio directory and interactive demos should continue to be checked after hydration as well as in initial HTML.

## Keyword and competition research

Google Trends India comparisons (past five years) were used as relative-interest signals only. The reported numbers are normalized within each separate chart; they are not monthly search counts, difficulty scores or comparable across different charts. A `0` means insufficient sampled data for the term in that chart, not proof of no searches.

| India comparison chart | Relative-interest values |
|---|---|
| Website design company / website development company / web development company | 25 / 27 / 35 |
| Custom software development / CRM software development / CRM software | 8 / 0 / 55 |
| Hospital management software / healthcare software / real estate CRM | 9 / 30 / 11 |
| SEO services / digital marketing agency / mobile app development | 18 / 53 / 24 |
| AI automation / AI agents / business process automation | 16 / 20 / 1 |

The manual India SERP snapshots for website development, custom CRM, healthcare software and SEO services showed established agencies, specialist vendors and third-party directories such as Clutch, Techreviewer and GoodFirms. This is a qualitative competition observation, not a measured keyword-difficulty assessment.

See [KEYWORD_STRATEGY.md](./KEYWORD_STRATEGY.md) for intent mapping, candidate primary/secondary phrases, chart links and research limitations.

## GEO and AEO readiness

- Company identity, Kolkata base, contact details, service descriptions and India service area are represented in crawlable site content and existing structured data.
- Service pages explain capabilities, intended workflows, delivery steps and relevant limitations. Content avoids unverified certifications, promised rankings and guaranteed business outcomes.
- The worktree keeps important headings and introductions in initial HTML on the audited marketing/demo routes.
- Service FAQs are visible, concise and question-led. Do not add schema for the sake of an AI-search claim; no special markup guarantees inclusion in generative answers.
- No original project metrics or named customer results were present in the evidence supplied for this audit. Project pages should remain descriptive unless approved source material is available.
- Google's current guidance describes its generative search features as using its core Search systems; there is no verified universal “AI visibility” score available for this site.

## Organic lead measurement

Existing code contains consent-gated events for `form_start`, `form_submit`, `generate_lead`, and phone, email and WhatsApp interactions. This confirms instrumentation paths exist in source; it does not confirm that an Analytics property receives the events or that the lead source is attributable.

No Google Search Console or Analytics property access was available. Organic sessions, form conversions, call/WhatsApp attribution and qualified-lead counts are therefore **not measured in this report**. Do not add personal form values to analytics events. The measurement gaps and a reporting template are in [SEO_MONITORING_REPORT.md](./SEO_MONITORING_REPORT.md).

## Changes in the selected worktree

This pass updates national service metadata and primary headings, adds initial HTML headings to the two JavaScript-rendered demos, renders published-project links in the initial portfolio HTML, removes robots.txt blocks from noindex HTML routes, and replaces stale sitemap dates with validated per-route content dates. Project dates and generated HTML `Last-Modified` headers remain omitted until reliable timestamps exist. It also updates focused SEO regression checks and the audit/monitoring documentation.

These source changes passed the local production build, SEO regression suite, content validator and initial-HTML checks. They have not been committed, pushed or deployed. Earlier deployment and investigation reports now contain dated notes pointing to this current baseline.

## Validation completed in the selected worktree

- `npm run validate:seo-content` passed for 8 primary routes and 13 specialist service routes.
- `npm run test:seo` passed, including exact sitemap-date coverage, robots/noindex status, generated HTML headers, project eligibility and demo-heading checks.
- `npm run build` passed, including Next.js's TypeScript stage and static generation.
- `npm run test:seo:html` passed for 21 static routes and one project route against the local production build.
- The local sitemap parsed as XML, contained 31 exact content dates and had 40 unique canonical URLs in the nine-project fallback dataset; every listed local route returned HTTP 200.
- A read-only live recheck confirmed valid sitemap XML, 41/41 listed routes returning HTTP 200 and 31 production dates still set to `2018-10-20`. The four private routes still return HTTP 200; production `robots.txt` still blocks them until deployment.
- No standalone lint script or ESLint installation is available. There is no standalone TypeScript script; the build's TypeScript stage passed.

Production remains unchanged because no deployment occurred. After explicit deployment approval, rerun the live sitemap/robots/route checks and Google Search Console URL Inspection. No deployment should occur without explicit approval.

### Access or evidence still needed

- Google Search Console and Analytics access to report impressions, clicks, organic sessions, indexing exclusions and conversions.
- Measured India/city query data before further keyword prioritization or any city landing-page proposal.
- Mobile and desktop PageSpeed/Lighthouse plus field Core Web Vitals data.
- A review of crawlable portfolio-to-project links and demo content after client hydration.
- A confirmed process for assigning organic source and qualification status to enquiries.
- A documented, repeatable sample for observing AI search citations; results must be labeled anecdotal, not a rank metric.

## References

- [Google Search title-link guidance](https://developers.google.com/search/docs/appearance/title-link)
- [Google noindex guidance](https://developers.google.com/search/docs/crawling-indexing/block-indexing)
- [Google generative AI search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
- [Google FAQ rich-result change](https://developers.google.com/search/blog/2023/08/howto-faq-changes)
- [Google Trends](https://trends.google.com/trends/)
