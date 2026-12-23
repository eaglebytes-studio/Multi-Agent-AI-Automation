# Isolated Sitemap Fix Report

> **Current status note (18 December 2026):** The earlier “production has not changed” note describes the time of that report. A fresh live check now finds 41 sitemap URLs, including all 10 projects, but all 31 emitted `<lastmod>` values are stale (`2018-10-20`). The current worktree omits unverified dates and the SEO suite passes; deployment remains pending approval. See [SEO_AUDIT.md](./SEO_AUDIT.md).

## Summary

The production mismatch is caused by the tracked static file `public/sitemap.xml`: it contains the original 21 static URLs and shadows the existing dynamic sitemap route. The dynamic handler, project eligibility checks, and Vercel rewrite already exist. The static file was already deleted in the worktree before this task; that deletion has been preserved.

No production deployment, Git staging, commit, push, merge, or Vercel configuration change was made.

## Git state and scope

- Repository: `C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app`
- Branch: `deploy/render-neon-r2`
- `HEAD`: `37f92491fc41f292733fe50d782d790c0b2d0952`
- Staged changes: none, both before and after this work.

The sitemap-related worktree diff is limited to:

1. `public/sitemap.xml` — already deleted before this task; deletion preserved to stop the static file shadowing the handler.
2. `server.js` — existing worktree changes contain the sitemap project-eligibility and dynamic URL logic; preserved.
3. `scripts/seo-smoke-test.js` — expanded sitemap assertions and fixture coverage.

This report is the only additional file created for the task. Existing unrelated modified and untracked files remain in the worktree; they were not edited, staged, or removed.

## Root cause and routing

`HEAD` contains `public/sitemap.xml` with 21 static `<loc>` entries. Vercel can serve that public asset before the rewrite is used, so requests never reach the dynamic Node handler.

The existing dynamic route in `server.js`:

- Builds static URLs from the existing eight core paths and 13 service pages.
- Adds demo URLs from `app/demo/content/*.json`.
- Queries only projects where `published=1`, then validates the slug, title, and meaningful content before including a path.
- Deduplicates paths, XML-escapes locations, emits HTTPS URLs using the configured canonical host, and omits project `lastmod`.
- Returns `application/xml; charset=utf-8`.

The unchanged `vercel.json` rewrite sends `/sitemap.xml` to `/api/server?__path=/sitemap.xml`; `api/server.js` validates that forwarded path and calls the existing `server.js` handler. No duplicate handler or rewrite was added.

## Expected sitemap inventory

| URL group | Count | Source |
|---|---:|---|
| Existing static pages | 21 | 8 core routes plus 13 service routes |
| Demo pages | 10 | JSON files in `app/demo/content/` |
| Published project pages | 10 | 9 published-project fallback fixtures plus the existing Velluto project |
| **Expected production total** | **41** | Unique canonical URLs |

The smoke-test database also contains its existing synthetic `seo-smoke` project, and the isolated test server adds a temporary `lazy-media-smoke` demo. Those are test-only fixtures; they are not part of the production inventory. The tests separately verify the 10 production project fixtures and the full set of eligible rows in the test database.

The existing 21 static paths checked by the test are `/`, `/about`, `/services`, `/solutions`, `/portfolio`, `/pricing`, `/privacy-policy`, `/terms-of-service`, and the 13 service routes derived from `service-pages.json`.

The 10 demo slugs are `clove`, `kolibri-studio`, `natural-coffee`, `pardus-studio`, `premium-coffee`, `ravioli-specials`, `tavola`, `trimurti-dham`, `velluto`, and `zahrya-kunafa`.

The 10 production project slugs represented by the checked-in fallback fixtures plus the Velluto project are `trimurti-dham`, `tavola`, `ravioli-specials`, `clove`, `premium-coffee`, `natural-coffee`, `zahrya-kunafa`, `pardus-studio`, `kolibri-studio`, and `velluto-soft-serve`.

## Changes and behavior

- Before correction: the static sitemap contains 21 URLs and no dynamic demo or project URLs.
- In the current worktree: the static sitemap file is absent, allowing the existing Vercel rewrite and Node handler to serve the dynamic sitemap.
- The eligibility logic uses only published rows and rejects invalid slugs or projects without a valid title and meaningful summary/description. Project URLs are deduplicated and do not receive unreliable `lastmod` values.
- Production has **not** changed. The removal must be included in an approved deployment for the dynamic handler to take effect.

## Validation results

- `npm run test:seo` — passed. Verifies the sitemap XML structure and content type, uniqueness, HTTPS canonical host, all 21 static URLs, all 10 production demo URLs, published project fixture inclusion, exclusion of draft/invalid/incomplete rows, canonical project pages, project page HTTP responses, absence of the static sitemap, and the existing Vercel rewrite.
- `npm run build` — passed. Next.js production build and static generation completed.
- `node --check scripts/seo-smoke-test.js` — passed.
- `git diff --check` — passed.
- Production HTTP verification — not run as part of this local-only correction; do not infer deployment status from these checks.

The Node runtime emits its existing experimental SQLite warning during the SEO test; it does not fail the test.

## Remaining risks

- Production will continue serving the old 21-URL static sitemap until an approved deployment includes the deletion and existing dynamic handler changes.
- The full 41-URL count depends on the production API exposing the expected 10 published projects and on Vercel deploying the correct application root and branch.
- The local smoke test uses fixtures and mocks; it does not establish that production has been updated.

## Rollback

If a deployed correction must be rolled back, redeploy the preceding Vercel deployment or revert the approved fix commit and redeploy. Restoring `public/sitemap.xml` will restore the old static 21-URL response and reintroduce the mismatch. Do not restore or overwrite files in the current dirty worktree without first preserving its existing changes.

## Post-deployment PowerShell verification

Run from the repository root after deployment. The final success message is emitted only after all assertions pass.

```powershell
$ErrorActionPreference = 'Stop'
$base = 'https://www.eaglebytes.in'

function Assert-Condition([bool]$condition, [string]$message) {
  if (-not $condition) { throw $message }
}

$sitemapResponse = Invoke-WebRequest -Uri "$base/sitemap.xml" -UseBasicParsing
Assert-Condition ($sitemapResponse.StatusCode -eq 200) 'sitemap.xml must return HTTP 200'
Assert-Condition ($sitemapResponse.Headers['Content-Type'] -match 'application/xml') 'sitemap must use application/xml'
[xml]$sitemapXml = $sitemapResponse.Content
$ns = New-Object System.Xml.XmlNamespaceManager($sitemapXml.NameTable)
$ns.AddNamespace('sm', 'http://www.sitemaps.org/schemas/sitemap/0.9')
$urlNodes = @($sitemapXml.SelectNodes('/sm:urlset/sm:url', $ns))
$locations = @($urlNodes | ForEach-Object { $_.SelectSingleNode('sm:loc', $ns).InnerText })
Assert-Condition ($locations.Count -eq 41) "expected 41 sitemap URLs; got $($locations.Count)"
Assert-Condition (@($locations | Sort-Object -Unique).Count -eq $locations.Count) 'sitemap URLs must be unique'
Assert-Condition (@($locations | Where-Object { $_ -notmatch '^https://www\.eaglebytes\.in/' }).Count -eq 0) 'all sitemap URLs must use the canonical HTTPS host'

$serviceData = Get-Content '.\service-pages.json' -Raw | ConvertFrom-Json
$staticPaths = @(
  '/', '/about', '/services', '/solutions', '/portfolio', '/pricing',
  '/privacy-policy', '/terms-of-service'
) + @($serviceData.pages | ForEach-Object { "/services/$($_.slug)" })
$expectedStaticUrls = @($staticPaths | ForEach-Object {
  if ($_ -eq '/') { "$base/" } else { "$base$_" }
})
Assert-Condition ($expectedStaticUrls.Count -eq 21) 'local static URL inventory must contain 21 routes'
foreach ($url in $expectedStaticUrls) {
  Assert-Condition ($locations -contains $url) "missing existing static URL: $url"
}

$demoFiles = @(Get-ChildItem '.\app\demo\content' -Filter '*.json' -File)
Assert-Condition ($demoFiles.Count -eq 10) "expected 10 demo content files; got $($demoFiles.Count)"
$expectedDemoUrls = @($demoFiles | ForEach-Object {
  "$base/demo/$([System.IO.Path]::GetFileNameWithoutExtension($_.Name))"
})
foreach ($url in $expectedDemoUrls) {
  Assert-Condition ($locations -contains $url) "missing demo URL: $url"
}

$projectResponse = Invoke-RestMethod -Uri "$base/api/projects"
$projects = @($projectResponse.projects)
$expectedProjectUrls = @($projects | ForEach-Object { "$base/project/$($_.slug)" } | Sort-Object -Unique)
$actualProjectUrls = @($locations | Where-Object { $_ -like "$base/project/*" } | Sort-Object -Unique)
Assert-Condition ($projects.Count -eq 10) "expected 10 published API projects; got $($projects.Count)"
Assert-Condition ($expectedProjectUrls.Count -eq 10) 'published projects must have 10 unique canonical URLs'
Assert-Condition ($actualProjectUrls.Count -eq 10) "expected 10 project sitemap URLs; got $($actualProjectUrls.Count)"
foreach ($url in $expectedProjectUrls) {
  Assert-Condition ($actualProjectUrls -contains $url) "published project missing from sitemap: $url"
  $page = Invoke-WebRequest -Uri $url -UseBasicParsing
  Assert-Condition ($page.StatusCode -eq 200) "project page must return HTTP 200: $url"
  $escapedUrl = [regex]::Escape($url)
  Assert-Condition ($page.Content -match "<link rel=`"canonical`" href=`"$escapedUrl`">") "project page canonical mismatch: $url"
  Assert-Condition ($page.Content -match '<h1(?:\s|>)') "project page initial HTML is missing an H1: $url"
}

$robotsResponse = Invoke-WebRequest -Uri "$base/robots.txt" -UseBasicParsing
Assert-Condition ($robotsResponse.StatusCode -eq 200) 'robots.txt must return HTTP 200'
Assert-Condition (-not (Test-Path '.\public\sitemap.xml')) 'a static sitemap must not shadow the dynamic endpoint'
$vercelConfig = Get-Content '.\vercel.json' -Raw | ConvertFrom-Json
$sitemapRewrite = @($vercelConfig.rewrites | Where-Object { $_.source -eq '/sitemap.xml' })
Assert-Condition ($sitemapRewrite.Count -eq 1) 'Vercel must have exactly one sitemap rewrite'
Assert-Condition ($sitemapRewrite[0].destination -eq '/api/server?__path=/sitemap.xml') 'sitemap rewrite must target the existing Node endpoint'

Write-Output 'All production sitemap, project page, robots, and routing assertions passed.'
```
