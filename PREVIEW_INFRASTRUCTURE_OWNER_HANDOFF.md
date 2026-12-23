# EagleBytes Preview Infrastructure Owner Handoff

**Handoff date:** 2026-12-20
**Scope:** owner evidence preparation for an isolated Vercel Preview
**Current status:** **BLOCKED**

This handoff summarizes what the owner must provide or confirm. It does not authorize provisioning, configuration changes, database/storage access, deployment, or Production access.

For status definitions:

- **VERIFIED:** prior read-only evidence is sufficiently specific.
- **NOT VERIFIED:** evidence is incomplete or unavailable.
- **BLOCKED:** a prerequisite prevents acceptance.
- **OWNER ACTION REQUIRED:** owner action or redacted evidence is required.

## Executive status

The project/deployment identity has prior verified metadata, but Preview infrastructure isolation is not established. Prior read-only checks found no Project-scoped Preview variables, and `DATABASE_URL` is Production-only in the reconciled report set; whether dedicated Preview PostgreSQL and object-storage resources already exist remains unknown.

API and GTM code fixes are technically reviewed locally, but their runtime behavior is not deployed-verified. Preview must remain BLOCKED until infrastructure evidence, candidate approval, environment confirmation, deployment authorization, and isolated smoke-test evidence are complete.

Primary references:

- [PREVIEW_RESOURCE_SETUP_STATUS.md](./PREVIEW_RESOURCE_SETUP_STATUS.md)
- [PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md](./PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md)
- [OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md](./OWNER_PREVIEW_CONFIGURATION_CHECKLIST.md)
- [PREVIEW_API_GTM_EXACT_HUNK_REVIEW.md](./PREVIEW_API_GTM_EXACT_HUNK_REVIEW.md)
- [PREVIEW_RELEASE_CANDIDATE_REVIEW.md](./PREVIEW_RELEASE_CANDIDATE_REVIEW.md)
- [FINAL_PREVIEW_BLOCKER_REGISTER.md](./FINAL_PREVIEW_BLOCKER_REGISTER.md)

## 1. Owner action checklist

### A. Vercel project and Git association

| Item | Owner action | Evidence required | Safe verification | Confidential information | Acceptance criteria | Status |
|---|---|---|---|---|---|---|
| Project identity | Confirm project `aarovia1/eaglebytes` and Git repository `eaglebytes-studio/eaglebytes`. | Redacted project/repository settings or owner confirmation showing both names. | Compare project, team/account, repository and root directory from dashboard metadata. | Account identifiers may be retained privately; do not share session cookies or access tokens. | Exact project and repository association is confirmed; no similarly named project is being used. | **VERIFIED** from prior metadata |
| Production branch | Confirm Production branch remains `main`; do not promote or modify settings. | Redacted Git/Production branch setting. | Compare repository default/linked branch and Vercel Production Branch. | No credentials. | Production Branch is `main` and no candidate branch is mapped to Production. | **VERIFIED** from prior metadata |
| Preview deployment branch/settings | Identify the intended non-Production Preview branch/source and deployment settings. Confirm no preview/development deployment is mapped to Production promotion or branch. | Redacted deployment row showing branch/commit/URL/type and project Git settings. | Read deployment metadata only; do not trigger or promote. | Deployment URLs are non-secret but may be treated as internal until owner approval. | Intended candidate branch/commit is non-Production and promotion is not configured as an implicit production operation. | **NOT VERIFIED** for a current candidate; old Ready Preview identity exists |
| Preview env scope | Export or screen the environment-variable name/scope list only. | Vercel environment page showing variable names and Preview scope. | Filter Preview/Development/Production separately; compare names/scopes. | Never share values, secret previews, URLs if sensitive, or full export files. | Required names exist only in approved scopes and no unintended Shared link is present. | **BLOCKED** — required Preview entries are missing |
| Production inheritance/nonreuse | Confirm Production-scoped variables are not reused or automatically linked into Preview unless separately intended and safe. | Redacted scope list and confirmation that no Shared variable is linked. | Check Project scope and Shared-variable status; privately compare resource identities. | Variable values/resource credentials. | Preview has dedicated values/resources or no secret fallback; no Production database/storage/GTM/payment secret reuse. | **OWNER ACTION REQUIRED** |

### B. PostgreSQL Preview

| Item | Owner action | Evidence required | Safe verification | Confidential information | Acceptance criteria | Status |
|---|---|---|---|---|---|---|
| Dedicated resource | Create or identify a dedicated Preview database/resource or isolated database branch, if owner-approved. | Redacted provider/resource name/identity and private owner confirmation of Production separation. | Review provider metadata only; do not connect or run queries. | Full connection string, host, username, password, URI parameters. | Preview resource is distinct from Production and contains only synthetic/approved sanitized data. | **NOT VERIFIED** |
| SSL/pooling | Configure provider-enforced SSL/TLS and the provider's pooled endpoint for Preview. | Redacted settings showing SSL enabled and pooled endpoint selected, tied to Preview resource. | Review settings screenshots/metadata with secrets omitted. | Pooled/direct hostnames if considered sensitive, credentials and URI. | SSL is enabled and application uses approved pooled endpoint. | **NOT VERIFIED** |
| DATABASE_URL scope | Add a separate Preview-scoped variable; do not copy/reuse Production. | Redacted Vercel name/scope row plus owner private confirmation of resource identity. | Confirm name and Preview scope only. | Variable value/full URI. | Preview `DATABASE_URL` is present at Preview scope and points to Preview resource. | **BLOCKED** — reconciled finding: Production-only, Preview missing |
| Production exclusion | Confirm the Preview resource/credential cannot reach or is not pointing to Production. | Provider identity/separation statement and redacted endpoint classification. | Owner-private comparison of resource projects/databases and credentials. | Any credential or URI. | Independent resource/branch and credential; no Production host/database reuse. | **NOT VERIFIED** |

### C. Object storage

| Item | Owner action | Evidence required | Safe verification | Confidential information | Acceptance criteria | Status |
|---|---|---|---|---|---|---|
| Public Preview media bucket | Identify/create a Preview-only public-media bucket. | Redacted bucket/resource identity and public-read policy. | Review bucket metadata/policy only. | Bucket credentials, signing secrets and signed URLs. | Public bucket is Preview-only and does not contain private/Production-only material. | **NOT VERIFIED** |
| Private Preview archive bucket | Identify/create a separate Preview-only non-public archive bucket. | Redacted resource identity and private policy; owner confirms it differs from public bucket. | Review distinct names/policies only. | Credentials and private object names/content. | `PRIVATE_MEDIA_BUCKET` is distinct from `MEDIA_BUCKET` and private/non-public. | **NOT VERIFIED** |
| Credentials | Create or assign least-privilege Preview-only credentials. | Credential/role name and scope summary, redacted. | Confirm permission is limited to Preview buckets/resources. | Access keys, secret keys, tokens, full policy exports. | Preview credentials cannot access Production resources and have only required bucket scope. | **NOT VERIFIED** |
| URL mapping | Set `MEDIA_PUBLIC_URL` and confirm its final path maps to `MEDIA_BUCKET`; use HTTPS. | Redacted/public base URL and bucket name mapping confirmation. | Owner checks URL/bucket correspondence privately or via public base metadata. | Signed URLs or secrets. | HTTPS URL resolves to the approved Preview public bucket/path and matches `MEDIA_BUCKET`. | **NOT VERIFIED** |
| CORS | Configure Preview buckets for approved Preview origin(s), `PUT`, and `Content-Type`. | Redacted CORS policy showing origin/method/header. | Review exact allowed origin; do not test against Production or wildcard. | Signed URLs/secrets. | Only approved Preview origin(s), `PUT`, `Content-Type`; no wildcard or Production origin unless separately owner-approved. | **NOT VERIFIED** |

### D. Environment variables and runtime secrets

| Item | Owner action | Evidence required | Safe verification | Confidential information | Acceptance criteria | Status |
|---|---|---|---|---|---|---|
| Required Preview names | Add Preview scope for `DATABASE_URL`, `JWT_SECRET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BUCKET`, `MEDIA_PUBLIC_URL`, `PRIVATE_MEDIA_BUCKET`. | Redacted Vercel name/scope list. | Filter Preview and compare name/scope only. | Values, hostnames, keys and credentials. | Required names are Preview-scoped and privately reference Preview resources. | **BLOCKED** — Preview entries missing |
| Separate JWT | Configure a unique Preview-only `JWT_SECRET` of the application-required length. | Scope list/name plus owner pass/fail confirmation. | Confirm scope and length policy privately. | Secret value. | Preview JWT is distinct and sufficient; Production secret is not reused. | **NOT VERIFIED** |
| `SEED_DEMO=false` | Set and confirm in Preview scope. | Redacted scope row and owner confirmation of boolean value without value disclosure. | Owner checks Preview setting; report pass/fail only. | No secret. | Explicit Preview setting is false. | **MISSING** |
| Admin credentials | If admin testing is authorized, configure unique Preview `ADMIN_EMAIL` and `ADMIN_PASSWORD`; otherwise leave absent. | Redacted scope names plus authorization decision. | Confirm scope only. | Email/password credentials. | Preview-only credentials are unique or admin testing is explicitly excluded. | **OWNER ACTION REQUIRED** |
| IndexNow | Ensure `INDEXNOW_KEY` is absent from Preview unless separately owner-approved and intentionally isolated. | Redacted Vercel scope list or owner confirmation. | Filter Preview only. | Key value. | Recommended baseline: absent. No Production key/payload reuse. | **NOT VERIFIED** (prior current metadata reported missing) |
| Razorpay | Exclude Production Razorpay credentials from Preview. If Preview payments are not intended, leave them absent/disabled. | Redacted scope/enablement confirmation and owner authorization. | Review names/scopes only; do not attempt payment calls. | Key IDs/secrets. | Production credentials absent; no payment flow enabled unintentionally. | **NOT VERIFIED** |

### E. Tracking isolation

| Item | Owner action | Evidence required | Safe verification | Confidential information | Acceptance criteria | Status |
|---|---|---|---|---|---|---|
| Fail-closed mechanism | Approve code-level Preview disablement or designate a dedicated non-Production container. | Owner approval statement or redacted dedicated-container identity and destination review. | Static candidate review plus passive deployed-page/network inspection. | Container/account configuration may remain private; do not share credentials. | Preview resolves GTM to empty with local mechanism; no unreviewed fallback. | **NOT VERIFIED** |
| No Production container | Confirm the Preview container/disabled code cannot load the Production container or built-in fallback. | Approved policy and candidate hunk reference; deployed passive check. | Inspect rendered markup/network destinations only; do not change consent or trigger events. | Container IDs should not be posted publicly if sensitive. | No request to Production GTM/Analytics destinations from Preview. | **NOT VERIFIED** |
| No Production analytics events | Confirm Preview tags/configuration do not send events to Production destinations. | Container tag/destination review and passive network evidence. | Browser should remain in denied/idle state; no analytics event should be intentionally sent. | Analytics IDs/configuration. | No Preview-to-Production analytics delivery observed. | **NOT VERIFIED** |

## 2. Evidence and confidentiality rules

Evidence should be redacted:

- Screenshot or text only of resource/provider name, environment names/scopes, SSL/pooling flags, bucket names/roles (redacted if sensitive), CORS allowed origin/method/header, and pass/fail confirmation.
- No full connection strings, usernames/passwords if considered sensitive, access keys, secret keys, tokens, signed URLs, private objects, session cookies or `.env` exports.
- Owner should confirm secret/resource identity privately and never paste values into chat/reports.
- If provider/UI cannot provide redacted evidence safely, owner can provide a signed/attested checklist stating pass/fail and resource separation without secret values.

Safe verification means read-only metadata review or passive browser inspection. It does not include database queries, schema initialization/migration/seed, storage access, form submission, payment calls, or analytics event generation.

## 3. Mandatory release gates

Preview is not eligible for deployment until all gates below are satisfied:

1. **Infrastructure isolation evidence received:** dedicated Preview database and storage evidence, separate credentials/URLs/CORS, and required variable scopes are approved.
2. **API and GTM fixes approved for the selective candidate:** exact hunk decisions in [PREVIEW_API_GTM_EXACT_HUNK_REVIEW.md](./PREVIEW_API_GTM_EXACT_HUNK_REVIEW.md) are accepted.
3. **Exact candidate manifest reviewed:** only reviewed hunks/files are included; broad 59-file or robots changes are excluded.
4. **Preview environment configuration confirmed:** scope and resource identity checked; no Production database/storage/analytics/payment secret reuse.
5. **Explicit owner authorization received for Preview deployment:** separate written approval identifies candidate and Preview-only target.
6. **Preview deployment and smoke tests verified:** only owner-authorized non-mutating checks are performed.
7. **Production remains untouched:** candidate deployment, smoke tests and configuration review cause no Production changes or Promotion.

Any gate failure keeps Preview BLOCKED.

## 4. Unresolved blockers

- Dedicated Preview PostgreSQL resource identity, SSL/pooling and non-Production credentials are not verified.
- Preview public/private buckets, credentials, `MEDIA_PUBLIC_URL`, and CORS are not verified.
- Required Preview Vercel variables are missing; `DATABASE_URL` remains Production-only.
- Preview JWT, `SEED_DEMO`, admin policy and external-integration exclusions require owner confirmation.
- Preview GTM/container isolation and no-Production-analytics evidence are not verified.
- API and GTM local fixes are not deployed-verified.
- Exact candidate hunk patch and owner deployment authorization do not exist in this task.
- Velluto sanitized data and publication approval remain optional/conditional for project-detail acceptance.

## 5. Recommended next action

The owner should first provide only redacted name/scope/separation evidence for Vercel Preview variables and the isolated database/storage resources, plus the tracking fail-closed approval. No resource or setting should be created or changed through this handoff. After review, obtain a separate exact candidate manifest and explicit Preview deployment authorization.

## Final safety confirmation

- No source files changed for this handoff.
- No existing worktree changes were discarded.
- No environment variables or infrastructure settings were changed.
- No database, storage or Production resource was accessed.
- No staging/unstaging occurred.
- No commit, push, branch creation or deployment occurred.
- No external configuration or Production system was modified.
