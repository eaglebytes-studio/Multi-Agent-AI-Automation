# EagleBytes Preview Free-Plan Configuration Report

**Inspection date:** 2026-12-20
**Mode:** Read-only source/account metadata review
**Overall status:** **BLOCKED — infrastructure missing or unverified**

No environment-variable values, secrets or connection strings were read or printed. No source files, environment variables, database/storage resources or infrastructure settings were changed.

## Executive summary

The application can consume separate Preview database/storage values through environment variables, and `SEED_DEMO=false` is compatible with Preview startup in source. It is not safe to conclude that a Free Preview can run because Vercel currently requires Preview database/storage configuration for the application, and no dedicated Preview resources or Preview-scoped variables are verified.

The repository's GTM resolver contains built-in fallback behavior. The working-tree local fix suppresses GTM on Vercel Preview and unknown/non-production Vercel environments. If that working-tree fix is not deployed or bundled correctly, missing `GTM_ID` can still fall back to the built-in container. Preview tracking therefore must not be assumed safe.

## Variable reference inventory

### `DATABASE_URL`

- **Source:** `server.js:67-69`.
- `DATABASE_URL` creates a PostgreSQL `pg.Pool(max: 5)`.
- If absent, local/non-Vercel startup uses SQLite `data.db`.
- On Vercel, `DATABASE_URL` is mandatory: `E.VERCEL==='1'&&!pool` throws.
- The application has no source-level check that a supplied URL belongs to a Preview resource; scope/resource identity must be verified externally.
- Migration script `scripts/migrate-public-data.js:31` uses it directly.

**Classification: required on Vercel Preview; no fallback on Vercel.**

### `JWT_SECRET`

- **Source:** `server.js:9-11`.
- No usable fallback/default; startup fails unless it is at least 24 characters.
- On Vercel this is a startup failure.
- `.env.example` is a placeholder only and must not be used as a secret.

**Classification: required on Vercel Preview.**

### Storage variables

#### `AWS_ENDPOINT_URL_S3`

- **Source:** `server.js:71-85`.
- Used as the S3-compatible endpoint and validated as HTTPS before creating the S3 client.

#### `AWS_REGION`

- Used for S3 client region.

#### `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`

- Used as S3 client credentials.
- Never print/copy values.

**Storage group classification:** on Vercel, storage is effectively required. The code throws if no storage variable has a value and throws if a partial set is supplied. With database configured but storage absent, startup fails on non-local Render/Vercel paths. It can be viewed as required for Vercel media/runtime startup, although static/public routes may render before media-specific features are exercised.

### `MEDIA_BUCKET`

- Public media S3 bucket.
- Used for public/project media uploads and as the public URL pathname final component.
- `server.js:79-83` validates that `MEDIA_PUBLIC_URL`'s final path component matches `MEDIA_BUCKET`.

### `PRIVATE_MEDIA_BUCKET`

- Separate private subscriber archive bucket.
- On Vercel, startup requires a non-empty value different from `MEDIA_BUCKET`.

### `MEDIA_PUBLIC_URL`

- **Source:** `server.js:71-83`, public upload and redirect logic.
- Must be a valid HTTPS URL.
- Must not contain credentials, query or fragment.
- Final URL pathname component must equal `MEDIA_BUCKET`.
- It is not automatically constructed in `server.js`; it must be supplied as an absolute HTTPS URL.
- `MEDIA_ORIGIN` is derived from it for CSP media/image allowances.
- Public uploads redirect to `${MEDIA_PUBLIC_URL}/${key}`.
- `next.config.js` derives CSP media origin from `MEDIA_PUBLIC_URL`.

**Required on Vercel if the storage block is enabled; the code requires all six storage variables together and validates URL/bucket mapping.**

### `ADMIN_EMAIL`, `ADMIN_PASSWORD`

- **Source:** `server.js:644-647`.
- Optional.
- If both are set and no matching admin exists, startup initialization creates an admin account.
- Preview-only credentials are preferable for admin testing.
- `.env.example` contains a placeholder; it must not be copied to Preview.

**Classification: optional; required only if Preview admin seeding/account testing is authorized.**

### `SEED_DEMO`

- **Source:** `server.js:647-650`.
- On Vercel, automatic seeding is already guarded: `E.SEED_DEMO!=='false'&&E.VERCEL!=='1'`.
- `SEED_DEMO=false` is still recommended for explicit Preview intent.
- The local seed branch creates six demo projects when local SQLite is empty.

**Classification: optional variable, recommended required policy in Preview; `SEED_DEMO=false` is safe and does not require application code changes.**

### `GTM_ID`

- `.env.example` contains `GTM-T7KT6JZ8`.
- Working-tree `gtm-config.js`:
  - valid configured ID or empty;
  - built-in fallback `GTM-T7KT6JZ8` outside Vercel Production/local branches;
  - Vercel Preview and unknown/non-production Vercel environments resolve to empty;
  - Vercel Production with `VERCEL_ENV=production` uses configured/default ID.
- Committed/older source can have independent fallback behavior; prior reports document that missing/invalid `GTM_ID` could use the built-in container.
- Next and server loader guards no-op for empty IDs in the working tree.
- `vercel.json` includes `gtm-config.js` in the serverless function bundle.

**Classification: optional variable for a dedicated/production container; not safe to treat omission as tracking-disabled unless the working-tree fail-closed fix is deployed and verified.**

## Required Preview variables

For the current application on Vercel Preview:

1. `DATABASE_URL`
2. `JWT_SECRET`
3. `AWS_ENDPOINT_URL_S3`
4. `AWS_REGION`
5. `AWS_ACCESS_KEY_ID`
6. `AWS_SECRET_ACCESS_KEY`
7. `MEDIA_BUCKET`
8. `MEDIA_PUBLIC_URL`
9. `PRIVATE_MEDIA_BUCKET`
10. `SEED_DEMO=false` (policy variable; not optional in the recommended Preview baseline)

The code also checks private bucket equality/difference and storage completeness. Preview cannot omit `PRIVATE_MEDIA_BUCKET`.

## Optional variables

- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`
- `GTM_ID` under explicit owner tracking policy
- Other application variables (`PORT`, pricing, payment, demo payments, IndexNow) are out of this requested core but can be required/optional depending on features.

For this task, Preview admin variables are optional unless admin testing is authorized.

## Variables that must never be copied from Production

- `DATABASE_URL`
- `JWT_SECRET`
- `AWS_ENDPOINT_URL_S3`
- `AWS_REGION`
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `MEDIA_BUCKET`
- `MEDIA_PUBLIC_URL`
- `PRIVATE_MEDIA_BUCKET`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`
- `GTM_ID`, if it would point to or fallback to the Production container
- Payment credentials and IndexNow key, if present

Note: `MEDIA_BUCKET`/`PRIVATE_MEDIA_BUCKET` names and `MEDIA_PUBLIC_URL` are configuration, not secrets, but should still be Preview-specific values rather than blindly copied. Credentials and URL/resource identity must match the Preview resources.

## Free-plan compatibility

### Vercel

- Vercel Free Preview deployments can theoretically host the application, subject to Vercel plan/runtime/function limits and repository/project settings.
- The application source is compatible in principle with environment-variable-based Preview; no paid Vercel-specific feature is established as mandatory in source.
- The project may require a Preview deployment and serverless function; no current free-tier quota or limit evidence was inspected.

### Database

- `DATABASE_URL` requires a PostgreSQL resource/provider. It cannot be assumed to be zero-cost; Neon free-tier availability/quota is external and not verified.
- Neon's free plan could theoretically host a small Preview database if the owner verifies current terms, quota and resource type.
- The application has no resource identity guard; separate URL/resource identity is an external isolation requirement.

### Object storage

- Neon or another S3-compatible free plan could theoretically provide Preview buckets/endpoints, but current terms/quota/buckets are not verified.
- The application requires public/private buckets and Preview credentials, and is not compatible with a single bucket for public/private on Vercel.
- `MEDIA_PUBLIC_URL` must be HTTPS and bucket-path-matched.
- CORS must allow the approved Preview origin, `PUT`, and `Content-Type`.

### GTM

- GTM container usage itself is generally not a Vercel infrastructure cost, but container ownership/configuration and analytics destinations are external and must be reviewed.
- Preview tracking should remain disabled or use an owner-approved dedicated container.

**Free-plan conclusion: application/configuration may fit Vercel Free, but zero-cost end-to-end isolation is not verified until provider-specific free-tier availability/quota/resource/bucket evidence is obtained.**

## Is `SEED_DEMO=false` safe?

Yes, with source/runtime limitations:

- The Vercel runtime already disables demo seeding on Vercel regardless of `SEED_DEMO`, because `E.SEED_DEMO!=='false'&&E.VERCEL!=='1'`.
- Explicit `SEED_DEMO=false` is still clear policy and prevents seeding in non-Vercel execution.
- Preview public project fallbacks may still render if database initialization/project data is unavailable.
- `SEED_DEMO=false` does not itself create a Preview database or eliminate the need for `DATABASE_URL`.

## Is separate Preview database/storage support present without code changes?

**Database: yes, in principle.** Separate `DATABASE_URL` Preview scope can select a separate PostgreSQL resource; source has no code-level resource identity check. The owner/Vercel/provider must prove the URL is Preview-specific.

**Storage: yes, in principle.** Separate Preview storage variables/buckets/credentials can be supplied. The source consumes variable values and validates names/URL shape. There is no code-level ownership guard.

**Code changes?** No application code change is inherently required just to point to separate Preview database/storage resources, assuming provider configuration satisfies the variables and CORS/schema requirements. The working-tree GTM/project-route fixes are separate safety changes not deployed.

## MEDIA_PUBLIC_URL construction

The application does not construct `MEDIA_PUBLIC_URL` from bucket/endpoint. It requires the full HTTPS public URL base.

Example shape, not a recommendation or actual value:

`https://<approved-public-preview-object-host>/<preview-public-bucket-name>`

Requirements:

- HTTPS.
- No username/password/query/fragment.
- Final pathname component equals `MEDIA_BUCKET`.
- No trailing slash in runtime normalization.
- CORS/bucket public-read behavior must support media delivery.

## Missing infrastructure

- Dedicated Preview PostgreSQL resource/branch.
- Preview SSL/pooling evidence.
- Preview public-media bucket.
- Preview private-archive bucket.
- Preview-only storage credentials.
- `MEDIA_PUBLIC_URL` mapping.
- Bucket CORS policy.
- Preview environment variables/scopes.
- Preview GTM/container/disable policy.
- Current candidate deployment target.

## Safe next steps

1. Owner obtains redacted evidence for a dedicated Preview Neon branch/database or equivalent approved provider resource.
2. Owner identifies separate Preview public/private buckets and Preview-only least-privilege credentials under current provider terms.
3. Owner confirms free-tier/quota/SSL/pooling/bucket availability without sharing values.
4. Owner prepares Preview-scoped variable names only: database, JWT, storage, public URL, private bucket and `SEED_DEMO=false`.
5. Owner approves GTM Preview fail closed or dedicated container policy.
6. Developer prepares an exact hunk-selected candidate, not the 59-file branch.
7. Perform safe exact-candidate validation.
8. Only after explicit separate authorization, deploy to an isolated Preview and smoke-test non-mutating routes.

No database/storage provisioning or connectivity test was performed.

## Safety confirmation

- No source files modified.
- No environment variables modified.
- No secrets, values or connection strings printed.
- No migration, seed or database/storage connection attempted.
- No staging, commit, push, deployment or infrastructure changes.
- Existing work preserved.
