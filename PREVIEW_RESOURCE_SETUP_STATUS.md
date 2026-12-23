# EagleBytes Preview Resource Setup Status

**Audit date:** 2026-12-19

**Audit mode:** Read-only authenticated metadata inspection

**Overall readiness:** OWNER APPROVAL REQUIRED

## 1. Executive summary

The Vercel project and an existing Ready Preview deployment are verified. The Vercel Project environment-variable filter shows no Preview variables. No authenticated PostgreSQL or object-storage provider dashboard was available: Neon Console redirected to its Log In page, and no Neon resource-management tool was available in the connected tools. Therefore, the existence of Preview databases and buckets cannot be determined; they are not reported as missing without evidence.

No resource was created. No database or storage connection was made. No settings or variables were changed, and no GitHub push, deployment, or Production operation occurred.

## 2. Status summary

| Resource or configuration | Status | Evidence and owner action |
|---|---|---|
| Vercel project identity | **EXISTING AND VERIFIED** | Project is `aarovia1/eaglebytes`, connected to `eaglebytes-studio/eaglebytes`. |
| Vercel Production Branch | **EXISTING AND VERIFIED** | Confirmed as `main` in the previous authenticated Vercel verification and owner-provided context. |
| Existing Preview deployment | **EXISTING AND VERIFIED** | Vercel deployments list shows Ready Preview deployment `e28caf6` on `measurement/seo-ga4-setup`. This verifies deployment metadata only, not its infrastructure. |
| Preview database/storage bindings for that deployment | **OWNER APPROVAL REQUIRED** | A Preview deployment exists, but the inspected metadata does not establish whether it has database/storage bindings or identify any resources. |
| Project-scoped Preview environment variables | **MISSING** | Current Vercel Preview filter says no environment variables are added. |
| Project-scoped Development environment variables | **MISSING** | Current Vercel Development filter says no environment variables are added. |
| Preview PostgreSQL resource and identity | **OWNER APPROVAL REQUIRED** | No authenticated PostgreSQL provider dashboard was available. Confirm by redacted provider metadata; do not send a connection string. |
| Preview PostgreSQL SSL and pooled connection | **OWNER APPROVAL REQUIRED** | No provider settings were accessible to verify TLS/SSL, pooling, or Production separation. |
| Preview public-media bucket | **OWNER APPROVAL REQUIRED** | Neon Object Storage is named in local documentation, but no authenticated storage dashboard or Preview bucket inventory was available. |
| Preview private-archive bucket | **OWNER APPROVAL REQUIRED** | Existence, private policy, and separation from the public bucket are unknown. |
| Preview storage credentials, URL mapping, and CORS | **OWNER APPROVAL REQUIRED** | Separate credentials, `MEDIA_PUBLIC_URL` consistency, and CORS could not be verified. |
| Preview GTM isolation | **MISSING** | No Preview `GTM_ID` was found. The application has a fallback container, so omission does not disable tracking. |
| Sanitized Velluto project export | **MISSING** | The prior reports found no owner-approved export; the checked-in demo fixture is not a project-record export. |
| GitHub Actions workflows | **MISSING** | The connected GitHub Actions listing returned zero workflows. Vercel's Git integration is a separate deployment trigger. |

## 3. Vercel project and Preview configuration

### Project identity

**Status: EXISTING AND VERIFIED**

- Project: `aarovia1/eaglebytes`
- Connected repository: `eaglebytes-studio/eaglebytes`
- Production Branch: `main`
- The current local branch recorded in the existing audit is `deploy/render-neon-r2`, which is not the Production Branch.

### Existing Preview deployment

**Status: EXISTING AND VERIFIED** for deployment metadata; **EXISTS BUT NOT VERIFIED** for infrastructure bindings.

The latest visible Ready Preview deployment is commit `e28caf6` on branch `measurement/seo-ga4-setup`. Its URL was recorded in the authenticated deployment audit as <https://eaglebytes-38az8zlhm-aarovia1.vercel.app>. A Ready status does not prove that the database, storage, environment-variable values, or application initialization are safe.

### Preview variable inventory

**Status: MISSING** for the Preview project scope. The current authenticated Vercel environment page was filtered to Preview and showed no variables. The Development filter was also empty. The confirmed `DATABASE_URL` remains Production-only; no Shared variables are linked.

Required Preview-scoped names once their dedicated resources are identified:

- `DATABASE_URL`
- `JWT_SECRET`
- `AWS_ENDPOINT_URL_S3`
- `AWS_REGION`
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `MEDIA_BUCKET`
- `MEDIA_PUBLIC_URL`
- `PRIVATE_MEDIA_BUCKET`
- `SEED_DEMO` — explicitly set to `false`

Use `GTM_ID` only for a dedicated Preview container. `ADMIN_EMAIL` and `ADMIN_PASSWORD` are optional, Preview-only credentials if admin testing is required. Never share values or copy Production values into Preview.

## 4. PostgreSQL Preview resource

**Status: OWNER APPROVAL REQUIRED — existence not verified**

Opening Neon Console in the available browser session led to its Log In page. No login was attempted, no credentials were requested, and no PostgreSQL provider tool was available. The Production `DATABASE_URL` value was not viewed, so it cannot identify the Production provider. Do not infer the database provider from the separate object-storage documentation.

If the owner confirms no dedicated Preview database exists, provision one in the owner-approved PostgreSQL provider. A dedicated Neon PostgreSQL project/branch is a suitable option **only if the owner confirms Neon is the intended database provider**; otherwise use the equivalent isolated resource in the approved provider.

Required configuration:

- Dedicated Preview database or isolated database branch; no Production data.
- Provider-enforced SSL/TLS.
- Provider-managed pooled endpoint selected for the application.
- Separate Preview identity and credentials.
- Synthetic or explicitly approved sanitized data only.

The application uses `pg.Pool` with up to five connections per runtime instance and can initialize or alter schema when first used. Do not connect, initialize, migrate, or seed until the resource is positively identified and separately authorized.

**Owner action:** provide redacted provider/resource identity, SSL confirmation, pooled-endpoint confirmation, and confirmation of Production separation. Never provide `DATABASE_URL`, host, username, password, URI parameters, or a database dump.

## 5. Preview object storage

**Status: OWNER APPROVAL REQUIRED — resource existence not verified**

Local documentation identifies Neon Object Storage as the S3-compatible integration. The Neon Console was not authenticated, so no bucket inventory, access policy, credential scope, public URL, or CORS configuration could be inspected. This is **not** evidence that Preview buckets are absent.

Provision or identify, without creating anything during this task:

1. A dedicated Preview public-media bucket.
2. A separate Preview private-archive bucket that is non-public and has a different identity from the public bucket.
3. Preview-only, least-privilege storage credentials restricted to Preview resources.
4. An HTTPS `MEDIA_PUBLIC_URL` whose bucket path matches `MEDIA_BUCKET`.
5. `AWS_ENDPOINT_URL_S3` and `AWS_REGION` corresponding to the approved Preview storage resource.

Configure bucket CORS for the exact owner-approved Preview origin only, method `PUT`, and header `Content-Type`. Do not use wildcard origins or include Production origins.

**Owner action:** provide redacted resource identities, access-policy summaries, credential names/scopes only, a private owner-side confirmation that `MEDIA_PUBLIC_URL` matches the Preview public bucket, and CORS origin/method/header metadata. Do not share keys, signed URLs, private archives, or object contents.

## 6. GTM isolation

**Status: MISSING** for Preview isolation; dedicated container existence is **OWNER APPROVAL REQUIRED**.

The local integration has a built-in fallback when `GTM_ID` is unset or invalid. Consent defaults to denied, but accepting analytics consent can load the configured or fallback container. No Preview `GTM_ID` is configured, so omission must not be used as a tracking-disable measure.

**Safest option:** use a dedicated Preview GTM container and, after owner approval, set its ID at Preview scope. Confirm that its tags do not send Preview events to Production destinations. Alternatively, obtain separate approval for an explicit code-level tracking-disable change. No tracking code or GTM settings were modified.

## 7. Velluto export

**Status: MISSING**

Provide a sanitized, owner-approved project export for review. It must include:

- Route-safe `slug` expected to be `velluto-soft-serve`.
- `title` with at least three characters.
- Explicit `published` status and separate publication approval.
- Verified public `summary` and `description` with at least 40 combined characters.
- Verified public media references (`kind`, approved file/reference, and position), with rights confirmed.
- Expected canonical URL: `https://www.eaglebytes.in/project/velluto-soft-serve`.

Exclude user records, subscriber data, private archives, enquiries, credentials, source code, private prompts, and other personal/private information. Do not export from or import into Production. The existing Velluto demo fixture is not an export.

## 8. GitHub, Preview deployment, and Production

**Status: EXISTING AND VERIFIED** for the current branch/deployment mapping and repository metadata.

- GitHub Actions lists zero workflows; no unapproved GitHub Actions deployment workflow was found.
- Vercel's Git integration is separate: pushes to the linked repository create deployments.
- `main` is the Production Branch. A push to a non-Production branch such as `deploy/render-neon-r2` is expected to create a Preview deployment, not a Production deployment.
- A push or merge to `main` is expected to create a Production deployment. A separate Vercel promotion can also move a deployment to Production.
- No push, deployment, or promotion was performed.

## 9. Exact owner actions required

1. **Database:** identify the approved PostgreSQL provider and provide redacted evidence for a dedicated Preview resource, SSL/TLS, pooling, and Production separation. If it does not exist, obtain approval before creating it.
2. **Storage:** identify the approved S3-compatible provider and provide redacted evidence for separate Preview public and private buckets, Preview-only credentials, HTTPS endpoint/region, public URL mapping, and the required CORS rule. Obtain approval before creating any missing resource or credentials.
3. **Vercel:** after resources are identified, add the required variable names at Preview scope with dedicated values. Confirm names/scopes only; do not expose values. Set `SEED_DEMO=false`.
4. **GTM:** choose a dedicated Preview container or separately approve a code-level disable mechanism.
5. **Velluto:** supply and approve the sanitized export and public media references.
6. **Deployment:** verify the intended non-Production branch and obtain separate authorization before any push or Preview deployment. Obtain separate Production approval before pushing to `main` or promoting any deployment.
7. **Testing:** separately authorize any database/storage connectivity test or schema initialization after resource identities are confirmed.

## Stop condition

This status report authorizes no provisioning, variable/settings changes, database or storage access, code changes, GitHub changes, push, deployment, or Production promotion. No provider resource was marked missing solely because its dashboard was unavailable. Stop until the owner provides redacted evidence or explicitly approves the next operational step.
