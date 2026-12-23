# Render deployment guide

## Current release

Commit `d776ade` (“Optimize video delivery and technical SEO”) has been pushed to `deploy/render-neon-r2` and is live. Production serves the new hashed hero and optimized assets, and the static/SEO and media response checks passed.

One production blocker remains: `/api/projects` returns HTTP 500 and the live sitemap has no dynamic project URLs. A read-only connection using the configured Neon URL returned PostgreSQL `53000` with a quota-exceeded message. Render logs were unavailable to confirm the same failure source. No paid upgrade or database row/schema change was made; see [PERFORMANCE_REPORT.md](./PERFORMANCE_REPORT.md).

## Neon media cache status

With explicit approval, the seven public Neon video objects now have `Cache-Control: public, max-age=31536000, immutable`. HEAD and range requests verified `video/mp4`, unchanged Content-Length, HTTP 206 and correct range headers. Sampled source bytes were unchanged. No database rows or media content were changed, and optimized derivatives are served from the Render application assets.

## For subsequent application releases

1. Review the local diff and preserve user privacy-policy changes.
2. Use Node.js 22.13+ and run `npm run test:seo`, `node --check server.js`, syntax checks for changed scripts, and `git diff --check`.
3. Verify the intended Render branch is `deploy/render-neon-r2` and confirm Render's auto-deploy setting before pushing.
4. Ensure Render still has the required `DATABASE_URL`, six Neon Object Storage settings, `JWT_SECRET`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`. Never copy secret values into source files or logs.
5. Keep `INDEXNOW_KEY` optional; configure it through Render's environment UI only if enabled.
6. Confirm Cloudflare still points to the Render origin and HTTPS canonical `www` host.
7. Include the generated files under `public/media/optimized/`, `public/media/`, `public/fonts/`, and `public/demo/`; review [ASSET_INVENTORY.csv](./ASSET_INVENTORY.csv).

## Post-deploy checks

- `/robots.txt` and `/sitemap.xml`: HTTP 200, correct content types, current canonical URLs. Confirm the sitemap includes published projects once Neon queries work.
- Apex/HTTP requests redirect to `https://www.eaglebytes.in` with path/query preserved.
- Home, services, solutions, portfolio and a published project: canonical, metadata, structured data and indexability.
- `/admin`, `/account`, `/login`, `/register`: functionality preserved, `X-Robots-Tag: noindex,nofollow,noarchive`, `Cache-Control: no-store`; absent from sitemap.
- A nonexistent project returns 404/noindex.
- `/api/projects` returns the public project list, optimized variant metadata and noindex API headers. Do not mark the release healthy until this route and a published project page work.
- A public media URL: correct HTTPS, MIME type and byte ranges. Hashed hero/posters and optimized videos should have one-year immutable caching; an MP4 range request should return 206.
- In a clean desktop and mobile browser, capture initial first-party transfer separately from post-scroll transfer. Verify that only one responsive hero loads and project posters do not eagerly fetch every video. Check reduced motion/data-saving and video pause behavior.
- Verify response headers through Render and Cloudflare. CDN caching can differ from origin metadata.
- If IndexNow is configured, verify its key file and project mutation notifications without breaking admin actions.

Do not submit synthetic forms to production. Test quote/contact forms, CRM and admin functions in an isolated environment using safe test data. After Neon quota is resolved, resubmit the sitemap in Search Console and Bing Webmaster Tools and inspect dynamic project URLs.

## Neon media migration notes

No schema migration or content migration is needed for this release. The seven audited videos received a metadata-only cache update; original bytes and project references remain intact. Any future content migration must be a separate reviewed operation: upload new versioned objects with validated public access, MIME type, cache policy and range support; keep originals; update records through the existing admin workflow or an explicitly reviewed migration; and test rollback before cleanup. Do not use an unrestricted media proxy or expose storage credentials.
