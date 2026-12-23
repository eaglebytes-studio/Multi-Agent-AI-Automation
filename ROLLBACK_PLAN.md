# EagleBytes rollback plan

## Current release state

Commit `d776ade` is live on the Render-backed site. The production `/api/projects` endpoint currently returns HTTP 500. A read-only connection using the configured Neon URL returned PostgreSQL `53000` with an account/project quota message, so quota exhaustion is the likely cause; no paid upgrade was made. Do not treat this as proof that the new application query is error-free until the database is available and the endpoint is retested.

The only approved Neon change was a Cache-Control metadata update on seven public video objects. Their Content-Length, MIME type and sampled byte ranges were verified unchanged. No database rows/schema or source video bytes were changed.

## If a Render regression is confirmed

1. In the Render service dashboard, redeploy the last known-good deployment. Confirm the production homepage, API, admin login, lead forms and public media behavior.
2. Before reverting code, distinguish a code regression from Neon quota exhaustion. The deployed page and media assets are responding; the project API currently fails while Neon reports quota exhaustion.
3. If code rollback is required, restore the previous Render deployment or revert only the relevant application commit. Do not reset the branch or roll back unrelated SEO/privacy/user changes.
4. Keep generated content-hashed assets during rollback; previous HTML/server versions will stop referencing them. Do not delete the original Neon objects.
5. Recheck homepage, `/api/projects`, one published project, `/robots.txt`, `/sitemap.xml`, media playback/ranges, forms, private route headers and consent-gated analytics.

## Neon cache metadata rollback

The seven source objects previously had no Cache-Control value. To undo the metadata-only update, self-copy each object with `MetadataDirective: REPLACE`, retain the current `ContentType`, other content metadata and tags, but omit `CacheControl`. Confirm HEAD no longer reports Cache-Control and range delivery remains intact. No source content or record rollback is needed.

## Future media migration

For any separately approved future content migration, leave original objects and records intact until new delivery is verified and the rollback window has passed. Roll back by repointing affected records to preserved originals through the existing authorized workflow; do not overwrite immutable objects or delete originals. This current deployment does not require such a migration.
