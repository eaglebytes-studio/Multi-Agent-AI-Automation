# EagleBytes DATABASE_URL Discrepancy Report

**Audit date:** 2026-12-19

**Audit mode:** Read-only authenticated Vercel browser inspection

**Values accessed:** None

## 1. Finding

In the current Vercel Project environment-variable settings for `aarovia1/eaglebytes`, an exact name search finds `DATABASE_URL` in **Production** scope. It is not present in the Project’s **Preview** or **Development** scopes. The Project’s Shared tab reports no shared variables linked.

This resolves the discrepancy: the earlier Preview Infrastructure Readiness report’s “Production only” finding matches the current Vercel UI. The later Authenticated Preview Verification report incorrectly marked `DATABASE_URL` missing from Production because its visible-list inspection did not find the row. The variable’s value was never opened or displayed.

## 2. Current Vercel project identity

**Status: VERIFIED FROM METADATA ONLY**

- Vercel team/account scope: `aarovia1` (Aarovia)
- Project name and route: `eaglebytes` at `https://vercel.com/aarovia1/eaglebytes`
- Connected Git repository, visible in the project’s Git settings: `eaglebytes-studio/eaglebytes`
- The Vercel team project listing showed one exact project named `eaglebytes`. No second project with that exact name was visible in the listing.

Other Vercel teams or workspaces were not exhaustively inspected, so their project lists are **NOT VERIFIED**.

## 3. Project environment-variable scopes

The authenticated Vercel Project tab was filtered by scope and searched for the exact variable name `DATABASE_URL`. Only name-presence results are recorded:

| Scope | `DATABASE_URL` | Evidence |
|---|---|---|
| Production | **PRESENT** | Exact-name search returned a Project variable row with Production selected |
| Preview | **MISSING** | Exact-name search returned no Project variable row |
| Development | **MISSING** | Exact-name search returned no Project variable row |
| Shared variables linked to this project | **MISSING** | Shared tab displayed “No shared variables linked” |

No value, partial value, connection string, username, hostname, or credential was viewed or copied. The `.env` files were not inspected.

## 4. Comparison with previous audits

| Audit | Recorded finding | Comparison with current evidence |
|---|---|---|
| `PREVIEW_INFRASTRUCTURE_READINESS_REPORT.md` | `DATABASE_URL` is Production-scoped; missing at Preview scope | **Consistent** with current Vercel scope filters |
| `AUTHENTICATED_PREVIEW_VERIFICATION_REPORT.md` | `DATABASE_URL` missing from the current Production list and Preview list | The Production conclusion was a **false negative**; an exact-name search now finds the Production entry. The Preview conclusion remains consistent. |

The current Vercel project name, account scope, and linked Git repository match the project identified by the previous authenticated audit. The available evidence does not support a different-project explanation within the visible Aarovia team listing.

## 5. Possible explanations for the discrepancy

- **Incomplete visible-list inspection — plausible, unconfirmed.** The later report relied on the names visible in the list. An exact-name search finds `DATABASE_URL` even though it was not captured in that visible subset.
- **Different project — not supported by current evidence, but not fully ruled out across other workspaces.** The current project identity and repository match the earlier authenticated audit; only one exact `eaglebytes` project appeared in the visible Aarovia team listing.
- **Variable changed between audits — unconfirmed.** No environment-variable change history was inspected, so the current UI alone cannot establish whether the entry changed after an earlier snapshot.
- **Stale or incomplete earlier metadata — possible, unconfirmed.** The earlier infrastructure report and current browser evidence agree; the later report’s missing result appears to have come from an incomplete listing rather than an exact-name scope search.

## 6. Exact owner action required

No Vercel variable change is needed to resolve this reporting discrepancy. Treat `DATABASE_URL` as **Production-scoped only** based on current metadata. The owner should privately confirm that this Production setting is intended and identify the associated database using redacted provider metadata only.

If Preview requires a database, first identify and approve a dedicated Preview database. Only then should the owner decide whether to add a separate Preview-scoped variable. Do not copy or reuse the Production value. No Preview variable was added or changed during this audit.

## 7. Safety and stop condition

The inspection used only authenticated Vercel browser metadata and name/scope filters. No database connection, connectivity test, deployment, push, settings change, variable creation, or deletion was performed. No secret values were accessed or exposed.

**STOP:** Do not connect to PostgreSQL or initialize a schema. Any future Preview database verification requires the owner to identify the dedicated Preview resource and explicitly authorize that next step.
