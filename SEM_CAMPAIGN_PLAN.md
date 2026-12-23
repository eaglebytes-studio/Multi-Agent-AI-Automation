# SEM campaign readiness plan

**Status:** Planning only. No campaign is active, no ad account was changed and no spend or paid service was authorized.

## Campaign structure to consider

| Campaign group | Intent | Candidate landing page | Readiness gate |
|---|---|---|---|
| Website design | Business website design/development in Kolkata | `/services/website-design-development` | Confirm capacity, service area and current quote process |
| Custom software and CRM | Custom software / CRM development | `/services/custom-software-development`, `/services/crm-development` | Separate ad groups by intent; confirm discovery and delivery scope |
| E-commerce and mobile | E-commerce development / mobile app development | Corresponding specialist page | Confirm supported platforms, integrations and ownership |
| SEO and digital marketing | SEO services / digital marketing in Kolkata | `/services/seo-services`, `/services/digital-marketing` | Confirm offer, reporting method and no guaranteed rankings/leads |
| Healthcare and hospital software | Healthcare/hospital workflow software | Corresponding specialist page | Do not advertise until domain, privacy, security and compliance review are approved |

## Keyword and negative-keyword approach

- Start with tightly matched phrase/exact commercial-intent terms from `KEYWORD_MAPPING.md`; expand only from actual query reports.
- Separate branded queries from non-branded acquisition and review search terms weekly during any future pilot.
- Candidate negatives to review (not auto-apply): `jobs`, `careers`, `internship`, `course`, `tutorial`, `free template`, `open source`. Check each against the actual offer before excluding it.
- Avoid broad match or audience expansion until conversion measurement has been verified.

## Conversion and measurement requirements

- Define the qualified lead and owner of follow-up before launch.
- Use a successful server response as the conversion boundary; do not count a failed database write as a lead.
- Validate the GTM/GA4 event mapping, consent behavior, deduplication and data minimization in a test environment.
- Do not send names, email addresses, phone numbers, enquiry text or other PII to ad/analytics tags.
- Confirm landing-page, privacy-policy and contact fallback behavior before enabling conversion bidding.

## Spend approval gates

No budget is assumed. The business owner must approve a test budget, geography, dates, bidding limits and pause conditions in writing before any campaign is created or activated. Review search terms, lead quality and cost against the approved ceiling. This document does not authorize spending.
