# EagleBytes Final Release Manifest

**Date:** 2026-12-20
**Status:** PROPOSED — not staged or approved for deployment

## Required code/configuration scope

- `server.js`: database initialization readiness fix and pending-state handling.
- `server.js`: failed-state admin route protection and safe 503 behavior.
- `scripts/seo-smoke-test.js`: temp fixture copy of `gtm-config.js`.
- `gtm-config.js`, project API origin helper and call-site/bundle hunks: if included in the exact approved candidate.
- `vercel.json`: helper include and existing routing only if reviewed.
- Preview environment variables: owner-configured privately.

## Exact current source changes proposed for review

- `server.js`: database initialization readiness and pending/failed-state handling.
- `scripts/seo-smoke-test.js`: copy `gtm-config.js` into temp smoke fixture.
- `scripts/start-next.js`: clear Vercel runtime signals from local child processes.
- `vercel.json`: 238-character `includeFiles` pattern.
- Existing GTM/project isolation work in `gtm-config.js`, `project-api-origin.js`, related call sites and tests remains uncommitted and requires exact hunk approval.
- `public/robots.txt` is excluded.

No exact staging/commit has been approved. This is proposed review scope, not a deployable staged candidate.

## Test scope

- Preview isolation test.
- SEO content and service-page validators.
- SEO smoke and HTML smoke.
- Production build.
- Syntax/diff checks.
- Deployed Preview smoke tests after infrastructure gates.

## Exclusions

- `public/robots.txt`.
- Broad 59-file committed delta.
- Unrelated redesign/content/demo/report changes.
- Secrets, credentials and connection strings.
- Whole mixed files when hunk-selected inclusion is possible.

## Deployment

No staging, commit, push or deployment is performed. An exact hunk-selected candidate and target branch/commit remain owner-review items.
