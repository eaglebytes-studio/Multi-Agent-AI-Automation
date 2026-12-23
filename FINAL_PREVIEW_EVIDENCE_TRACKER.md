# EagleBytes Final Preview Evidence Tracker

**Tracker date:** 2026-12-20
**Scope:** evidence required before owner authorization of an isolated Preview deployment
**Current decision:** **BLOCKED — NOT READY FOR OWNER DEPLOYMENT REVIEW**

This tracker consolidates [FINAL_PREVIEW_BLOCKER_REGISTER.md](./FINAL_PREVIEW_BLOCKER_REGISTER.md), [PREVIEW_RELEASE_CANDIDATE_REVIEW.md](./PREVIEW_RELEASE_CANDIDATE_REVIEW.md), [PREVIEW_API_GTM_EXACT_HUNK_REVIEW.md](./PREVIEW_API_GTM_EXACT_HUNK_REVIEW.md), [PREVIEW_INFRASTRUCTURE_OWNER_HANDOFF.md](./PREVIEW_INFRASTRUCTURE_OWNER_HANDOFF.md), and [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md). Statuses describe evidence, not completed external configuration.

## Executive finding

The minimum mandatory infrastructure evidence is not complete. A dedicated Preview PostgreSQL resource, Preview public/private storage, separate credentials and URL/CORS evidence, Preview-scoped runtime variables, `SEED_DEMO=false`, and tracking isolation remain missing or unverified.

No report should describe Preview as READY for owner review merely because local helper tests pass or code hunks have been inspected. The permitted local code-review result is not infrastructure approval or deployed evidence.

## Consolidated evidence tracker

| # | Blocker / evidence item | Evidence available | Responsible party | Status | Acceptance criteria | Next action |
|---|---|---|---|---|---|---|
| 1 | Vercel project and repository identity | Prior redacted/metadata reports identify project `aarovia1/eaglebytes` and repository `eaglebytes-studio/eaglebytes`. | Owner/developer | **VERIFIED** | Current dashboard still confirms exact project/team, repository and root association; no similarly named project is used. | Owner reconfirms; no secret export. |
| 2 | Production branch remains `main` | Prior metadata reports identify `main` as Production Branch. | Owner | **VERIFIED** | Current project setting remains `main` and no candidate branch is mapped for implicit Production promotion. | Owner reconfirms through redacted setting metadata. |
| 3 | Intended current candidate Preview branch/deployment target | Only an old Ready Preview `e28caf6` on `measurement/seo-ga4-setup` is documented. No current candidate branch/commit/URL is identified. | Owner/developer | **NOT VERIFIED** | Exact non-Production branch/source/commit and Preview target are identified; no Production promotion mapping is implicated. | Developer proposes exact candidate; owner identifies intended Preview deployment target separately. |
| 4 | Preview environment-variable scope | Prior evidence: no Project-scoped Preview variables; required names absent. `DATABASE_URL` reconciled to Production scope only. | Owner | **OWNER ACTION REQUIRED** | Redacted name/scope list shows required Preview names and no unintended Shared inheritance. | Owner provides redacted Preview scope evidence; no values. |
| 5 | Dedicated Preview PostgreSQL | Resource existence and identity not established. | Owner/provider | **OWNER ACTION REQUIRED** | Redacted provider/resource identity proves a dedicated Preview resource or isolated branch, separated from Production and containing synthetic/approved sanitized data. | Owner identifies or provisions it and provides redacted evidence. |
| 6 | PostgreSQL SSL and pooled endpoint | No provider settings evidence. | Owner/provider | **OWNER ACTION REQUIRED** | Redacted settings show TLS/SSL enabled and approved pooled endpoint for the Preview resource. | Owner provides redacted settings evidence. |
| 7 | Preview `DATABASE_URL` | Prior metadata says Preview missing and Production-only. | Owner | **OWNER ACTION REQUIRED** | Separate Preview-scoped `DATABASE_URL` exists and privately points to the approved Preview resource; no Production URI reuse. | Owner sets/identifies scope and resource relationship, without sharing value. |
| 8 | Preview database cannot reach Production | No resource/credential separation evidence. | Owner/provider | **OWNER ACTION REQUIRED** | Independent Preview resource/branch and credential; owner-private confirmation no Production host/database reuse. | Provide redacted separation statement/resource identity. |
| 9 | Dedicated Preview public-media bucket | Existence and policy unverified. | Owner/provider | **OWNER ACTION REQUIRED** | Redacted bucket identity/public-read policy proves Preview-only public media bucket. | Owner identifies/provisions and provides redacted evidence. |
| 10 | Dedicated Preview private-archive bucket | Existence, privacy and distinctness unverified. | Owner/provider | **OWNER ACTION REQUIRED** | Separate non-public Preview bucket distinct from `MEDIA_BUCKET`. | Owner provides redacted identity/policy evidence. |
| 11 | Preview-only storage credentials | Credentials and scopes unverified. | Owner/provider | **OWNER ACTION REQUIRED** | Preview-only least-privilege credential/role is limited to Preview buckets and cannot access Production resources. | Owner provides redacted credential/role scope summary. |
| 12 | `MEDIA_PUBLIC_URL` mapping | No evidence mapping URL to Preview public bucket. | Owner | **OWNER ACTION REQUIRED** | HTTPS URL owner-privately maps to `MEDIA_BUCKET`/Preview public bucket. | Provide redacted URL/bucket mapping confirmation. |
| 13 | Preview bucket CORS | No CORS policy evidence. | Owner/provider | **OWNER ACTION REQUIRED** | Approved Preview origin(s), `PUT`, and `Content-Type`; no wildcard/Production origin unless separately approved. | Provide redacted CORS policy. |
| 14 | Separate Preview JWT | Scope/value separation unverified. | Owner | **OWNER ACTION REQUIRED** | Unique Preview `JWT_SECRET` meets application policy and is not Production reuse. | Owner confirms scope and private pass/fail. |
| 15 | `SEED_DEMO=false` | Prior reports list missing. | Owner | **OWNER ACTION REQUIRED** | Explicit Preview setting is false. | Owner provides pass/fail scope confirmation, not value. |
| 16 | Optional Preview admin credentials | Status depends on admin testing authorization. | Owner | **OWNER ACTION REQUIRED** if admin testing; otherwise **READY FOR REVIEW** to exclude | Preview-only unique credentials if testing approved, or explicit decision not to test admin. | Owner states approve/exclude and provides redacted scope if approved. |
| 17 | IndexNow absent/isolated from Preview | Prior metadata reported absent; no current candidate scope evidence. | Owner | **NOT VERIFIED** for current candidate | Recommended baseline: absent; no Production key/payload reuse if intentionally enabled. | Owner confirms redacted Preview scope. |
| 18 | Production Razorpay credentials excluded | Scope/enablement unverified. | Owner | **OWNER ACTION REQUIRED** | Production credentials absent and payments not unintentionally enabled. | Owner provides redacted scope/enablement confirmation; no payment calls. |
| 19 | Project API isolation fix — code review | [PREVIEW_API_GTM_EXACT_HUNK_REVIEW.md](./PREVIEW_API_GTM_EXACT_HUNK_REVIEW.md) reviewed P1/P2; helper tests passed. | Developer | **READY FOR REVIEW** hunk-wise | Exact hunk is applied to a clean candidate, no Production fallback, and deployment metadata behavior is specified. | Prepare exact hunk patch/diff and await isolated Preview runtime check. |
| 20 | Project API deployed behavior | No isolated Preview request/deployment verification. | Owner/developer | **NOT VERIFIED** | Deployed project SSR stays on Preview deployment and fail closed if metadata/host unavailable; no Production request. | Authorized isolated Preview deployment + non-mutating smoke test. |
| 21 | GTM fail-closed policy — code review | Exact hunk review and helper tests; local code suppresses Preview/non-production Vercel GTM. | Owner/developer | **READY FOR REVIEW** for fail-closed policy, with owner approval | Owner accepts Preview disablement or dedicated-container policy; exact hunks/bundle are reviewed. | Owner approves policy; developer prepares exact candidate hunks. |
| 22 | GTM dedicated container/no Production fallback — deployed | No deployed/container/destination evidence. | Owner | **OWNER ACTION REQUIRED** | Owner-approved dedicated container or explicit disablement; no Production container/builtin fallback or analytics destination. | Owner provides policy/container ownership evidence and later passive Preview check. |
| 23 | Candidate manifest consistency | Handoff and release/candidate reports consistently exclude broad 59-file branch, robots and unrelated work. Manifest remains proposed/hunk-only. | Developer/owner | **READY FOR REVIEW** | Exact candidate patch/diff uses only reviewed files/hunks and intended base; no whole mixed file or robots inclusion. | Developer prepares exact hunk-selected candidate diff for owner review. |
| 24 | Project API/GTM smoke test | `npm run test:preview-isolation` and syntax checks passed. | Developer | **VERIFIED** for helper unit/syntax scope | Helper tests remain part of candidate and pass exact candidate. | Re-run on exact candidate; do not treat as deployed proof. |
| 25 | Full build/safe candidate validation | Build not re-established for exact working tree/candidate; full SEO suite is unsafe for this task. | Developer | **DEVELOPER ACTION REQUIRED** | Exact candidate passes approved local build/static checks that do not initialize data or submit forms. | Run only owner-approved safe commands on exact candidate. |
| 26 | Contact redirect | Old Preview 404 historical; local redirect and `#start` source presence described. | Developer/owner | **NOT VERIFIED** deployed | Authorized non-submitting Preview GET confirms permanent redirect and destination. | Include reviewed hunk; verify after deployment authorization. |
| 27 | Dynamic sitemap | Old 500 historical; dynamic implementation present locally. | Developer/owner | **NOT VERIFIED** deployed | Valid canonical XML, public URLs only, private/API/noindex exclusions. | Verify after isolated backend/resources and deployment. |
| 28 | `llms.txt` | Old 500 historical; file/handler/bundle present in code. | Developer/owner | **NOT VERIFIED** deployed | HTTP success, plain text, owner-approved content. | Verify after backend/deployment; content approval required. |
| 29 | Homepage `/api/projects` and `/api/site-settings` | Old 500 observed; current runtime cause and candidate responses unverified. | Owner/developer | **NOT VERIFIED** | Isolated resources and non-mutating GET behavior return approved responses. | Post-configuration/deployment smoke test. |
| 30 | Tavola | Optional; old 500 and process provenance unresolved. | Developer/owner | **NOT VERIFIED** | If included: identified clean process and repeatable 02→03 interaction/assets/errors. | Decide scope; otherwise exclude. |
| 31 | Portfolio poster | Asset exists locally; old deployed failure not reproduced. | Developer/owner | **NOT VERIFIED** deployed | Exact asset URL returns successfully on authorized Preview. | Deployed asset check only if reported failure persists. |
| 32 | Sanitized Velluto/project data | Missing; optional unless project-detail/sitemap acceptance requires real project record. | Owner | **OWNER ACTION REQUIRED** if in scope | Sanitized approved public fields/media/publication decision, no private data or credentials. | Owner provides or scope explicitly uses approved synthetic fixture. |
| 33 | `public/robots.txt` | Existing unapproved worktree change is separate. | Owner | **OWNER ACTION REQUIRED** separately | Explicitly excluded unless owner separately approves policy. | Keep excluded; owner decides separately. |
| 34 | Explicit Preview deployment authorization | No authorization documented in these reports. | Owner | **OWNER ACTION REQUIRED** | Written authorization identifies candidate/Preview target and excludes Production/Promotion. | Owner provides separate written authorization. |
| 35 | Production remains untouched | No changes performed in this task/report set. | Owner/developer | **VERIFIED** as of read-only review | Deployment/smoke/verification causes no Production setting, data or promotion change. | Reconfirm after authorized Preview operation. |

## Minimum evidence needed to move to READY FOR OWNER REVIEW

The following is a tighter threshold than deployment authorization.

1. **Infrastructure isolation evidence:** redacted proof of dedicated Preview PostgreSQL, SSL/pooling, separate public/private buckets, Preview-only credentials, `MEDIA_PUBLIC_URL`, CORS, and resource separation.
2. **Preview environment scope:** redacted name/scope evidence for required variables; no unintended Shared/Production reuse.
3. **Runtime secret policy:** Preview JWT and `SEED_DEMO=false` evidence; admin policy explicit; IndexNow/Razorpay policy confirmed.
4. **Tracking policy:** owner approval of Preview fail closed or dedicated container ownership/evidence.
5. **Candidate code-review evidence:** exact hunk-selected candidate diff/manifest, not the 59-file branch or whole mixed files.
6. **Local candidate validation:** exact candidate helper tests and approved local build/static checks, as applicable.
7. **No robots/crawler policy bundle:** `public/robots.txt` remains explicitly excluded.

Deployment authorization and deployed smoke-test evidence are additional gates for actual deployment, and should not be represented as already satisfied for READY FOR OWNER REVIEW.

## Obsolete or downgraded blockers

- **Broad old-Preview route failures are not obsolete:** contact 404, old 500s, Tavola 500 and old GTM observations remain historical evidence, but they cannot be used as current deployed-candidate proof.
- **Old Ready Preview e28caf6 identity is historical**, not a current candidate or infrastructure verification.
- **Velluto is conditional**, not mandatory if project-detail/sitemap acceptance is not in the proposed candidate; it becomes mandatory if real project records/project-detail verification are in scope.
- **Tavola is optional**; it is not a minimum candidate blocker if explicitly excluded. The manifest already treats it separately.
- **Portfolio poster** is conditional on the reported deployed failure persisting; local asset existence does not establish delivery.
- **The 59-file branch is not obsolete:** it remains a release-scope risk and must not be pushed/used wholesale.
- **The old GTM fallback report** remains relevant as historical risk but is superseded for local code policy by the reviewed working-tree fail-closed hunk; deployed behavior remains unverified.

## Selective manifest consistency review

The requested reports are consistent on:

- Candidate is proposed/hunk-only, not approved for staging/deployment.
- Broad 59-file commits and unrelated redesign/demo/content changes are excluded.
- `public/robots.txt` is separate and excluded.
- Project route fix and GTM hunks are not deployed-verified.
- Infrastructure remains the P0 blocker.
- `scripts/seo-smoke-test.js` is unsafe as a wholesale candidate test and should not be run for this task.

One manifest correction is needed for precision: [SELECTIVE_PREVIEW_RELEASE_MANIFEST.md](./SELECTIVE_PREVIEW_RELEASE_MANIFEST.md) describes project-page fallback exclusions and GTM allow-list based on the earlier committed/working state. The exact hunk review identifies that the working-tree project origin helper, project call hunk and GTM hunks should be inventoried from the current worktree. A future candidate should be assembled from exact hunks, not by treating the manifest's proposed file list as an approved patch.

## Remaining blockers summary

1. Dedicated Preview database and storage isolation evidence.
2. Preview environment scopes and non-Production runtime credentials.
3. Preview JWT, `SEED_DEMO`, external integration and optional admin policy.
4. Preview tracking fail-closed/dedicated-container approval and deployed passive evidence.
5. Exact candidate patch/manifest and safe exact-candidate validation.
6. Deployment authorization and post-deployment smoke evidence.

The single next action is: obtain owner-provided redacted infrastructure/scope/evidence for items 1–4 and tracking policy, while developer preparation remains limited to an exact hunk-selected candidate manifest/diff for later owner review.

## Final safety confirmation

- No source files were modified.
- No Git staging/unstaging, commit, push or branch operation occurred.
- No Vercel, Neon, database, storage or Production configuration was changed.
- No secrets or environment values were disclosed.
- Existing worktree changes and `public/robots.txt` were preserved/excluded.
