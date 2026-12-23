# Next.js SEO Rendering Audit

> **Current status note (18 December 2026):** The earlier production verification did not match a fresh raw-HTML crawl: `/solutions`, `/portfolio`, and `/pricing` currently have no H1 in production HTML. The selected worktree contains SSR content for these routes and its local production build and HTML checks pass; no deployment has been made. See [SEO_AUDIT.md](./SEO_AUDIT.md).

**Status:** Deployed to production and verified
**Date:** 8 December 2026

## Architecture verified

- The site uses Next.js 16 App Router and React 19. `app/[[...slug]]/page.jsx` is the catch-all page renderer; `app/project/[slug]/page.jsx` handles project details.
- Stable marketing, legal, and service routes are prerendered as static HTML. Project details are rendered on demand from public project API data.
- Route metadata is returned through Next.js `generateMetadata`; the root layout sets the `metadataBase`. Route metadata includes title, description, canonical, robots, Open Graph, and Twitter values.
- Existing page content is JSON-backed: `content/site-pages.json` and `service-pages.json`. Supplemental page copy for the service directory, Solutions, Portfolio, and Pricing is in `content/seo-page-content.json`.
- `components/SiteMarkup.jsx` converts JSON nodes into React elements on the server. `components/ServiceLanding.jsx` server-renders specialist service pages.
- `components/SitePageEffects.jsx` loads the existing browser scripts after the server-rendered page. Client scripts continue to handle navigation, account state, portfolio filtering, project media, and other interactions.
- `server.js` retains the Node API, robots, sitemap, demo, and related endpoint responsibilities. `vercel.json` continues to route those endpoints to the Node function and leaves clean marketing routes to Next.js. Legacy `.html` redirects remain in the Next route.

## Initial finding and root cause

The original audit found empty JSON shells for Solutions, Portfolio, and Pricing. Their primary headings and copy were created in `public/site.js` after the browser loaded. The project route fetched metadata server-side but rendered its title, description, links, and media only after a client API request. The Services directory also depended on client rendering for its visible service overview.

The smallest safe fix was to keep Next.js as the page renderer, render route copy from JSON on the server, and have existing client handlers update only the interactive regions. Project pages now server-render a public-data whitelist and leave gallery/access-controlled content to the existing client enhancement.

## Route rendering matrix

| Route group | Rendering method | Initial HTML |
|---|---|---|
| Home, About, Privacy Policy, Terms of Service | Static generation; existing JSON via `SiteMarkup` | H1 and page content present |
| Services directory | Static generation; page copy plus service data | H1, introduction, service overview, and specialist-service links present |
| Solutions, Portfolio, Pricing | Static generation; JSON-backed `InitialSeoPage` | H1, introduction, and internal links present |
| 13 `/services/*` pages | Static generation via `ServiceLanding` | H1, introduction, service details, and internal links present |
| `/project/[slug]` | Request-time server rendering from public project API data | Project title, summary, description, and live/demo link present; media and access-controlled panels are client-enhanced |
| Account, Admin, Login, Register | Existing route shell and client interactions; noindex | Not treated as indexable marketing pages |

The production build reported the catch-all route as SSG for its generated paths and `/project/[slug]` as dynamic server-rendered.

## SEO metadata and safety

- The existing Metadata API implementation was preserved; no competing routing or metadata model was introduced.
- Project data passed to the client is explicitly limited to public fields. `source_code` and `prompt` are not copied into the initial project payload.
- Existing noindex handling for private routes, canonical URL construction, structured data, and legacy redirects were left intact.
- Solutions, Pricing, and Portfolio no longer replace the entire server-rendered `#app`. Services retains its SSR heading, intro, and directory while placing its existing interactive service overview in a dedicated region.
- Portfolio project cards and project media remain interactive client content; the page's primary copy and useful internal links are available without JavaScript.

## Remaining separate issue

The production sitemap still returns 21 URLs and no project URLs, despite the public API returning 10 projects. This implementation did not change `server.js`, sitemap generation, API behavior, or deployment configuration. Address project sitemap discovery separately before considering project-page discovery complete.

## References

- [app/[[...slug]]/page.jsx](./app/[[...slug]]/page.jsx)
- [app/project/[slug]/page.jsx](./app/project/[slug]/page.jsx)
- [components/InitialSeoPage.jsx](./components/InitialSeoPage.jsx)
- [components/SiteMarkup.jsx](./components/SiteMarkup.jsx)
- [components/SitePageEffects.jsx](./components/SitePageEffects.jsx)
- [content/seo-page-content.json](./content/seo-page-content.json)
- [service-pages.json](./service-pages.json)
