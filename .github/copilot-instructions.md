# EagleBytes Repository Instructions

- Project: EagleBytes, https://www.eaglebytes.in, Kolkata, West Bengal, India.
- Contact: +91 89101 56533 and hello@eaglebytes.in.
- Stack: Next.js 16 App Router, React 19, Node.js, PostgreSQL/SQLite, custom Node server, Vercel deployment.
- Commands: `npm run dev`, `npm run build`, `npm run start`, `npm run validate:seo-content`, `npm run test:seo`, `npm run test:seo:html`.
- Deployment: Vercel. Preserve `/api/:path*`, `/demo/:slug`, `/sitemap.xml`, `/robots.txt`, `/llms.txt`, upload, and serverless function rewrites.

## Non-negotiable SEO/AEO/GEO rules
- Every public page needs a unique 50-60 character title, 145-160 character description, strict canonical URL, Open Graph and Twitter metadata.
- Every public page needs exactly one meaningful H1, logical H2/H3 hierarchy, and a crawlable internal-link path.
- Keep canonical host `https://www.eaglebytes.in`. Never add duplicate title/meta/canonical values.
- Use reusable JSON-LD for Organization, ProfessionalService/LocalBusiness, WebSite, WebPage, Service, BreadcrumbList and service FAQ content.
- FAQ schema must match visible FAQ questions and answers verbatim. Prefer direct, answer-first FAQ responses.
- Every public route must be added to the dynamic sitemap inventory. Update public `llms.txt` with new public URLs and accurate service summaries.
- Preserve robots directives and AI crawler access. Do not block public content. Keep admin, account, login, register and API routes noindex or no-store at the appropriate layer.

## Analytics, privacy and trust
- Preserve the existing consent-gated analytics flow. GA4/GTM, phone, WhatsApp, email and form events must be allow-listed and must not send PII.
- Do not fabricate ratings, reviews, statistics, certifications, client outcomes or client case studies.
- Do not add placeholder disclaimers or claims that are not supported by visible project evidence.
- Preserve truthful capability, delivery, technology, timeline and support information.
- Security headers must preserve `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and appropriate `X-Frame-Options`.
