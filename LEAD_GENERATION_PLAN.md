# Lead generation plan

## Final local pre-release status

### Verified and completed locally

- The homepage enquiry UI and existing API submission flow remain in place. The local smoke test verifies successful test-only persistence and explicit error behavior when storage is unavailable.
- `/contact` returns HTTP 308 to `/#start` in the local production build; desktop/mobile checks confirmed the quote form remains visible without horizontal overflow.
- Custom analytics events send allow-listed event names only, not form values. The `enquiry` query is removed from the browser URL before the consent-gated GTM loader can start, while the form still receives its prefilled text.

### Implemented locally, not deployed

- The contact redirect, `/llms.txt`, privacy-safe enquiry-query handling, `contact_cta_click`, project metadata/indexability gate, and identity/schema changes have not been deployed.
- The current production form and measurement behavior were not retested in this local-only pass.

### Awaiting owner approval

- Deployment, production settings, GTM publishing, consent/privacy changes, and the unapproved four-rule `robots.txt` worktree difference.
- Do not infer analytics consent or owner approval from local tests.

### Requires production access

- Live contact/API submission and project-page checks; persisted Admin > Website settings; Google Search Console; GA4 read-only; and GTM Preview for container `GTM-T7KT6JZ8`.
- Event receipt, page-view configuration, and the active production tag configuration cannot be established from source code alone.

### Requires external measurement

- Search Console/GA4 traffic, rankings, event receipts, AI citations, PageSpeed/Lighthouse scores, and field Core Web Vitals have no new measurements in this audit. Previous PSI requests returned HTTP 429.
- Qualified-lead counts require an agreed qualification definition and verified attribution; no conversion or traffic statistics are claimed.

### Blockers and next actions

1. Obtain owner approval for the crawler policy and a separate deployment approval.
2. Resolve/verify project backend availability, then test production form persistence without sending test data to production.
3. Obtain Search Console, GA4 read-only and GTM Preview access; complete privacy/consent review and verify event receipt.
4. Define what qualifies as a lead before setting conversion reports or importing a primary conversion.

## Public identity and contact verification

The official brand is **EagleBytes** and the canonical website is `https://www.eaglebytes.in`. The current live site has used the capitalization “Eaglebytes”; the source updates to normalize it are not deployed. The live homepage lists `hello@eaglebytes.in`, `+91 89101 56533`, and Kolkata, West Bengal, India; the [About page](https://www.eaglebytes.in/about) identifies Kolkata as the studio base, while the [Services page](https://www.eaglebytes.in/services) describes service for businesses across India. These are website-published details, not independently verified legal-registration details.

The live `/contact` path returned 404 during the 19 December 2026 check. The worktree now adds a permanent `/contact` → `/#start` redirect, preserving the existing form submission flow; it is not deployed. The fresh local production build returned HTTP 308 to `/#start`; desktop and mobile browser checks confirmed the existing enquiry controls render without horizontal overflow. The local SEO smoke test passed an isolated enquiry-persistence assertion; no live enquiry was submitted. Existing source CTAs already link directly to the homepage enquiry section (including service-context parameters), so they remain unchanged. After owner-approved deployment, verify the redirect and form display at desktop and mobile sizes without submitting a real production enquiry. Do not add a different address, local office, social profile or contact channel without owner confirmation. The social profiles previously configured in source could not be tied to the business; code defaults/schema no longer claim them as official profiles. Persisted Admin > Website settings still require owner review because the production database was not inspected.

## Existing path

The homepage has a “Tell us about your project” form with name, email, optional phone/website, service choices, budget, timeline and a brief. Successful enquiries are stored in the Admin dashboard; they are not emailed. If database storage fails, the API returns an error and the form presents the email link rather than showing a false success. A hidden anti-spam field is checked before persistence. Existing email, phone and WhatsApp links remain available.

The source allow-list includes `form_start`, `form_submit`, `generate_lead`, `phone_click`, `whatsapp_click`, `email_click`, `portfolio_view`, `service_view`, and `contact_cta_click`. Custom events are consent-gated and send only the event name; the enquiry form values are not passed as event parameters. `form_start` is guarded to fire once per form instance. `form_submit` and `generate_lead` each fire once after a successful API response; configure only the intended primary conversion in GTM to avoid counting both as separate leads. Contact-link clicks use one delegated document listener.

`page_view` is not emitted by the custom analytics helper; its behavior depends on the GA4/GTM container. The application starts GTM only after analytics consent. The prefilled `enquiry` query is now copied into the existing form and removed from the page URL before GTM can load, reducing the risk that arbitrary enquiry text appears in GA4 page-location data. GTM Preview and GA4 read-only access are still required to confirm actual configuration, receipt, consent behavior and absence of PII. No consent behavior or GTM configuration was changed.

## Improvements to consider

1. Keep a clear quote CTA on home, services, solutions, portfolio and project pages, carrying service/project context into the existing form where possible.
2. Explain the next step near each CTA: enquiry review, written scope/price/timing, then a call if the prospect wants to proceed.
3. Use service-specific form selections and concise prompts; avoid adding mandatory fields that increase friction.
4. Establish an operational routine to review Admin > Enquiries daily and assign an owner for follow-up. The current system does not send an email alert.
5. Track funnel health using aggregate, consent-respecting analytics only after a privacy review. Add source attribution only with explicit approval of data handling and any required schema changes.
6. Test the form on mobile and with keyboard/screen-reader navigation; preserve inline error/success feedback.

## Not implemented yet

No CRM pipeline/source fields, durable duplicate detection, email notification, lead scoring or attribution fields were added. These require approved data retention/consent decisions and reliable Neon capacity before any schema change. No external CRM/email vendor or paid service was added.

## Constraints

- No Neon schema or data changes are included or authorized in this task.
- Do not add an external CRM, paid service or email provider without approval.
- Do not claim response-time or conversion improvements until measured.
- Analytics tags remain governed by the existing consent controls; do not bypass consent to improve attribution.
- No production tracking or event receipt was verified. Obtain privacy-owner approval before any consent or GTM change.
