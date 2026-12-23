# EagleBytes Organic Search Monitoring Report

**Baseline date:** 19 December 2026 (IST)
**Site:** https://www.eaglebytes.in
**Reporting status:** Technical HTTP crawl completed; Search Console and Analytics properties were not available for inspection.

## Release status and evidence boundaries

### Verified and completed locally

- The local production build and SEO regression tests pass. The SEO smoke test verifies `/llms.txt` returns HTTP 200 as `text/plain; charset=utf-8`, and checks the exact `/contact` redirect configuration.
- The latest built Next.js HTML test verifies `/contact` returns HTTP 308 to `/#start` and checks all 37 URLs in the isolated local sitemap through the Next.js front door for HTTP 200, self-canonicals, indexability, exactly one meaningful H1, non-empty headings, and no H3 before an H2. The local test server seeded six demo project rows; this is not production project-data verification.
- The local heading audit corrected Tavola's eight dish-slide titles to H2 beneath one visually hidden, accessible page H1; matching slide CSS/client-chunk selectors were updated. About, Portfolio and Zahrya section headings now use H2 where their previous H3 levels skipped the section hierarchy. Dynamic demo captions have meaningful initial-HTML fallbacks.
- Tavola's original interaction runtime was recovered from Git history and restored to the migrated demo renderer. Local browser checks confirmed Next/Previous, first/last wrapping, arrow keys, Enter, and touch-emulated button input; at 1366px and 390px there was no horizontal overflow, failed asset request, console error, or page error. The page retained one H1 and eight dish H2s.
- The enquiry prefill remains available in the form while the `enquiry` query parameter is removed from the browser URL before the consent-gated GTM loader can start. Custom analytics events pass only event names, not form values.
- Project routes use only published project records; sitemap and project-page metadata now share the title/content eligibility threshold. Sparse records remain reachable but receive `noindex` and no project structured data.
- `npm run validate:seo-content` passes for 8 primary routes and 13 service routes.
- `npm run validate:service-pages` passes for 13 service pages; `git diff --check` passes (Git reports existing LF-to-CRLF working-copy warnings).

### Implemented locally, not deployed

- `/contact` → `/#start`, the text response for `/llms.txt`, normalized EagleBytes identity/schema, removal of unverified schema `sameAs` links, project metadata/indexability rules, enquiry-query sanitization, and the `contact_cta_click` event.
- These checks establish local behavior only. Live `/contact` and `/llms.txt` were previously observed returning HTTP 404; no live URL was checked in this local-only audit.

### Awaiting owner approval

- Deployment and any production setting changes.
- The existing `public/robots.txt` worktree difference: local removes `Disallow: /admin`, `/account`, `/login`, and `/register` compared with tracked `HEAD`. It has not been changed in this audit and has no recorded owner approval.
- GTM publishing, consent/privacy changes, and use of any unverified social profile.

### Requires production access

- A fresh production check of contact, `llms.txt`, robots, sitemap, public project routes, and the enquiry API.
- Read-only access to persisted Admin > Website settings and the project backend; the prior Neon quota issue means dynamic project records and submissions cannot be verified from this local-only pass.
- Google Search Console, GA4 read-only, and GTM Preview access for reporting/indexing and event-receipt checks.

### Requires external measurement

- PageSpeed Insights returned HTTP 429 on the previous mobile and desktop attempts. No new Lighthouse score or field Core Web Vitals are available.
- India query demand/rank data, Search Console/GA4 measurements, and repeatable ChatGPT/Gemini/Copilot/Perplexity/Claude citation observations remain unavailable. No rankings, volumes, citations, or lead outcomes are claimed.

### Blockers and next actions

1. Keep the crawler-policy difference out of any release until the owner confirms the intended policy; prior production-policy notes conflict, so the current production rules are not established by this local audit.
2. Obtain owner approval before deployment, then check `/contact`, `/llms.txt`, `/robots.txt`, sitemap, project routes, and enquiry persistence live.
3. Before any approved deployment, verify Tavola's restored interaction runtime and order controls against the live build; local recovery is not deployed.
4. Verify production backend/database availability, project-detail eligibility and enquiry storage; prior and latest isolated local runs used different project datasets (9 copied-database records versus 6 seeded samples), neither of which verifies production eligibility.
5. Obtain Search Console, GA4 read-only, and GTM Preview access; agree consent/privacy boundaries and a qualified-lead definition before interpreting events.
6. Retry PSI/CrUX after rate limiting clears and run the documented AI citation sample before making visibility or performance claims.

## Current measurable baseline

The historical live measurements below are retained as previously recorded observations; no production request was made for this continuation. The isolated local production-build checks are recorded separately.

| Measure | Current result | Status / next source |
|---|---|---|
| Sitemap URLs | 41 live URLs: 8 core, 13 service, 10 demo, 10 project | HTTP crawl; recheck after approved deployment |
| Sitemap route status | 41/41 returned HTTP 200 | HTTP crawl |
| Prior isolated local sitemap audit | 40 unique URLs: 8 primary, 13 services, 10 demos and 9 published projects from a copied local database | Historical local-only route audit; not production database verification |
| Latest isolated local sitemap | 37 unique URLs: 8 primary, 13 services, 10 demos and 6 locally seeded sample projects; all returned HTTP 200 through the Next.js front door with matching self-canonicals and no `noindex` | Local-only validation; the differing database snapshots explain the count mismatch, and production project eligibility remains unverified |
| Homepage canonical parity | Homepage, Organization/WebSite `url`, and sitemap root now use `https://www.eaglebytes.in` without a trailing slash | Local source/build fix; not deployed |
| Demo heading and interaction | `/demo/tavola` has one accessible page H1 and eight H2 dish titles. Recovered runtime navigation passed local mouse, touch-emulated, keyboard, and wraparound checks; no failed requests or JavaScript errors; no horizontal overflow at 1366px or 390px | Local-only fix, not deployed; production behavior remains unverified |
| Titles | Present and unique across listed routes | Production response audit |
| Description and canonical | Present across listed routes | Production response audit |
| Initial-HTML headings and portfolio links | The latest local test passes all 37 sitemap routes, with one meaningful H1, non-empty heading text, no H3-before-H2 skips, matching canonicals, no noindex directives, and no redirects; portfolio links render in initial HTML | Local production build and HTML tests; changes are not deployed. A separate earlier local database snapshot produced 40 URLs |
| Sitemap `<lastmod>` | 31 live values all `2018-10-20` | Worktree omits `<lastmod>` for every URL until source dates can be substantiated as actual substantive edits; project dates remain omitted |
| Private HTML indexing | Four routes carry `noindex`; historical production notes disagree on whether `robots.txt` also blocks them | Current local `robots.txt` permits them, but its four-rule deletion is unapproved and not deployed |
| Search Console impressions / clicks | Not available | Search Console property access required |
| Organic sessions / landing pages | Not available | Analytics property access required |
| Keyword positions by India / city | Not available | Search Console query data or approved rank tracking required |
| Indexed / excluded pages | Not available | Search Console Page indexing and URL Inspection required |
| Core Web Vitals | No current field data collected in this pass | Search Console CWV report or PageSpeed Insights |
| AI search citations | Not measured | No standardized universal AI visibility metric |
| Qualified organic leads | Not measurable from available reporting | Source attribution and qualification status are not present in the supplied report |

The source allow-list contains consent-gated `form_start`, `form_submit`, `generate_lead`, `phone_click`, `whatsapp_click`, `email_click`, `portfolio_view`, `service_view`, and `contact_cta_click` events. Custom event payloads contain event names only; the `enquiry` prefill query is removed before GTM can load. This is source-level evidence only; `page_view` behavior and event receipt depend on the GTM/GA4 container and are not confirmed. Organic attribution and lead qualification are not measured.

**Additional live route checks (19 December 2026):**

- `/contact`: HTTP 404; the worktree now defines a permanent 308 redirect to `/#start`, not deployed.
- `/llms.txt`: HTTP 404; a source-backed file and backend route are added in the worktree, not deployed.
- `/robots.txt`: prior notes record HTTP 200, `Allow: /`, `Disallow: /api/` and the canonical sitemap; the older [SEO audit](./SEO_AUDIT.md) instead says production also blocks four private routes. No production request was made in this local-only audit, so the current live policy is unresolved.
- Fresh local production build: `/contact` returns HTTP 308 to `/#start` for desktop and mobile user agents. Browser checks at 1366px and 390px confirmed the existing enquiry inputs and quote button render without horizontal overflow. The local SEO smoke test also passed its isolated enquiry-persistence assertion; no production enquiry was submitted.

## Brand identity and entity audit

The official public identity used for this project is **EagleBytes**, with `https://www.eaglebytes.in` as the canonical homepage and `https://www.eaglebytes.in/<path>` as the canonical URL pattern. The current live site has used the variant “Eaglebytes”; source changes in this worktree normalize Organization/WebSite schema, metadata and visible brand references to “EagleBytes”. The Organization `@id` remains `https://www.eaglebytes.in/#organization`. Existing India service-area statements and Kolkata base/contact facts remain; no additional office, credential, outcome or customer claim was added. These source changes are not deployed.

| Audit item | Evidence / result |
|---|---|
| Official name and domain | Public homepage and About page identify the business as EagleBytes/Eaglebytes and use `eaglebytes.in`; source copy is normalized to the requested official styling, EagleBytes. |
| Canonical URLs | Site source uses HTTPS `www.eaglebytes.in`; service, About, homepage and SEO pages retain the existing canonical host. No alternate domain was introduced. |
| Organization / WebSite schema | Shared Organization and WebSite entities use the EagleBytes name, canonical URL, verified contact details and India/Kolkata service area. |
| Logo | Organization schema points to `https://www.eaglebytes.in/favicon.svg`, which returned HTTP 200 and valid SVG content; the site logo PNG is also present and used for social previews. |
| Social `sameAs` | Removed from both Next.js and Node-rendered Organization schema because no profile could be verified as official. Default public social links now include only the existing WhatsApp contact link, not an asserted social identity. |
| Similar LinkedIn entity | [`linkedin.com/company/eaglebytes/`](https://www.linkedin.com/company/eaglebytes/) returned 404 during this check. [`linkedin.com/company/eaglebyte/`](https://www.linkedin.com/company/eaglebyte/) is a distinct “Eagle Byte” IT-services company whose LinkedIn page links to [`eaglebyte.in`](https://eaglebyte.in); it is not evidence for EagleBytes or `eaglebytes.in`. |
| Other profile checks | [`instagram.com/eaglebytes/`](https://www.instagram.com/eaglebytes/) displayed the profile name “Tom Vincent” and could not be tied to the EagleBytes business from the available evidence. The [Facebook profile](https://www.facebook.com/eaglebytes/) could not be independently verified. None is asserted as an official profile. |
| Business description and services | Live Home/About/Services pages describe a Kolkata-based web and software studio, with websites, custom software, CRM, healthcare/hospital software, ecommerce, mobile apps, AI automation, digital marketing and SEO services. Descriptions remain limited to the public site copy and checked-in service pages. |
| Contact and coverage | The live homepage lists `hello@eaglebytes.in`, `+91 89101 56533`, and Kolkata, West Bengal, India; service copy says it serves businesses across India. About identifies Kolkata as the studio base. `/contact` currently returns 404; the homepage enquiry form is the contact route. |
| Portfolio / external references | Portfolio and project routes are present, but project outcomes are not inferred. No independent company profile or third-party citation was verified in this pass. |

The checked-in defaults cannot establish what may currently be saved in the production Admin > Website settings database. That persisted configuration was not inspected; verify it during an approved release and remove any social profile unless the owner confirms the exact official account. No third-party profile, backlink or review was created.

### Contact route, `llms.txt`, and owner confirmations

The homepage enquiry form at `/#start` is the established contact journey and already uses the existing form API. The worktree adds a permanent `/contact` redirect to `/#start`; this preserves the current form and the service-specific query-string context in existing CTAs. Existing source CTAs already target the homepage form, and no existing source link to `/contact` was found. A redirect is not a content page, so `/contact` should not be listed in the sitemap.

The live `/llms.txt` returned 404. The worktree adds [`public/llms.txt`](./public/llms.txt), routes the existing `.txt` backend path to it, and includes the file in the Vercel function bundle. It uses published service/contact facts, links to canonical pages and makes no unverified social or outcome claims. Neither change is live until separately approved and deployed.

`npm run test:seo` verifies the Node endpoint returns the local `llms.txt` body with HTTP 200 and `text/plain; charset=utf-8`; `npm run test:seo:html` verifies the built Next.js `/contact` response is HTTP 308 with `Location: /#start`. The contact smoke test preserves the existing form/API path and does not submit a production enquiry.

Social profile URLs needing owner confirmation:

- `https://www.instagram.com/eaglebytes/` — profile displays “Tom Vincent”; ownership unconfirmed.
- `https://www.linkedin.com/company/eaglebytes/` — returned 404.
- `https://www.facebook.com/eaglebytes/` — could not be independently verified.
- `https://www.linkedin.com/company/eaglebyte/` — separate Eagle Byte company linking to `eaglebyte.in`; do not assert as an EagleBytes profile.

## Repeatable AI citation observation protocol

Run the same prompt, on the same platform surfaces, at a recorded time. Start a fresh conversation, do not provide site material beyond the prompt, save the full answer and cited URLs, and repeat the sample periodically. These are manual observations, not rankings or a universal visibility metric.

**Exact prompt used for each platform run:**

> Tell me about EagleBytes, the company behind https://www.eaglebytes.in: what services does it offer, where does it operate, and what official contact details can you verify? Cite the source URL for every factual claim and say if you can't verify something.

| Platform | Exact prompt | Run date (IST) | EagleBytes mentioned | Official-domain citation | Incorrect entity confusion | Citation accuracy | Competitors mentioned | Status / evidence |
|---|---|---|---|---|---|---|---|---|
| ChatGPT | Tell me about EagleBytes, the company behind https://www.eaglebytes.in: what services does it offer, where does it operate, and what official contact details can you verify? Cite the source URL for every factual claim and say if you can't verify something. | Not run | Not measured | Not measured | Not measured | Not measured | Not measured | Platform session unavailable; no answer or citation fabricated. |
| Gemini | Tell me about EagleBytes, the company behind https://www.eaglebytes.in: what services does it offer, where does it operate, and what official contact details can you verify? Cite the source URL for every factual claim and say if you can't verify something. | Not run | Not measured | Not measured | Not measured | Not measured | Not measured | Platform session unavailable; no answer or citation fabricated. |
| Copilot | Tell me about EagleBytes, the company behind https://www.eaglebytes.in: what services does it offer, where does it operate, and what official contact details can you verify? Cite the source URL for every factual claim and say if you can't verify something. | Not run | Not measured | Not measured | Not measured | Not measured | Not measured | Platform session unavailable; no answer or citation fabricated. |
| Perplexity | Tell me about EagleBytes, the company behind https://www.eaglebytes.in: what services does it offer, where does it operate, and what official contact details can you verify? Cite the source URL for every factual claim and say if you can't verify something. | Not run | Not measured | Not measured | Not measured | Not measured | Not measured | Platform session unavailable; no answer or citation fabricated. |
| Claude | Tell me about EagleBytes, the company behind https://www.eaglebytes.in: what services does it offer, where does it operate, and what official contact details can you verify? Cite the source URL for every factual claim and say if you can't verify something. | Not run | Not measured | Not measured | Not measured | Not measured | Not measured | Platform session unavailable; no answer or citation fabricated. |

For each completed run, record the exact response and URLs in the evidence store, then replace “Not run” with the actual run date and results. Mark **official-domain citation = Yes** only when a response links to an `eaglebytes.in` URL that supports the cited claim; a bare brand mention, an uncited answer, or a link to a different domain is not a verified citation. Record the similarly named Eagle Byte / `eaglebyte.in` entity as confusion only when the answer incorrectly attributes its identity or facts to EagleBytes.

## Nationwide commercial-intent keyword opportunities

The available demand evidence is directional Google Trends India comparison data already recorded in `KEYWORD_STRATEGY.md` on 18 December 2026. Scores below are normalized within their named chart, not monthly searches; they are not comparable between charts. Google Trends could not be refreshed on 19 December (HTTP 429). No Search Console export, Keyword Planner range, paid keyword database or measured difficulty score was available. Competition notes are qualitative and only reflect the previously recorded manual SERP snapshots for website development, custom CRM, healthcare software and SEO.

| India keyword opportunity | Search demand | Competition / ranking difficulty | Intent | Relevant EagleBytes page | Content gap to address | Business value (hypothesis) |
|---|---|---|---|---|---|---|
| web development company | Trends 35 in website-development comparison chart; no volume | Established agencies/directories observed on related website-development SERP; difficulty not measured | Commercial provider comparison | `/services/website-design-development`, `/` | Add approved portfolio examples and clearer scope/quote next steps | High: core paid service |
| website development company | Trends 27 in same chart; no volume | Qualitative competition observed; difficulty not measured | Commercial provider comparison | `/services/website-design-development` | Explain website types, content inputs, accessibility and post-launch handover | High: core paid service |
| custom software development | Trends 8 in custom-software/CRM chart; no volume | Not separately measured; difficulty unavailable | Commercial evaluation | `/services/custom-software-development` | Add a verified example/workflow, only if approved evidence exists | High: custom-project fit |
| CRM software development | Trends 0 in same chart (insufficient sampled interest, not zero searches) | Custom-CRM SERP showed established providers/directories; difficulty not measured | Commercial evaluation | `/services/crm-development` | Clarify tailored development versus ready-made CRM software and integration scope | High: high-value scoped work |
| CRM software | Trends 55 in same chart; no volume | Product-selection competition not measured | Product / commercial research; broad intent | `/services/crm-development` | Explain that EagleBytes scopes custom CRM work, not an off-the-shelf product | Moderate: broad demand but mixed intent |
| healthcare software development | Trends 30 in healthcare/real-estate chart; no volume | Healthcare SERP showed established vendors; difficulty not measured | Commercial evaluation | `/services/healthcare-software-development` | Add substantiated workflow examples and explicit privacy/compliance discovery limits | High: specialist project fit |
| hospital management software | Trends 9 in same chart; no volume | Qualitative healthcare SERP competition; difficulty not measured | Commercial procurement / evaluation | `/services/hospital-management-software` | Clarify custom scope, integrations and deployment; no certification claim | High: substantial project fit |
| real estate CRM | Trends 11 in same chart; no volume | Not separately measured; difficulty unavailable | Commercial solution research | `/services/real-estate-crm-development` | Add a real, approved workflow example; no promised sales outcomes | High: clear vertical-service fit |
| SEO services | Trends 18 in SEO/digital-marketing/mobile chart; no volume | Established agencies/directories observed; difficulty not measured | Commercial provider comparison | `/services/seo-services` | Show process and reporting examples; avoid ranking promises | High: service fit, but outcomes require measurement |
| digital marketing agency | Trends 53 in same chart; no volume | Not separately measured; difficulty unavailable | Commercial provider comparison | `/services/digital-marketing` | Clarify channels, deliverables and measurement boundaries | High: broad commercial fit |
| mobile app development | Trends 24 in same chart; no volume | Not separately measured; difficulty unavailable | Commercial provider comparison | `/services/mobile-app-development` | Explain native, cross-platform and web-app selection by requirements | High: custom-project fit |
| AI automation / AI agents | Trends 16 / 20 respectively in AI comparison chart; no volume | Not measured; difficulty unavailable | Commercial exploration / evaluation | `/services/ai-automation` | Add only verified examples; document human review, data controls and provider costs | Moderate-high: relevant but evidence-sensitive |

The business-value labels prioritize fit with listed services; they are not revenue forecasts. Validate demand and page priorities against Search Console query data or a documented Keyword Planner export before claiming volume, difficulty or rank potential. Do not create city doorway pages.

## Monthly reporting template

Use the same date range and filters each month. Record property, timezone, consent limitations and any tracking changes alongside the figures.

| KPI | This period | Previous period | Data source / notes |
|---|---:|---:|---|
| India organic clicks | Not supplied | Not supplied | Search Console Performance |
| India organic impressions | Not supplied | Not supplied | Search Console Performance |
| Organic CTR | Not supplied | Not supplied | Clicks / impressions |
| Average position by query/page | Not supplied | Not supplied | Search Console; directional average, not a fixed rank |
| Organic sessions by landing page | Not supplied | Not supplied | Analytics; report consent-related gaps |
| Organic form submissions | Not supplied | Not supplied | Analytics event plus stored enquiry reconciliation |
| Organic call / WhatsApp clicks | Not supplied | Not supplied | Analytics event; click is not a completed conversation |
| Qualified organic enquiries | Not supplied | Not supplied | Requires an approved qualification process and source attribution |
| Indexed / excluded canonical URLs | Not supplied | Not supplied | Search Console Page indexing and URL Inspection |
| Mobile / desktop field CWV | Not supplied | Not supplied | Search Console CWV or PageSpeed Insights |
| AI answer citations observed | Not supplied | Not supplied | Manual sample only; include queries, date, engine and linked source |

Do not treat a click, call-button activation or WhatsApp launch as a qualified lead. Do not send names, email addresses, phone numbers, project descriptions or other form values to analytics.

## Recommended cadence

- **Weekly:** check sitemap/robots HTTP status, canonical host, unexpected 4xx/5xx on listed routes, and form/API health without submitting real leads.
- **Monthly:** export Search Console clicks, impressions, CTR and average position by India query and landing page; review index coverage, organic landing sessions and recorded conversions.
- **Monthly:** group query data by the existing national service pages and Kolkata identity. Do not create a location page unless evidence supports distinct useful content and real service relevance.
- **Quarterly:** review mobile and desktop CWV from field data, then test representative service and project routes with PageSpeed Insights or Lighthouse.
- **Quarterly, optional:** run the same small, documented set of relevant questions across AI search products and record citations. Treat the results as an anecdotal sample, not a ranking report.
- **After approved deployment:** re-run the HTTP and initial-HTML checks, inspect key URLs in Search Console, and submit the canonical sitemap for recrawl.

## Crawler policy status

The current local `public/robots.txt` is:

```text
User-agent: *
Allow: /
Disallow: /api/
Sitemap: https://www.eaglebytes.in/sitemap.xml
```

Compared with tracked `HEAD`, the local file removes exactly `Disallow: /admin`, `Disallow: /account`, `Disallow: /login`, and `Disallow: /register`. The prior [SEO audit](./SEO_AUDIT.md) describes the removal as intended to let crawlers see the private pages' `noindex` directives, but no owner approval is recorded. Do not edit, restore, retain for release, or deploy this policy change without owner approval.

The current app routes and response headers mark those four pages `noindex,nofollow,noarchive`; blocking them in `robots.txt` can prevent crawlers from fetching the pages and seeing their `noindex` signals. This explains the previously documented rationale for the local deletion, but it does not establish owner approval or decide which policy should ship.

Historical production evidence conflicts: this report's 19 December route note says the live file had only `Disallow: /api/`, while the 18 December [SEO audit](./SEO_AUDIT.md) says production also blocked the four private routes. This task did not make a production request, so it cannot establish the exact current local-versus-production difference. Compare the owner-approved policy with a fresh live response only after approval. **Option B remains a proposal only** and no Google-Extended directive was added.

Document `Google-Extended` separately from Search crawling. Google documents this as a robots.txt product token used to control use of Google-crawled content for training future foundation models and for grounding in Google generative products **outside Search and other Search services**. It does not control inclusion or ranking in Google Search. Google Search AI features such as AI Overviews/AI Mode use a separate Search Console control. `Google-Extended` is not a separate crawler user-agent string. No `Google-Extended` directive was added to robots.txt. [Google-Extended documentation](https://developers.google.com/crawling/docs/google-extended) · [Google Search generative AI controls](https://support.google.com/webmasters/answer/16908024).

## Approval-gated deployment checklist

- [ ] Confirm official social URLs with the owner and inspect persisted Admin > Website settings; keep unconfirmed profiles out of schema and public links.
- [ ] Obtain explicit deployment approval. This task does not deploy, commit, push or publish GTM.
- [ ] After deployment, request `/contact` without following redirects; confirm HTTP 308 and `Location: /#start`, then follow it and verify the existing enquiry form is visible.
- [ ] Check the contact journey at desktop and mobile viewport sizes without submitting a real production enquiry; confirm email/phone links remain accurate.
- [ ] Confirm `/llms.txt` returns HTTP 200 as plain text with EagleBytes, the canonical `www` domain and verified public service/contact facts.
- [ ] Confirm `/sitemap.xml` is valid and canonical, excludes the redirecting `/contact` and does not list `/llms.txt`; resolve or exclude the existing local `robots.txt` diff and confirm the owner-approved live crawler policy remains unchanged.
- [ ] Recheck homepage, all 13 services, portfolio and available project routes for status, H1, title/description, canonical host, Organization/WebSite schema and a valid logo URL.
- [ ] Re-run the requested build, SEO regression and content validation commands, `git diff --check`, and the initial-HTML route check against the built site.
- [ ] Record results and blockers before making any visibility, ranking, performance or lead-generation claim.

## Access and implementation gaps

1. Provide Search Console access for the verified `www.eaglebytes.in` property.
2. Provide read-only Analytics access and confirm which consented events are received.
3. Decide whether lead-source attribution can be captured with an approved privacy notice and data-retention policy; it is not implemented by this report.
4. Establish who marks an enquiry as qualified and how that status is reconciled with organic landing-source data.
5. Confirm official social profile URLs and inspect the persisted website settings before release.
6. Retry PSI/CrUX after rate limiting clears; the last mobile and desktop PSI requests returned HTTP 429.
7. Approve deployment separately. No production change was made during this audit.

## Reference guidance

- [Search Console Performance report](https://support.google.com/webmasters/answer/7576553)
- [Search Console Page indexing report](https://support.google.com/webmasters/answer/7440203)
- [PageSpeed Insights](https://pagespeed.web.dev/)
- [Google Core Web Vitals](https://web.dev/articles/vitals)
- [Google guidance for generative AI features](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
- [Google Trends](https://trends.google.com/trends/)
