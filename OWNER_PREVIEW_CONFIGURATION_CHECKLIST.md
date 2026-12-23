# EagleBytes Owner Preview Configuration Checklist

**Current readiness: BLOCKED**
**Evidence standard:** Share redacted metadata or an owner confirmation only. Do not send connection strings, environment-variable values, credentials, or media.

| Required resource or setting | Required Preview configuration | Evidence the owner must provide | Security precautions | Verification status |
|---|---|---|---|---|
| Dedicated PostgreSQL | A Preview-only PostgreSQL resource with synthetic or approved sanitized data; do not clone Production data. | Provider/resource name and redacted resource identity; confirmation that it is separate from Production. Do not provide a connection string. | Never connect Preview to Production or copy Production credentials/data. | **MISSING** — Preview `DATABASE_URL` is absent; resource identity is **NOT VERIFIED**. |
| SSL and connection pooling | SSL-enabled PostgreSQL connection using the provider’s pooled endpoint. The app uses `pg.Pool` with a maximum of five connections per runtime instance. | Redacted provider settings showing SSL enabled and pooled endpoint selected, tied to the Preview resource. | Do not reveal the URI, hostname if considered sensitive, username, password, or query parameters. | **NOT VERIFIED** |
| Public media bucket | A Preview-only S3-compatible bucket for public project media; `MEDIA_PUBLIC_URL` must be HTTPS and resolve to the public bucket. | Redacted bucket settings showing Preview resource identity, public-read policy, and a private owner-side check that the URL path matches `MEDIA_BUCKET`. | Use Preview-only credentials. Put only approved public media in this bucket. Do not share variable values. | **NOT VERIFIED** |
| Private archive bucket | A separate Preview-only, non-public bucket for subscriber archives. It must differ from `MEDIA_BUCKET`. | Redacted settings showing a distinct bucket and private access policy; owner confirms it is not a Production bucket. | Do not make archives public or reuse Production credentials/buckets. | **NOT VERIFIED** |
| Bucket CORS | On the isolated Preview buckets, allow only the approved Preview origin, method `PUT`, and header `Content-Type`. | Redacted CORS configuration showing the origin, method, and header. | Do not use wildcard origins. Keep Production origins out of Preview bucket CORS. | **NOT VERIFIED** |
| Required Vercel Preview variables | Add these names at Preview scope with dedicated Preview values: `DATABASE_URL`, `JWT_SECRET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BUCKET`, `MEDIA_PUBLIC_URL`, `PRIVATE_MEDIA_BUCKET`. | Redacted Vercel environment-variable list showing each name has Preview scope. Owner confirms privately that the underlying values reference Preview resources and differ from Production. | Do not send or display values. Never copy Production secrets into Preview. | **MISSING** — The last redacted listing showed these names at Production scope only. |
| Preview admin credentials (optional) | If admin testing is needed, configure Preview-only `ADMIN_EMAIL` and `ADMIN_PASSWORD`. | Redacted scope listing; owner confirms credentials are unique to Preview. | Do not reuse or disclose Production credentials. | **OWNER ACTION REQUIRED** — Not present at Preview scope in the last listing. |
| Demo seeding | Set `SEED_DEMO=false` at Preview scope. Vercel code also disables the seed branch when `VERCEL === '1'`, but the explicit setting is still required. | Owner confirms in Vercel that the Preview value is `false`; report only the pass/fail result, not the value. | Do not enable seeding against any database containing real or Production data. | **MISSING** — No `SEED_DEMO` entry appeared in the last listing. |
| GTM isolation | Use a dedicated Preview GTM container, or obtain approval for an explicit code-level tracking-disable mechanism. Missing/invalid `GTM_ID` falls back to a built-in container. | Redacted evidence of a separate Preview container or documented approval for a disable mechanism. | Do not use the Production container in Preview. Consent defaults to denied, but accepting consent can load the configured/fallback container. | **NOT VERIFIED** — No Preview-specific `GTM_ID` or approved disable mechanism was found. |
| Sanitized Velluto export | Provide `slug`, `title`, `published` status, `summary`, `description`, verified public media references (`kind`, approved file/reference, position), intended publication approval, and expected canonical URL. | A sanitized export plus owner confirmation that content, media rights, and publication intent are verified. Canonical is expected to derive from the slug as `https://www.eaglebytes.in/project/velluto-soft-serve`. | Exclude user records, subscriber data, private archives, enquiries, credentials, source code, and private prompts. Do not import automatically. | **MISSING** — No sanitized owner export was supplied. |

## Velluto publication checks

Before any import is separately considered, confirm:

- The slug is route-safe and equals `velluto-soft-serve`.
- `published` reflects the owner’s explicit publication decision.
- The title has at least three characters.
- Summary and description together contain at least 40 characters of verified public content.
- Every media reference is available and approved for public display.
- The expected canonical is `https://www.eaglebytes.in/project/velluto-soft-serve`.
- The export contains none of the excluded private or personal information listed above.

These are review requirements only. This checklist does not authorize importing or changing project data.

## STOP condition

**STOP:** Do not connect to PostgreSQL or storage, initialize a schema, run migrations or seeds, import Velluto data, or deploy Preview until the Preview resources are positively identified through redacted evidence and the owner explicitly authorizes the next verification step. Never use Production credentials or data.
