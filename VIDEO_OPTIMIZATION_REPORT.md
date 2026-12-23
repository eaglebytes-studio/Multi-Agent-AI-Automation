# EagleBytes video optimization report

## Deployment and production evidence

Commit `d776ade` was pushed to `deploy/render-neon-r2` and is live on the Render-backed site. The production Chromium trace loaded one hashed desktop hero file (1,238,487 B body) at 1366 px or one mobile hero file (333,632 B body) at 390 px. Both requests returned HTTP 206 and immutable caching. No portfolio MP4 was requested during the test, but `/api/projects` returned HTTP 500, so production portfolio lazy-loading could not be verified.

With the user's approval, the seven public Neon source videos received a metadata-only Cache-Control update. Each now returns `Cache-Control: public, max-age=31536000, immutable` over HTTP. Each object returned 200 on HEAD with `Content-Type: video/mp4`; 32-byte range requests returned 206 with correct `Content-Range` and `Accept-Ranges`. Object HEAD checks preserved Content-Length and MIME type, and ranged GETs of bytes 0–65,535 matched the pre-update SHA-256. A metadata-only self-copy preserved available metadata and tags. No project/media row or video body was changed.

The production database API issue appears consistent with Neon quota exhaustion: a read-only connection using the configured Neon URL returned PostgreSQL code `53000` with an account/project quota message. Render logs were unavailable, so confirm the connection matches the service configuration. No paid upgrade was made. See [PERFORMANCE_REPORT.md](./PERFORMANCE_REPORT.md).

## Source-to-derivative inventory

Names and source byte counts come from the local source audit; derivative filenames and byte counts are from `public/media/optimized/manifest.json`.

| Neon source object | Original B | Desktop derivative (B) | Mobile derivative (B) | Poster B |
|---|---:|---|---|---:|
| `/uploads/553588c42fa27378c55eeb31.mp4` | 22,087,432 | `553588c42fa27378c55eeb31-desktop-c8dd0ccd04ed.mp4` (4,447,629) | `553588c42fa27378c55eeb31-mobile-c22a905f25e8.mp4` (1,549,976) | 37,108 |
| `/uploads/652b78cee6b4ca3bdf5b8527.mp4` | 21,493,370 | `652b78cee6b4ca3bdf5b8527-desktop-ba638eb35ef0.mp4` (3,808,931) | `652b78cee6b4ca3bdf5b8527-mobile-52b04ab12c9a.mp4` (1,332,131) | 61,310 |
| `/uploads/8a4ff8dafcd8c2230c3545b9.mp4` | 16,680,494 | `8a4ff8dafcd8c2230c3545b9-desktop-ec1c2e584d9c.mp4` (5,531,698) | `8a4ff8dafcd8c2230c3545b9-mobile-f7ff85b540cb.mp4` (2,055,508) | 33,744 |
| `/uploads/bc75578f1de65b8dbbcb3059.mp4` | 18,344,928 | `bc75578f1de65b8dbbcb3059-desktop-2e46ac3c98fa.mp4` (5,581,385) | `bc75578f1de65b8dbbcb3059-mobile-1b1af4effa66.mp4` (2,153,789) | 28,976 |
| `/uploads/d615b5d15ec1c505777f636e.mp4` | 15,252,412 | `d615b5d15ec1c505777f636e-desktop-f1f5dc571e06.mp4` (2,890,721) | `d615b5d15ec1c505777f636e-mobile-135940c47677.mp4` (1,045,052) | 34,392 |
| `/uploads/dded07f9866ce1f0c5deabbb.mp4` | 24,596,810 | `dded07f9866ce1f0c5deabbb-desktop-130081cdb5fb.mp4` (7,814,378) | `dded07f9866ce1f0c5deabbb-mobile-69aaafd12c5b.mp4` (3,008,205) | 36,652 |
| `/uploads/e9aea33791daf79189b3f6eb.mp4` | 7,847,248 | `e9aea33791daf79189b3f6eb-desktop-1a94bbab840d.mp4` (2,141,132) | `e9aea33791daf79189b3f6eb-mobile-86c5c445dcac.mp4` (859,700) | 29,682 |
| **Total** | **126,302,694** | **32,215,874** | **12,004,361** | **261,864** |

The desktop derivative set is 74.5% smaller and the mobile set is 90.5% smaller than the combined originals. A visitor should receive at most one responsive video variant per activated card, not both sets. These totals do not represent initial-page transfer; offscreen video URLs remain deferred.

## Encoding and poster method

The local `scripts/optimize-media.js` workflow uses FFmpeg/FFprobe. It reads a caller-supplied local input directory, probes each source, and writes a desktop H.264 MP4 capped at 1280x720, a mobile H.264 MP4 capped at 854x480, and a WebP poster. The encodes use libx264 CRF 26 (desktop) and CRF 29 (mobile), omit audio (`-an`), preserve aspect ratio, and use `+faststart`. The source videos were confirmed to have no audio streams. Two-second SSIM spot checks ranged from 0.96458–0.99164; this is a sample, not a full subjective review.

The original hero `public/media/hero.mp4` remains preserved. The homepage selects one hashed responsive file: desktop `public/media/hero-720p-61a7cf71d3b1.mp4` (1,238,487 B), mobile `public/media/hero-mobile-a80ed43f2fa4.mp4` (333,632 B), and `public/media/hero-poster-4d6250b3bf44.webp` (34,262 B). The original local hero file is 17,036,543 B.

Two legacy inline demo videos were extracted byte-for-byte to `public/demo/kolibri-studio/media/inline-867a45c0aade.mp4` (487,432 B) and `public/demo/pardus-studio/media/inline-70a8898d7d76.mp4` (481,976 B). The preparation script created 35 WebP posters for local demo MP4s. No WebM alternatives were added; H.264 MP4 provides broad compatibility without duplicating media formats.

## Loading and cache behavior

- Portfolio video URLs stay in `data-src`; a poster is shown before video activation.
- IntersectionObserver, user interaction, responsive selection, reduced-motion/data-saving settings, and playback coordination govern activation.
- The central video lifecycle pauses offscreen videos and limits simultaneous playback. Mobile selects the mobile derivative only.
- Content-hashed first-party derivatives are served with one-year immutable caching and byte ranges; MP4 is not gzip-compressed.
- New randomized public uploads receive immutable Cache-Control metadata. The seven audited existing source objects have now been updated and verified; no private/authenticated assets were changed.

## Safe media workflow

1. Keep originals and a checksum inventory; never encode in place or overwrite the source folder.
2. Obtain a local authorized source copy, then run `npm run optimize:media -- --input-dir "C:\path\to\source-videos"`. The script requires an explicit input directory outside the output tree and records source hashes and output sizes in the manifest.
3. Inspect the video and poster on desktop and mobile, compare hashes and manifest mappings, and run `npm run test:seo`.
4. The deployed application maps known Neon filenames to checked-in local derivatives without changing Neon rows. No Neon schema migration is required.
5. Any future content migration to new Neon objects remains separately reviewable: validate public access, MIME type, immutable cache metadata, HTTPS and ranges; update one record at a time; keep originals until a rollback window closes.

See [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md) and [ROLLBACK_PLAN.md](./ROLLBACK_PLAN.md) for operational steps. Exact asset paths and sizes are in [ASSET_INVENTORY.csv](./ASSET_INVENTORY.csv).
