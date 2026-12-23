# EagleBytes Authenticated Preview Verification Report

**Audit date:** 2026-12-19

**Audit mode:** Read-only GitHub and Vercel metadata inspection

**Overall Preview readiness:** **BLOCKED**

## 1. Executive summary

GitHub and Vercel project identity, branch mapping, and deployment metadata were visible in the authenticated browser. Vercel identifies `main` as the Production Branch and automatically creates deployments from pushes to the linked GitHub repository. The current local branch is `deploy/render-neon-r2`, which exists remotely; a push of this non-production branch is expected to create a Preview deployment, not a Production deployment.

Vercel lists a Ready Preview deployment and a Ready Production deployment. This does **not** establish that the Preview database, storage, CORS, or application initialization are safe. The current Project environment-variable view has no Preview or Development entries. It shows ten Production entries; `DATABASE_URL` was not present in the current view, despite the earlier local readiness report recording it as Production-only. Treat `DATABASE_URL` as missing until the owner reconciles this discrepancy.

No database or storage connections, uploads, downloads, initialization, deployments, promotions, pushes, or commits were performed. Secret values were not opened, retrieved, or displayed. Only the requested new report was created.

## 2. GitHub repository verification

**Status: VERIFIED FROM METADATA ONLY**

- Repository: [`eaglebytes-studio/eaglebytes`](https://github.com/eaglebytes-studio/eaglebytes)
- Default branch: `main`
- Latest visible `main` commit: `8fd7398c7e275c675bf310e75d43603e172e611f` — “Update SEO reports with production verification” (PR #4).
- The remote `deploy/render-neon-r2` branch exists. Its latest visible commit is `b93d905137a96415126dc638a366a35881c1ff89` — “Publish remaining site updates”.
- The current local branch is `deploy/render-neon-r2`; local HEAD is `8b20451` (“Prepare EagleBytes Vercel release candidate”), five commits ahead and zero behind its configured remote.
- Visible remote branches: `main`, `measurement/seo-ga4-setup`, `docs/post-deployment-seo-report`, `release/seo-production-20261218`, `feat/advanced-seo`, `fix/project-page-h1`, `fix/dynamic-project-sitemap`, `vercel-preview/scrolling-projects`, and `deploy/render-neon-r2`.
- The GitHub Actions page displayed its setup/onboarding page rather than repository workflow runs. The local checkout has no `.github` directory. No GitHub Actions deployment workflow was visible; this does not rule out integrations configured outside the repository.

## 3. Vercel project identity and build settings

**Status: VERIFIED FROM METADATA ONLY**

- Vercel project: `eaglebytes`
- Linked repository: `eaglebytes-studio/eaglebytes`
- Framework: Next.js
- Root directory: default project root (`./`)
- Build command: no override visible; the repository build script is `next build`
- Output: Next.js default
- Node.js build/runtime setting: `26.x`
- Vercel Git settings identify `main` as the Production Branch and state that commits pushed to the linked repository create deployments.
- Deployment Protection shows Vercel Authentication with “Require Log In” checked (Standard Protection). Password Protection is unavailable on the current plan. The page also lists shareable links; their targets and active use were not inspected.

## 4. Branch mapping and deployment metadata

**Status: VERIFIED FROM METADATA ONLY**

The latest deployment rows visible in Vercel were:

| Environment | Status | Branch | Commit | Deployment URL |
|---|---|---|---|---|
| Preview | Ready | `measurement/seo-ga4-setup` | `e28caf6302784f4baff51b791d79027c3a67f9df` | <https://eaglebytes-38az8zlhm-aarovia1.vercel.app> |
| Production | Ready | `main` | `8fd7398c7e275c675bf310e75d43603e172e611f` | <https://eaglebytes-308quh1zj-aarovia1.vercel.app> |

Because `main` is the configured Production Branch, the current `deploy/render-neon-r2` branch is expected to produce a Preview deployment if pushed. No push was made, so no new deployment was triggered. Production Branch mapping is confirmed from Vercel metadata; Preview infrastructure readiness remains blocked for the reasons below.

## 5. Environment-variable scope matrix

**Status: VERIFIED FROM METADATA ONLY** for the visible Project environment-variable list and its Preview, Production, and Development filters. No values were opened or displayed.

The current Project list showed these ten names at Production scope: `JWT_SECRET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BUCKET`, `MEDIA_PUBLIC_URL`, `PRIVATE_MEDIA_BUCKET`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`.

| Variable | Production | Preview | Development |
|---|---|---|---|
| `DATABASE_URL` | **MISSING** in current UI list; earlier report said Production-only—reconcile | **MISSING** | **MISSING** |
| `JWT_SECRET` | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `AWS_ENDPOINT_URL_S3` | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `AWS_REGION` | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `AWS_ACCESS_KEY_ID` | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `AWS_SECRET_ACCESS_KEY` | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `MEDIA_BUCKET` | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `MEDIA_PUBLIC_URL` | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `PRIVATE_MEDIA_BUCKET` | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `SEED_DEMO` | **MISSING** | **MISSING** | **MISSING** |
| `ADMIN_EMAIL` (optional) | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `ADMIN_PASSWORD` (optional) | VERIFIED FROM METADATA ONLY | **MISSING** | **MISSING** |
| `GTM_ID` | **MISSING** | **MISSING** | **MISSING** |
| `INDEXNOW_KEY` | **MISSING** | **MISSING** | **MISSING** |

The Vercel Project tab was inspected; the separate Shared variables tab was not. No secrets or `.env` files were inspected. The current UI’s absence of `DATABASE_URL` conflicts with the earlier readiness report and must be resolved by the owner from redacted Vercel metadata.

## 6. Preview PostgreSQL

**Status: BLOCKED**

- No Preview provider/resource identity or database identity was available in the inspected metadata.
- SSL, pooled connection selection, and separation from Production are **NOT VERIFIED**.
- The local readiness report records that the application uses `pg` pooling and initializes schema during startup/first handler invocation. Therefore, a Preview deployment can invoke schema initialization if configured with a database URL.
- No database connection string was requested or displayed. No database was contacted, initialized, queried, migrated, or seeded.

**Owner evidence required:** identify the Preview provider/resource and database identity through redacted metadata; confirm it is separate from Production, SSL-enabled, and using the pooled endpoint. Reconcile whether `DATABASE_URL` exists at all before any application initialization.

## 7. Preview storage and CORS

**Status: NOT VERIFIED**

No storage-provider resource metadata was inspected. The existence and separation of Preview public-media and private-archive buckets, Preview-only credentials, and the relationship between `MEDIA_PUBLIC_URL` and `MEDIA_BUCKET` are unverified. CORS configuration is also unverified.

**Owner evidence required:** provide redacted metadata confirming two distinct Preview buckets, their public/private access roles, separate Preview credentials, and `MEDIA_PUBLIC_URL` matching the public bucket. Confirm CORS is restricted to an owner-approved Preview origin, method `PUT`, and header `Content-Type`. No storage connection or media transfer was attempted.

## 8. GTM tracking isolation

**Status: VERIFIED** from local source for fallback/consent behavior; **MISSING** for Preview isolation.

Local source contains a built-in GTM fallback when `GTM_ID` is unset or invalid. Consent defaults to denied, but accepting analytics consent can load the configured or fallback container. The Vercel Project environment-variable view showed no `GTM_ID` at Preview scope. Therefore, consent in a Preview deployment could load the built-in container; the missing Preview variable must not be treated as tracking disablement.

**Owner action required:** choose a dedicated Preview GTM container or obtain approval for an explicit code-level Preview tracking-disable mechanism. No tracking code or GTM settings were changed.

## 9. Velluto project export

**Status: OWNER ACTION REQUIRED**

No sanitized project-record export was found. The local `app/demo/content/velluto.json` file is a demo page fixture, not an approved project export and not evidence of publication approval.

Provide a sanitized export containing `slug`, `title`, publication status, `summary`, `description`, verified public media references, and intended publication approval. Confirm the expected canonical URL, `https://www.eaglebytes.in/project/velluto-soft-serve`. Exclude user records, subscriber information, private archives, enquiries, credentials, source code, and private prompts. No Production data was accessed and nothing was imported.

## 10. Local Git state and preservation

**Status: VERIFIED**

Before creating this report, the worktree contained:

- Modified: `public/robots.txt`
- Untracked: `PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md`
- Untracked: `OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md`
- Staged files: none
- Current branch: `deploy/render-neon-r2`, five commits ahead of its remote

These pre-existing changes were preserved. The only file created by this audit is `AUTHENTICATED_PREVIEW_VERIFICATION_REPORT.md`. No branch, Git setting, repository file, Vercel setting, or environment variable was changed.

## 11. Remaining owner actions

1. Reconcile the current Vercel UI’s missing `DATABASE_URL` with the earlier report; provide redacted evidence only.
2. Identify a dedicated Preview PostgreSQL resource, database identity, SSL setting, pooling, and Production separation.
3. Configure and identify distinct Preview public-media and private-archive buckets with Preview-only credentials.
4. Provide Preview CORS metadata for the approved origin, `PUT`, and `Content-Type`.
5. Add required variables at Preview scope; confirm `SEED_DEMO=false` without sharing values.
6. Isolate Preview analytics using a dedicated GTM container or an approved tracking-disable mechanism.
7. Supply and approve the sanitized Velluto project export.
8. Confirm whether any Shared variables are linked to the project and verify their scopes without exposing values.

## 12. Deployment safety assessment

**Status: BLOCKED — DO NOT DEPLOY**

Branch mapping is verified: `main` is Production, and the current branch is non-production. A push of the current branch would be expected to create a Preview deployment under the observed Vercel Git integration. Nevertheless, deployment is not safe to authorize: the required Preview variables are absent, database identity is unknown, application initialization can affect the configured database, Preview storage/CORS are unverified, and GTM can fall back to a built-in container.

The existence of a Ready Preview deployment does not establish that its infrastructure is safe, isolated, or operationally verified.

## 13. Recommended next step and stop condition

Have the owner provide the redacted resource identities and scope evidence listed above, resolve the `DATABASE_URL` discrepancy, and approve a dedicated Preview GTM approach. Re-run a metadata-only verification before considering any connectivity test.

**STOP:** No push, deployment, promotion, database connection, schema initialization, migration, seed, storage connection, or media transfer is authorized by this report. Proceed only after Preview resources are positively identified and the owner explicitly authorizes the next verification step.
