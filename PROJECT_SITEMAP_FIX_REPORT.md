# Project Sitemap Fix Report

> **Current status note (18 December 2026):** The earlier 21-URL production snapshot is superseded. The live sitemap now returns 41 URLs, including all 10 project routes. It still emits 31 `<lastmod>` values of `2018-10-20`; the current worktree removes file-mtime dates from generated sitemap entries and the SEO suite passes. Deployment remains pending approval. See [SEO_AUDIT.md](./SEO_AUDIT.md).

## Root cause

The checked-in `public/sitemap.xml` was served directly by Vercel and shadowed the existing `/sitemap.xml` rewrite to the Node endpoint. The live response matched that static file and contained 21 URLs, but no project detail URLs.

## Changes made

- Removed `public/sitemap.xml` so Vercel can route `/sitemap.xml` to the existing Node handler.
- Updated the Node sitemap query to read published project slugs and page content directly from the database, without calling `/api/projects`.
- Only added projects with a route-safe slug, a non-empty title, and at least 40 characters of combined summary and description. Existing `published=1` filtering remains in place.
- Deduplicated URL paths, retained absolute HTTPS canonical URLs, and omitted project `<lastmod>` values because the project data has no reliable modification timestamp.
- Extended `scripts/seo-smoke-test.js` to cover sitemap routing, retained static URLs, eligible and excluded projects, canonical HTTPS URLs, uniqueness, project route availability, and missing project modification dates.

Changed files: `server.js`, `scripts/seo-smoke-test.js`, and deletion of `public/sitemap.xml`.

## Project URLs discovered

The live `/api/projects` endpoint returned 10 published projects. Each detail URL returned HTTP 200 and contained its matching canonical URL and an H1 in the initial HTML:

- https://www.eaglebytes.in/project/velluto-soft-serve
- https://www.eaglebytes.in/project/kolibri-studio
- https://www.eaglebytes.in/project/pardus-studio
- https://www.eaglebytes.in/project/zahrya-kunafa
- https://www.eaglebytes.in/project/natural-coffee
- https://www.eaglebytes.in/project/premium-coffee
- https://www.eaglebytes.in/project/clove
- https://www.eaglebytes.in/project/ravioli-specials
- https://www.eaglebytes.in/project/tavola
- https://www.eaglebytes.in/project/trimurti-dham

Eligible live project count: **10 of 10**.

## Sitemap counts

- Before the fix, the live static sitemap had **21 URLs** and **0 project URLs**.
- The integration fixture generated and XML-parsed a dynamic sitemap with **43 unique URLs**, including **11 eligible test projects**. Its test-only additions account for the difference from production content.
- With the current content, the expected deployed sitemap is **41 URLs**: 21 existing static pages, 10 existing demo pages, and 10 eligible projects. This is an estimate until deployment; production was not changed or rechecked with the new implementation.

## Validation

- `npm run test:seo` - passed.
- Generated fixture sitemap - parsed successfully with the .NET XML parser; all 43 locations were unique and all used the canonical HTTPS host.
- Smoke tests verified existing static URLs remain, each fixture project URL responds with HTTP 200 and its canonical URL, and draft, malformed-slug, empty-content, and short-content projects are excluded.
- The smoke tests also verified the XML content type, `/robots.txt`, and existing route behavior.
- `npm run build` - passed.
- `git diff --check` - passed.

## Exclusions

The fixture explicitly excluded an unpublished draft, an invalid slug, an empty-content project, and a project with insufficient content. No live published projects were excluded. No reliable project update dates were available, so project `<lastmod>` tags are intentionally absent.

## Remaining manual steps

No deployment was made. After approval and deployment, verify that the live `/sitemap.xml` is served by the Node endpoint, parses as XML, contains the 10 project URLs and expected total count, and that each listed project URL remains publicly accessible. Then use Google Search Console URL Inspection or submit the sitemap to request recrawling.
