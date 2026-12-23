# EagleBytes Vercel includeFiles Fix Report

**Date:** 2026-12-20
**Status:** CONFIGURATION FIXED; DEPLOYMENT BLOCKED

## Change

`vercel.json` `functions.api/server.js.includeFiles` was changed from the 270-character flat pattern to:

```text
{server.js,gtm-config.js,service-pages.json,published-projects-fallback.json,content/site-pages.json,app/demo/content/*.json,scripts/generate-service-pages.js,public/robots.txt,public/llms.txt,public/media/**,public/demo/media-posters/**}
```

This pattern is 238 characters and remains under Vercel's 256-character limit. It preserves:

- `server.js`
- `gtm-config.js`
- service and fallback project data
- site page and demo content
- service-page generator
- `public/robots.txt`
- `public/llms.txt`
- optimized media assets
- demo media-poster assets

## Validation

- JSON parsing: PASSED.
- `includeFiles` byte length: 238; limit 256.
- `npm run test:preview-isolation`: PASSED.
- `npm run validate:seo-content`: PASSED.
- `npm run validate:service-pages`: PASSED.
- `npm run test:seo`: PASSED.
- `npm run build`: PASSED through Next.js.
- `git diff --check`: PASSED.
- `vercel build --yes`: CLI passed project/config retrieval and Next.js build/serverless-function packaging, then failed on Windows with `EPERM` creating symlinks for `[[...slug]].func`; this is an environment/platform build-output permission issue, not an `includeFiles` length/configuration rejection.
- Windows investigation: ordinary non-elevated symlink creation is blocked (`Administrator privilege required`). Developer Mode registry key was not found/present in this session. WSL2 Ubuntu/Docker Desktop distributions are available and WSL symlink creation in the mounted project succeeded.
- Native Windows Vercel build remains blocked in this session; WSL toolchain integration was not sufficient to run the Windows-installed Node/Vercel CLI cleanly from WSL. A Linux-native Node/Vercel toolchain or approved elevated Windows environment is required for a conclusive alternative build.

## HTML smoke

`npm run test:seo:html` requires `SEO_BASE_URL` and a running app. The earlier 404 was caused by running a build produced under Vercel runtime signals, which compiled Next rewrites as Vercel/Preview behavior. After a normal local rebuild with Vercel signals cleared and the local start launcher, Next `/sitemap.xml` returned 200 and the HTML smoke test passed for 31 routes. This is local setup evidence, not deployed behavior.

## Deployment

A Preview deployment was performed by the owner and verified as Ready:

`https://eaglebytes-bbarwnzad-aarovia1.vercel.app`

Deployment ID: `dpl_7DMUwzhwqN9DR1bFk9hixWjdLtA3`

Deployment target: Preview.

Application smoke findings:

- Homepage/about/static public pages rendered.
- `/llms.txt` and `/robots.txt` served.
- `/contact` redirected to `/#start`.
- `/sitemap.xml` and project detail route returned 500.
- Homepage/project/API requests reported failures.

This deployment success proves build/deployment readiness only, not database/storage/GTM/application isolation or full functionality.

External blockers remain:

- Private Preview environment variables and Preview resource credentials.
- Preview storage URL/CORS verification.
- GTM Preview isolation verification.
- Exact approved candidate/target branch.
- Private Preview environment variables.

The linked-project non-production command remains:

```powershell
cd /d C:\Users\Aditya\Downloads\eaglebytes-app\eaglebytes-app
vercel
```

Do not use `vercel --prod`.
