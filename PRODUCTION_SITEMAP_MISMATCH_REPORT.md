# Production Sitemap Mismatch Investigation

> **Current status note (18 December 2026):** This 8 December investigation is a historical snapshot. A fresh live check found 41 sitemap URLs, including all 10 project routes; all 41 return HTTP 200 with unique titles and canonical links. The 31 remaining `<lastmod>` values are all `2018-10-20`. Current worktree changes remove those unverified dates and are not deployed. See [SEO_AUDIT.md](./SEO_AUDIT.md).

**Website:** https://www.eaglebytes.in
**Investigation date:** 2026-12-08 (IST)
**Scope:** Read-only investigation. No application source, deployment, Vercel setting, environment variable, or database was changed. This report is the only file created.

## 1. Production findings

Fresh production checks returned:

| Check | Result |
|---|---:|
| `GET /sitemap.xml` | HTTP 200 |
| Sitemap content type | `application/xml` |
| XML parse | Valid |
| URLs | 21 unique |
| Project URLs | 0 |
| `GET /api/projects` | HTTP 200, 10 projects |
| Project detail pages | 10/10 HTTP 200 |
| Project canonical URLs | 10/10 match their clean project URLs |
| Project H1 in initial HTML | 10/10 |
| `GET /robots.txt` | HTTP 200 |

The production sitemap URL set exactly matches the 21 `<loc>` URLs in `HEAD:public/sitemap.xml`: 21 matches, no missing entries, no extra entries. The response headers were `Cache-Control: public, max-age=0, must-revalidate`, `Age: 17721`, and `x-vercel-cache: HIT`.

All 10 current API projects pass the candidate sitemap eligibility checks in the working tree: valid slug, non-empty title, and at least 40 characters of summary/description content.

## 2. Local findings

Repository: `C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app`

- Branch: `deploy/render-neon-r2`
- `HEAD`: `37f92491fc41f292733fe50d782d790c0b2d0952`
- `origin/main`: `37f9249` (same commit)
- `origin/deploy/render-neon-r2`: `b93d905`; the local branch is four commits ahead.
- The worktree is dirty with unrelated website/SEO changes as well as sitemap changes. It must not be deployed wholesale.
- `public/sitemap.xml` is absent from the working tree but still present in `HEAD`.
- `server.js` has uncommitted sitemap eligibility changes; `HEAD` still uses the older slug-only project query.
- No local sitemap endpoint was reachable on ports 3001, 3031, or 3200 during this check. I did not start a build or server, so there is no verified local HTTP sitemap response.

The Vercel CLI confirms the linked project is `eaglebytes`, Root Directory `.`, Framework Preset `Next.js`, and build command `npm run build` / `next build`. The production alias currently points to READY deployment `dpl_DXfMPQGzG372HSR6J7yfqbEJ322t` (`eaglebytes-l4f1a689e-aarovia1.vercel.app`). Earlier deployment metadata inspected in this investigation identifies the production source as branch `deploy/render-neon-r2`, commit `37f9249`.

The CLI project inspection did not expose the configured production Git branch setting. I did not change or attempt to change that setting.

### URL inventory and expected count

The exact current 21-entry static inventory is:

```text
https://www.eaglebytes.in/
https://www.eaglebytes.in/about
https://www.eaglebytes.in/services
https://www.eaglebytes.in/services/website-design-development
https://www.eaglebytes.in/services/custom-software-development
https://www.eaglebytes.in/services/crm-development
https://www.eaglebytes.in/services/healthcare-software-development
https://www.eaglebytes.in/services/hospital-management-software
https://www.eaglebytes.in/services/restaurant-crm-development
https://www.eaglebytes.in/services/real-estate-crm-development
https://www.eaglebytes.in/services/ecommerce-development
https://www.eaglebytes.in/services/ai-automation
https://www.eaglebytes.in/services/digital-marketing
https://www.eaglebytes.in/services/seo-services
https://www.eaglebytes.in/services/mobile-app-development
https://www.eaglebytes.in/services/cinematic-3d-web-design
https://www.eaglebytes.in/solutions
https://www.eaglebytes.in/portfolio
https://www.eaglebytes.in/pricing
https://www.eaglebytes.in/privacy-policy
https://www.eaglebytes.in/terms-of-service
```

In the current source, 21 means 8 core routes plus 13 service-detail routes. The dynamic Node handler additionally adds 10 demo routes from `app/demo/content/*.json` and published project routes. With the 10 current eligible projects, the expected total is **21 + 10 demos + 10 projects = 41**. The 10 demo slugs are `clove`, `kolibri-studio`, `natural-coffee`, `pardus-studio`, `premium-coffee`, `ravioli-specials`, `tavola`, `trimurti-dham`, `velluto`, and `zahrya-kunafa`. There is no separate additional set of 10 service/core URLs to add; that would double-count routes already in the 21-entry inventory.

## 3. Complete route-resolution flow

1. Vercel receives `/sitemap.xml`.
2. The deployed commit contains `public/sitemap.xml` (21 `<loc>` entries); the production URL set matches it exactly. It is present in `HEAD` but deleted only in the working tree.
3. `vercel.json` lines 10–17 configures the rewrite; line 13 maps `/sitemap.xml` to `/api/server?__path=/sitemap.xml`.
4. If that rewrite reaches the function, `api/server.js` lines 5–20 allow `/sitemap.xml`; lines 33–41 validate `__path`, restore the path on `req.url`, and invoke `vercelHandler` from `server.js`.
5. `server.js` lines 410–422 define the 21 core/service URLs. Lines 659–674 handle the sitemap, append demo and published project paths, deduplicate them, and emit absolute URLs using `SITE_URL` (line 13). The current working-tree version validates project slug/title/content at lines 425–435.
6. `/robots.txt` is handled by the same Node server at `server.js` lines 657–658 when routed to the function. `public/robots.txt` also exists and continues to return HTTP 200.

Next.js uses the **App Router**: `app/[[...slug]]/page.jsx` renders the site-page/service routes and defines static params (lines 37–65); `app/project/[slug]/page.jsx` renders project details and metadata. No `app/sitemap.xml/route.*`, `app/robots.txt/route.*`, or Pages Router sitemap handler was found.

On Vercel, `next.config.js` lines 18–29 explicitly returns no Next.js rewrites when `VERCEL === '1'`; its `beforeFiles` backend rewrites are for non-Vercel local development. The production `/sitemap.xml` rewrite is therefore the one in `vercel.json`, not a Next.js rewrite.

Legacy `.html` handling is separate: `vercel.json` line 3 has `cleanUrls: true`; the App Router catch-all issues a permanent redirect for `.html` paths at `app/[[...slug]]/page.jsx` lines 108–119, and the Node server returns a 308 at `server.js` line 688. The sitemap correction does not require changing these routes.

## 4. Exact root cause and evidence

**Root cause:** the production deployment still includes the static `public/sitemap.xml`. The request is being served as the static 21-URL sitemap instead of reaching the dynamic Node sitemap handler. The intended removal of the static file and the stricter sitemap query are uncommitted local changes, not part of the production commit.

Evidence:

- `HEAD:public/sitemap.xml` exists and contains 21 URLs. The production URL set compares exactly equal to that file. The file is deleted only in the local working tree.
- Production returns no project URLs even though the API returns 10 published projects.
- The committed `HEAD:server.js` dynamic handler includes 10 demo entries before querying projects. Thus, if the committed Node handler served this request, the response would not be the observed 21-entry static-only URL set.
- The production response uses `max-age=0, must-revalidate` and was returned as `x-vercel-cache: HIT`; the working-tree Node handler sets `Cache-Control: public, max-age=3600`. This is consistent with the static response and unlike the configured dynamic handler response.
- The rewrite destination is present in `vercel.json` line 13, and `/sitemap.xml` is explicitly allowed and forwarded by `api/server.js` lines 18 and 33–41. The rewrite target is not a missing or misspelled endpoint.
- There is no sitemap-generation command in `package.json`; the build is `next build`. The outdated sitemap is a checked-in public asset, not a generated sitemap that was regenerated incorrectly.
- Vercel's project root is `.` and the project is recognized as Next.js. The root contains `package.json`, `vercel.json`, `api/server.js`, and the `app` directory. There is no evidence of an incorrect project root.
- The current deployment is READY and its inspected source commit is `37f9249`, which is also the local `HEAD`. That commit still tracks the static sitemap and old server query. The Vercel project inspector did not expose the configured production branch itself; that setting remains unverified.

The edge reports a cache HIT, so a cached representation may briefly remain observable around a deployment. However, the production body matches the currently deployed commit's static asset, so cache staleness alone does not explain the mismatch.

## 5. Minimum safe correction

After explicit approval:

1. Prepare a clean, isolated change containing only the sitemap-related changes. Do not deploy the current dirty worktree.
2. Remove `public/sitemap.xml` from the deployed build so the request can reach the existing Vercel rewrite.
3. Keep the existing `vercel.json` rewrite and `api/server.js` forwarding/allowlist unchanged.
4. Include the `server.js` eligibility guard so only published records with valid slugs, titles, and meaningful content are added. Keep HTTPS canonical construction, XML escaping, and path deduplication.
5. Keep `lastmod` only for static/demo source files with a reliable modification time; do not add a project `lastmod` without a reliable project timestamp.
6. Keep the focused SEO regression test in `scripts/seo-smoke-test.js`.
7. Preserve the existing 21 static URLs, all clean routes, legacy redirects, APIs, and robots behavior.

The working tree already contains parts of this correction, but they are not committed. Do not commit or deploy them until approval and do not include unrelated dirty changes.

### Files required for an approved focused change

- `public/sitemap.xml` — remove from the deployed tree (already deleted only in the working tree).
- `server.js` — include the working-tree project eligibility validation (already modified only in the working tree).
- `scripts/seo-smoke-test.js` — retain/update the sitemap regression assertions.

No change is currently indicated for `vercel.json`, `api/server.js`, Next.js page routes, environment variables, Vercel settings, or database data.

## 6. Risks and rollback plan

**Risks**

- The current worktree contains many unrelated modified and untracked files. Deploying it as-is could include unrelated UI, SEO, or content changes.
- The production CDN has returned a cache HIT for the static sitemap; verify the new deployment URL and production alias after rollout rather than relying only on a local test.
- On database errors, the current server handler logs the failure and may reuse last-known project paths. That existing fallback can temporarily retain a previously published path; this investigation did not change it.
- The configured production Git branch could not be independently confirmed through the read-only project inspection, although the inspected deployment source was recorded as `deploy/render-neon-r2` at `37f9249`.

**Rollback**

If the approved sitemap-only deployment causes problems, promote/restore the previous READY production deployment `dpl_DXfMPQGzG372HSR6J7yfqbEJ322t` through Vercel's deployment controls. This restores the previous behavior, including the 21-URL sitemap. No database or environment rollback is needed. After rollback, verify the site, APIs, project routes, and `robots.txt`; record that the sitemap is back to the known 21-URL state.

## 7. Post-deployment validation commands

Run this in PowerShell after an approved deployment. It accumulates failures, attempts all independent checks, throws if any assertion fails, and prints the success message only after every check passes. The exact expected route inventory is embedded so the check does not silently accept a changed static URL list.

```powershell
$ErrorActionPreference = 'Stop'
$base = 'https://www.eaglebytes.in'
$script:failures = New-Object 'System.Collections.Generic.List[string]'

function Assert-Check {
  param([bool]$Condition, [string]$Message)
  if (-not $Condition) { [void]$script:failures.Add($Message) }
}

function Get-CheckedResponse {
  param([string]$Uri, [string]$Label)
  try {
    return Invoke-WebRequest -UseBasicParsing -Uri $Uri -TimeoutSec 30
  } catch {
    [void]$script:failures.Add("$Label request failed: $($_.Exception.Message)")
    return $null
  }
}

$staticUrls = @(
  "$base/",
  "$base/about",
  "$base/services",
  "$base/services/website-design-development",
  "$base/services/custom-software-development",
  "$base/services/crm-development",
  "$base/services/healthcare-software-development",
  "$base/services/hospital-management-software",
  "$base/services/restaurant-crm-development",
  "$base/services/real-estate-crm-development",
  "$base/services/ecommerce-development",
  "$base/services/ai-automation",
  "$base/services/digital-marketing",
  "$base/services/seo-services",
  "$base/services/mobile-app-development",
  "$base/services/cinematic-3d-web-design",
  "$base/solutions",
  "$base/portfolio",
  "$base/pricing",
  "$base/privacy-policy",
  "$base/terms-of-service"
)
$demoSlugs = @(
  'clove', 'kolibri-studio', 'natural-coffee', 'pardus-studio',
  'premium-coffee', 'ravioli-specials', 'tavola', 'trimurti-dham',
  'velluto', 'zahrya-kunafa'
)
$demoUrls = @($demoSlugs | ForEach-Object { "$base/demo/$_" })

$sitemapResponse = Get-CheckedResponse "$base/sitemap.xml" 'Sitemap'
$locs = @()
$xmlValid = $false
if ($sitemapResponse) {
  Assert-Check ($sitemapResponse.StatusCode -eq 200) 'Sitemap must return HTTP 200'
  Assert-Check ($sitemapResponse.Headers['Content-Type'] -match '^application/xml(?:;|$)') 'Sitemap content type must be application/xml'
  try {
    $sitemapXml = New-Object System.Xml.XmlDocument
    $sitemapXml.LoadXml($sitemapResponse.Content)
    $locs = @($sitemapXml.SelectNodes("//*[local-name()='url']/*[local-name()='loc']") | ForEach-Object { $_.InnerText.Trim() })
    $xmlValid = $true
  } catch {
    [void]$script:failures.Add("Sitemap XML parse failed: $($_.Exception.Message)")
  }
}
Assert-Check $xmlValid 'Sitemap must be valid XML'
Assert-Check ($locs.Count -eq 41) "Sitemap must contain exactly 41 URLs; got $($locs.Count)"
Assert-Check (@($locs | Select-Object -Unique).Count -eq $locs.Count) 'Sitemap URLs must be unique'
Assert-Check (@($locs | Where-Object { $_ -notmatch '^https://www\.eaglebytes\.in(?:/|$)' }).Count -eq 0) 'All sitemap URLs must use canonical HTTPS www.eaglebytes.in'

foreach ($url in $staticUrls) {
  Assert-Check ($locs -contains $url) "Existing static URL missing: $url"
}
foreach ($url in $demoUrls) {
  Assert-Check ($locs -contains $url) "Dynamic demo URL missing: $url"
}

$apiResponse = Get-CheckedResponse "$base/api/projects" 'Projects API'
$projects = @()
if ($apiResponse) {
  Assert-Check ($apiResponse.StatusCode -eq 200) 'Projects API must return HTTP 200'
  try {
    $api = $apiResponse.Content | ConvertFrom-Json
    $projects = @($api.projects)
  } catch {
    [void]$script:failures.Add("Projects API JSON parse failed: $($_.Exception.Message)")
  }
}
Assert-Check ($projects.Count -eq 10) "Projects API must return 10 published projects; got $($projects.Count)"
$projectSlugs = @($projects | ForEach-Object { [string]$_.slug })
Assert-Check (@($projectSlugs | Select-Object -Unique).Count -eq $projectSlugs.Count) 'Projects API slugs must be unique'

$projectUrls = @()
foreach ($project in $projects) {
  $slug = [string]$project.slug
  if ($slug -notmatch '^[\w-]+$') {
    [void]$script:failures.Add("Invalid project slug returned by API: $slug")
    continue
  }

  $url = "$base/project/$slug"
  $projectUrls += $url
  Assert-Check ($locs -contains $url) "Published project URL missing from sitemap: $url"

  $page = Get-CheckedResponse $url "Project $slug"
  if ($page) {
    Assert-Check ($page.StatusCode -eq 200) "Project page must return HTTP 200: $url"
    $canonical = $null
    foreach ($tag in [regex]::Matches($page.Content, '<link\b[^>]*>', 'IgnoreCase')) {
      $rel = [regex]::Match($tag.Value, 'rel=["'']([^"'']+)["'']', 'IgnoreCase')
      $href = [regex]::Match($tag.Value, 'href=["'']([^"'']+)["'']', 'IgnoreCase')
      if ($rel.Success -and $href.Success -and $rel.Groups[1].Value -eq 'canonical') {
        $canonical = $href.Groups[1].Value
      }
    }
    Assert-Check ($canonical -eq $url) "Project canonical mismatch: $url (got '$canonical')"
    Assert-Check ([regex]::IsMatch($page.Content, '<h1\b', 'IgnoreCase')) "Project initial HTML must contain an H1: $url"
  }
}

Assert-Check (@($projectUrls | Select-Object -Unique).Count -eq 10) 'Exactly 10 unique project URLs must be checked'
$expectedUrls = @($staticUrls + $demoUrls + $projectUrls | Select-Object -Unique)
$missingUrls = @($expectedUrls | Where-Object { $_ -notin $locs })
$unexpectedUrls = @($locs | Where-Object { $_ -notin $expectedUrls })
Assert-Check ($missingUrls.Count -eq 0) "Expected sitemap URLs missing: $($missingUrls -join ', ')"
Assert-Check ($unexpectedUrls.Count -eq 0) "Unexpected sitemap URLs: $($unexpectedUrls -join ', ')"
Assert-Check (($locs -contains $projectUrls[0]) -and ($locs -contains $demoUrls[0])) 'Sitemap must contain dynamic project and demo entries, not only the old static file'

$robotsResponse = Get-CheckedResponse "$base/robots.txt" 'robots.txt'
if ($robotsResponse) {
  Assert-Check ($robotsResponse.StatusCode -eq 200) 'robots.txt must return HTTP 200'
}

if ($script:failures.Count -gt 0) {
  $script:failures | ForEach-Object { Write-Error $_ -ErrorAction Continue }
  throw "Production SEO verification failed with $($script:failures.Count) failure(s)"
}

Write-Output 'PASS: sitemap, static inventory, projects, project HTML/canonicals, dynamic entries, and robots.txt verified.'
```

No production changes, deployment, Google Search Console submission, or source-code changes were performed during this investigation. Wait for explicit approval before preparing or deploying the correction.
