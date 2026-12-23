# EagleBytes Preview Infrastructure Readiness Report

**Audit date:** 2026-12-19
**Audit mode:** Read-only
**Overall status:** BLOCKED

## 1. Executive summary

The Preview environment is not ready for infrastructure verification. Read-only Vercel metadata shows the required database, storage, and authentication variables only at Production scope. No Preview or Development entries were found for those names, and `SEED_DEMO` is not configured. No Preview database identity, bucket metadata, CORS configuration, or sanitized Velluto export was available.

The Vercel Production Branch is `main`, verified from redacted project metadata. The current local branch is `deploy/render-neon-r2`; it is five commits ahead of its remote and has one pre-existing modified file, `public/robots.txt`. No Git or deployment operation was performed.

No PostgreSQL or S3-compatible storage connection was made. No database was initialized, queried, migrated, or seeded. No media was accessed.

## 2. Preview environment readiness

**Status: MISSING**

The Vercel environment-variable listing was inspected for names and scopes only. Values were not retrieved or displayed.

| Variable | Preview | Existing Vercel scope | Required Preview status |
|---|---|---|---|
| `DATABASE_URL` | MISSING | Production only | MISSING |
| `JWT_SECRET` | MISSING | Production only | MISSING |
| `AWS_ENDPOINT_URL_S3` | MISSING | Production only | MISSING |
| `AWS_REGION` | MISSING | Production only | MISSING |
| `AWS_ACCESS_KEY_ID` | MISSING | Production only | MISSING |
| `AWS_SECRET_ACCESS_KEY` | MISSING | Production only | MISSING |
| `MEDIA_BUCKET` | MISSING | Production only | MISSING |
| `MEDIA_PUBLIC_URL` | MISSING | Production only | MISSING |
| `PRIVATE_MEDIA_BUCKET` | MISSING | Production only | MISSING |
| `SEED_DEMO` | MISSING | Not listed | MISSING |
| `ADMIN_EMAIL` (optional; needed for Preview admin testing) | MISSING | Production only | OWNER ACTION REQUIRED |
| `ADMIN_PASSWORD` (optional; needed for Preview admin testing) | MISSING | Production only | OWNER ACTION REQUIRED |

Preview values being separate from Production is **NOT VERIFIED**; no Preview-scoped entries exist in the metadata. Development-scoped Vercel entries were also not found. The local `.env` file was not inspected.

## 3. PostgreSQL requirements and status

### Local code evidence

- **Status: VERIFIED FROM LOCAL CONFIGURATION** — The application uses the `pg` PostgreSQL driver. `server.js` creates a `Pool` using `DATABASE_URL` with `max: 5`; the public-data migration script uses `max: 2`.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — The connection string is passed directly to `pg`. The driver supports SSL connection configuration, but the application does not explicitly require or validate SSL. Provider-enforced SSL and the SSL-enabled connection configuration therefore remain owner evidence requirements.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — Schema initialization occurs automatically during startup/first Vercel handler invocation. The embedded PostgreSQL DDL creates tables and adds columns using `IF NOT EXISTS`. There is no Prisma schema or versioned migration directory.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — The application uses the `DATABASE_URL` supplied to that runtime and has no Production URL fallback in code. If a Preview-scoped URL were mistakenly set to Production, the code would use it; scope separation alone does not establish database identity.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — When both `ADMIN_EMAIL` and `ADMIN_PASSWORD` are set, initialization creates an admin user if that email is absent.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — In the seed condition, Vercel’s `VERCEL === '1'` check prevents demo-project seeding. An explicit `SEED_DEMO=false` Preview setting is still required by this release checklist and is currently missing.

### Cloud readiness

- **Status: NOT VERIFIED** — Preview database provider/resource name and identity.
- **Status: NOT VERIFIED** — SSL enabled and pooled connection confirmed for the Preview database.
- **Status: NOT VERIFIED** — Preview database is separate from Production and contains no Production data.
- **Status: BLOCKED** — No connection test or schema initialization was attempted, as required.

No connection string is requested or included in this report. Before any future database test, the owner must identify the Preview resource through redacted provider metadata and confirm separation from Production.

## 4. Storage bucket requirements and status

### Local code and documentation evidence

- **Status: VERIFIED FROM LOCAL CONFIGURATION** — The application uses the AWS S3 SDK against an S3-compatible endpoint. The repository documentation identifies Neon Object Storage as the configured provider.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — Public project media uses `MEDIA_BUCKET`; subscriber archives use `PRIVATE_MEDIA_BUCKET`.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — On Vercel, the private bucket must be present and have a different name from the public media bucket.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — `MEDIA_PUBLIC_URL` and `AWS_ENDPOINT_URL_S3` must be HTTPS URLs; the public URL’s final path component must match `MEDIA_BUCKET`.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — Media upload uses presigned S3 `PUT` requests and server-side verification. Archive operations use the private bucket and signed download URLs.

### Cloud readiness

- **Status: NOT VERIFIED** — Preview public-media bucket exists and is public-read.
- **Status: NOT VERIFIED** — Preview private-archive bucket exists and is non-public.
- **Status: NOT VERIFIED** — Preview buckets are distinct from each other and from Production buckets.
- **Status: NOT VERIFIED** — Preview `MEDIA_PUBLIC_URL` matches the Preview public bucket.
- **Status: NOT VERIFIED** — Preview credentials are separate from Production credentials.
- **Status: BLOCKED** — No storage connection or upload/download test was attempted.

## 5. CORS requirements and status

- **Status: VERIFIED FROM LOCAL CONFIGURATION** — Repository documentation specifies browser `PUT` uploads with the `Content-Type` request header.
- **Status: OWNER ACTION REQUIRED** — Configure the isolated Preview buckets to allow only the approved Preview origin, method `PUT`, and header `Content-Type`.
- **Status: NOT VERIFIED** — No Preview bucket CORS policy or cloud-provider metadata was available. No storage request was made.

The repository documentation also discusses Production origins for Production buckets. For isolated Preview buckets, use the approved Preview origin only; do not broaden access to `*`.

## 6. Environment-variable scope checklist

**Status: VERIFIED FROM REDACTED METADATA** — The following names were listed only at Production scope:

`DATABASE_URL`, `JWT_SECRET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BUCKET`, `MEDIA_PUBLIC_URL`, `PRIVATE_MEDIA_BUCKET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`.

- **Status: MISSING** — The required Preview-scoped entries above.
- **Status: MISSING** — `SEED_DEMO` at Preview scope.
- **Status: MISSING** — A Preview-specific `GTM_ID`.
- **Status: NOT VERIFIED** — Separate Preview values and their resource identities. No values were retrieved.

## 7. Seeding protection status

- **Status: VERIFIED FROM LOCAL CONFIGURATION** — The Vercel runtime condition disables automatic demo-project insertion when `VERCEL === '1'`.
- **Status: MISSING** — Explicit Preview `SEED_DEMO=false`.
- **Status: NOT VERIFIED** — Whether a non-Vercel process using a future Preview URL could run with seeding enabled.

For Preview, set `SEED_DEMO=false` even though the current Vercel-specific guard also disables seeding. Do not run seed scripts as part of this audit.

## 8. GTM isolation status

- **Status: VERIFIED FROM LOCAL CONFIGURATION** — `GTM_ID` is used by the Node renderer and Next.js page components.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — Missing or invalid `GTM_ID` falls back to a built-in container ID; omitting the variable does not disable GTM.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — Consent defaults to denied. Accepting analytics consent updates the state and invokes the GTM loader.
- **Status: NOT VERIFIED** — A dedicated Preview GTM container or a Preview-specific tracking-disable mechanism.
- **Status: BLOCKED** — If Preview uses the fallback and a user accepts analytics consent, the Production GTM container could load. No Preview/Production environment detection prevents this.

**Recommended safe option:** use a dedicated Preview GTM container. Alternatively, obtain approval for an explicit code-level disable mechanism. No tracking code or GTM configuration was changed.

## 9. Velluto export requirements

- **Status: MISSING** — No sanitized owner export was supplied. The existing Velluto demo content file is not a project-record export.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — Sitemap eligibility requires `published=1`, a route-safe slug, a title of at least three characters, and at least 40 combined characters in summary and description.
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — The canonical is derived from the slug as `https://www.eaglebytes.in/project/<slug>`. SEO title and description are generated from the project title, summary, and description; they are not independent database fields.
- **Status: OWNER ACTION REQUIRED** — Supply and approve a sanitized export with:
  - `slug`
  - `title`
  - `published` status and intended publication approval
  - `summary`
  - `description`
  - verified public media references (`kind`, approved file/reference, and position)
  - expected canonical URL for review
- **Status: VERIFIED FROM LOCAL CONFIGURATION** — Do not include user records, subscriber information, private archives, enquiries, passwords/credentials, source code, or private prompts.
- **Status: BLOCKED** — No Velluto data was imported or read from any database.

## 10. Git and deployment safety

**Status: VERIFIED FROM REDACTED METADATA**

- Local branch: `deploy/render-neon-r2`
- Remote comparison: five commits ahead, zero behind
- Commits ahead: `8b20451`, `37f9249`, `6a4adaa`, `bbf10e7`, `9b37679`
- Existing worktree modification: `public/robots.txt`
- Untracked files before report creation: none reported
- Vercel Production Branch: `main`
- Connected repository: `eaglebytes-studio/eaglebytes`

The current branch differs from the verified Production Branch. The Vercel Git integration is configured to create deployments for pushed commits, so a normal push of this branch is expected to create a Preview, not a Production deployment. No push or deployment was attempted. Preserve the existing `public/robots.txt` modification; it remains unrelated and must not be included in any later release without approval.

## 11. Owner action checklist

- [ ] Create or identify a dedicated Preview PostgreSQL resource with no Production data.
- [ ] Confirm its identity, provider-enforced SSL, and pooled connection configuration through redacted metadata; do not send a connection string.
- [ ] Create separate Preview public-media and private-archive buckets with Preview-only credentials.
- [ ] Confirm `MEDIA_PUBLIC_URL` matches the Preview public bucket and `PRIVATE_MEDIA_BUCKET` differs from `MEDIA_BUCKET`.
- [ ] Configure bucket CORS for the approved Preview origin only, `PUT`, and `Content-Type`.
- [ ] Add required variables at Preview scope; add separate admin credentials only if admin testing is needed.
- [ ] Set `SEED_DEMO=false` at Preview scope.
- [ ] Provide a dedicated Preview GTM container or obtain approval for a tracking-disable code change.
- [ ] Provide the sanitized Velluto export and publication approval.

## 12. Explicit blockers

1. Preview database, storage, auth, and `SEED_DEMO` variables are missing from Preview scope.
2. Preview database identity, SSL/pooling, and separation from Production are not verified.
3. Preview buckets, URL consistency, credential separation, and CORS are not verified.
4. No Preview GTM isolation is configured; consent could load the built-in fallback.
5. The sanitized Velluto export and publication decision are missing.

## 13. Recommended next verification sequence

1. Owner configures Preview resources and Preview-scoped variables without sharing values.
2. Recheck Vercel variable names and scopes using redacted metadata only.
3. Review owner-provided, redacted evidence for database identity/SSL/pooling and storage bucket separation/CORS. Do not connect during that review.
4. Review the sanitized Velluto export and publication approval; do not import it automatically.
5. Resolve GTM isolation.
6. Only after these checks, request separate authorization before any database or storage connectivity tests. This report does not authorize such tests, a Preview deployment, or a GitHub push.

## Audit scope and access record

Files inspected: `server.js`, `api/server.js`, `vercel.json`, `package.json`, `.env.example` (variable names only), `README.md`, `scripts/migrate-public-data.js`, `components/SitePageEffects.jsx`, `public/site.js`, `app/[[...slug]]/page.jsx`, `app/project/[slug]/page.jsx`, `PROJECT_SITEMAP_FIX_REPORT.md`, and `PRODUCTION_SITEMAP_MISMATCH_REPORT.md`.

Vercel project and environment-variable metadata were accessed read-only; only repository/project identifiers, branch metadata, variable names, and scopes were used. No database, storage bucket, `.env` contents, credentials, or media were accessed. This audit created only this report and modified no pre-existing files.
