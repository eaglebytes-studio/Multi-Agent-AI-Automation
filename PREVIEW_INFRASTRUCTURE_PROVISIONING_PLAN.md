# EagleBytes Preview Infrastructure Provisioning Plan

**Plan status:** Owner action required; no resources or settings changed

**Vercel project:** `aarovia1/eaglebytes`

**GitHub repository:** `eaglebytes-studio/eaglebytes`

**Production branch:** `main`

## 1. Current confirmed state

- `DATABASE_URL` exists at Production scope only. Preview and Development scopes are missing it; no Shared variables are linked.
- The Preview database identity, database provider/resource, storage buckets, storage credentials, and bucket CORS remain unverified.
- The application initializes PostgreSQL schema during startup/first handler invocation. Any future Preview deployment must therefore use an owner-identified, dedicated Preview database.
- This document is a provisioning plan only. Do not treat it as authorization to create resources, connect to services, modify Vercel, push, deploy, or promote.

## 2. PostgreSQL Preview database

| Requirement | Owner provisioning instructions |
|---|---|
| What to create | A dedicated Preview PostgreSQL database or isolated database branch with no Production data. Use synthetic or explicitly approved sanitized data only. |
| Provider/dashboard | The owner’s approved PostgreSQL provider dashboard. The available reports do not establish the Production database provider or identify a Preview resource; the owner must identify and approve the provider rather than infer it from Production. |
| Required configuration | Enable provider-enforced TLS/SSL. Select the provider’s pooled connection endpoint for the application. The local application uses `pg.Pool` with up to five connections per runtime instance. Keep the Preview identity, data, and access separate from Production. |
| Redacted evidence | Provider/resource display name and Preview database identity; visible SSL-enabled confirmation; pooled endpoint selection; owner confirmation that the resource is separate from Production and contains no Production data. Do not include any URI or connection-string component. |
| Never copy from Production | `DATABASE_URL`, connection strings, database credentials, Production database/branch/data, user or admin records, or snapshots/backups. Do not use the Production database as a Preview fallback. |

The application may create or alter schema when a configured database is first used. Do not run initialization, migrations, seeds, or connectivity tests as part of provisioning approval. First identify the Preview resource and obtain separate owner authorization for any later test.

## 3. Preview object storage

Repository documentation identifies Neon Object Storage as the current S3-compatible integration. The actual Preview storage account and resources are not verified. The owner should use the approved S3-compatible storage provider dashboard and confirm that it is the intended provider before provisioning.

| Resource | What to create | Required configuration | Redacted evidence | Never copy from Production |
|---|---|---|---|---|
| Public media bucket | A dedicated Preview bucket for approved public project media | Public-media role only; HTTPS public URL; URL path must match `MEDIA_BUCKET`. Permit application upload/read operations required by the app. | Preview resource and bucket identity; access-policy summary; owner-side confirmation that `MEDIA_PUBLIC_URL` maps to this bucket. Do not show credentials or signed URLs. | Production bucket, media credentials, Production public URL, or private/archive files |
| Private archive bucket | A separate dedicated Preview bucket for subscriber archives | Private/non-public access. Its identity must differ from the Preview `MEDIA_BUCKET`. Use only approved synthetic test data. | Preview resource and bucket identity; private access-policy summary; owner confirmation that this bucket differs from both the Preview public bucket and Production buckets. | Production archive bucket, archive data, credentials, or public-access policy |
| Preview storage credentials | A Preview-only access key pair for the Preview buckets | Least privilege, restricted to the Preview endpoint and required Preview buckets. Keep private-archive access separate from public media access where the provider supports it. | Names/scopes only in Vercel and a redacted provider permissions summary. Owner confirms credentials are Preview-only. | Production access keys, tokens, or credential values |

### CORS

Configure CORS on the Preview public-media bucket for:

- The exact owner-approved Preview origin only.
- Method `PUT`.
- Request header `Content-Type`.

Do not use wildcard origins or include Production origins. The current Preview URL may be deployment-specific; the owner must choose and approve the origin before configuring CORS.

**Redacted evidence:** show the origin, allowed method, and allowed header only. Omit credentials, account identifiers considered sensitive, and any object contents.

## 4. Vercel Preview environment variables

Use **Vercel → team `aarovia1` → project `eaglebytes` → Settings → Environment Variables**. Add required variables to **Preview** scope only, with values for the dedicated Preview resources. No values should be sent in evidence.

| Variable | Preview requirement | Production value must not be copied |
|---|---|---|
| `DATABASE_URL` | Required; points only to the owner-identified, SSL-enabled pooled Preview PostgreSQL resource | Production connection string, credentials, host, or database identity |
| `JWT_SECRET` | Required; generate a unique high-entropy Preview secret | Production JWT/signing secret |
| `AWS_ENDPOINT_URL_S3` | Required; HTTPS endpoint for the approved Preview storage provider | Production endpoint or any Production account configuration |
| `AWS_REGION` | Required; region selected for the Preview storage resources | Do not assume Production region is correct; use only if owner confirms the Preview resource region |
| `AWS_ACCESS_KEY_ID` | Required; Preview-only least-privilege credential | Production access key |
| `AWS_SECRET_ACCESS_KEY` | Required; matching Preview-only least-privilege credential | Production secret access key |
| `MEDIA_BUCKET` | Required; dedicated Preview public-media bucket | Production public-media bucket name |
| `MEDIA_PUBLIC_URL` | Required; HTTPS URL for the Preview public-media bucket; final path component must match `MEDIA_BUCKET` | Production media URL |
| `PRIVATE_MEDIA_BUCKET` | Required; dedicated Preview private-archive bucket, distinct from `MEDIA_BUCKET` | Production private-archive bucket name |
| `SEED_DEMO` | Required; explicitly set to `false` in Preview | Do not copy a Production setting or enable demo seeding |
| `GTM_ID` | Use a dedicated Preview container ID if choosing the container-based isolation option below | Production GTM container ID |

`ADMIN_EMAIL` and `ADMIN_PASSWORD` are optional and should be added at Preview scope only if admin testing is needed. Use a dedicated test identity and unique credentials; never copy Production admin credentials. Do not provide their values in evidence.

`INDEXNOW_KEY` is not part of the Preview database/storage provisioning baseline. Do not copy it from Production as part of this plan.

**Redacted evidence:** a Vercel list showing variable names and Preview scope only. For each value, the owner confirms privately that it references the intended Preview resource. Never screenshot, export, or paste variable values.

## 5. Demo seeding protection

Set `SEED_DEMO=false` in Preview scope. The existing Vercel runtime guard also disables demo-project insertion when `VERCEL === '1'`, but the explicit Preview setting remains required. Do not run seed scripts and do not point seeding at Production or real customer data.

**Redacted evidence:** owner confirms the Preview variable is configured as false; report only pass/fail, not the value.

## 6. GTM isolation

The application has a built-in GTM fallback when `GTM_ID` is unset or invalid. Consent defaults to denied, but a user accepting analytics consent can load the configured or fallback container. Omitting `GTM_ID` is therefore **not** a tracking-disable mechanism.

**Recommended option:** create and use a dedicated Preview GTM container; configure its ID at Preview scope. Confirm that its tags do not send Preview events into Production analytics destinations.

Alternatively, the owner may approve a code-level Preview tracking-disable mechanism. That option requires a separately scoped code change, review, and validation; it is not implemented by this plan.

| What to create/configure | Dashboard | Redacted evidence | Never copy from Production |
|---|---|---|---|
| Dedicated Preview GTM container and Preview-only `GTM_ID`, or approve a code-level disable mechanism | Google Tag Manager for the dedicated container; Vercel project environment settings for the variable | Container identity and Vercel variable name/scope only; no container secrets or variable values | Production container ID, Production destinations, or Production tracking configuration |

## 7. Sanitized Velluto project export

Provide a sanitized owner-approved export as a file for review. Do not read from or export the Production database, and do not import the file automatically.

Required fields and checks:

- `slug`: route-safe and expected to be `velluto-soft-serve`.
- `title`: at least three characters.
- `published`: explicit publication status, with separate owner confirmation of publication approval.
- `summary` and `description`: verified public copy; at least 40 combined characters.
- Verified public media references: `kind`, approved file/reference, and position. Confirm rights and public-display approval.
- Expected canonical URL: `https://www.eaglebytes.in/project/velluto-soft-serve`.
- Review sitemap/publication eligibility before any later import or publication decision.

Exclude user records, subscriber information, private archives, enquiries, passwords, credentials, source code, private prompts, and other personal/private information. Do not include raw storage credentials or private media.

**Provider/dashboard:** owner supplies the sanitized export from an approved source; no database dashboard access or database export is part of this plan.

**Redacted evidence:** reviewed export fields, owner approval, and media-rights confirmation; no personal/private records.

## 8. GitHub push, Preview deployment, and Production promotion

The Vercel project is linked to `eaglebytes-studio/eaglebytes`, and its Production Branch is `main`.

1. **GitHub push:** sends branch commits to the linked repository. This is a source-control change and can trigger Vercel automation; do not treat it as a harmless connectivity check.
2. **Preview deployment:** under the current branch mapping, a push to a non-Production branch is expected to create a Preview deployment. It does not by itself make that deployment Production.
3. **Production deployment or promotion:** a push/merge to `main` is expected to create a Production deployment. Separately, a Vercel promotion action can move a deployment to Production. Both require explicit owner approval and Production readiness.

Before any future push, verify the intended branch and Vercel Production Branch again. Do not push this plan or other local changes. Do not use Preview deployment creation as a substitute for approving infrastructure or database initialization.

## 9. Final owner approval checklist

Provisioning and verification are still **BLOCKED** until the owner completes and approves each applicable item:

- [ ] Approve the PostgreSQL provider and create/identify a dedicated Preview database with no Production data.
- [ ] Confirm the Preview database identity, SSL/TLS, and pooled endpoint using redacted provider metadata only.
- [ ] Approve the storage provider and create a dedicated Preview public-media bucket.
- [ ] Create a separate non-public Preview private-archive bucket.
- [ ] Create Preview-only least-privilege storage credentials.
- [ ] Approve the Preview origin and configure CORS for that origin, `PUT`, and `Content-Type` only.
- [ ] Configure the required Preview variables listed above; confirm `DATABASE_URL` references only the dedicated Preview database.
- [ ] Set `SEED_DEMO=false` at Preview scope.
- [ ] Select and approve Preview GTM isolation; verify no Production tracking destination is used.
- [ ] Supply and approve the sanitized Velluto export and its public media references.
- [ ] Confirm no Production credentials, buckets, database, data, archives, or tracking configuration were copied.
- [ ] Re-review redacted names/scopes and owner evidence; do not expose secret values.
- [ ] Separately authorize any future database/storage connectivity tests, schema initialization, Preview deployment, GitHub push, or Production promotion.

## Stop condition

This plan does not create resources, modify Vercel settings or variables, connect to PostgreSQL or storage, initialize schemas, import data, push commits, deploy, or promote. Stop until the owner has approved the resources and explicitly authorizes each later operational step.
