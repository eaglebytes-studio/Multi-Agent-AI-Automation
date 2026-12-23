# Lead-generation implementation report

**Status:** Deployed to Render in commit `7287382`; no production lead was submitted
**Date:** 1 December 2026

## Current funnel

- Homepage enquiry captures name, email, optional phone/current website, selected services, budget, timeline and a project message.
- A successful API response is returned only after the enquiry insert succeeds. Enquiries appear in the existing Admin dashboard; they are not emailed.
- Existing email, phone and WhatsApp links remain available. No CRM vendor, email provider, paid API or database migration was introduced.

## Changes in this phase

- Added a hidden anti-spam field and reject non-empty values before database persistence.
- Changed contact database write failures to an explicit HTTP 503 with a clear message that the enquiry was not saved.
- Updated the browser form to show the failure and an email link; it does not display the success state on storage failure.
- Added allow-listed event labels for `form_start`, successful `form_submit`/`generate_lead`, `portfolio_view`, `service_view`, `whatsapp_click`, `phone_click` and `email_click`.
- Event labels are emitted only after optional analytics consent; no event parameters or form content are sent by the implementation. The privacy policy now discloses the behavior.

## Verification

`npm run test:seo` passed before deployment. Tests verify the analytics helper is blocked before consent and after withdrawal, rejects unapproved event names, sends only the event label, rejects the honeypot, and returns an explicit failure when simulated Neon writes fail. No production enquiry was submitted; production lead persistence and GTM/GA4 event receipt remain unverified.

This does not verify Render production persistence, actual email delivery, GTM container triggers or GA4 receipt. No real lead was submitted to production.

## Deferred until database/service review

- CRM pipeline/stage, assignment, source/UTM, consent and follow-up fields.
- Durable duplicate detection, lead scoring, email notifications and retention automation.
- Blog publishing or any other Neon schema change.

Neon quota must be resolved, backups and migration/rollback tested, and data retention/consent decisions approved before those items are designed. No lead should be described as captured unless the API confirms persistence.
