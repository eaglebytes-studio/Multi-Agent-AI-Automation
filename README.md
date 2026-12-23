# Eaglebytes: website + web app (Next.js and Node.js)

The website is served by Next.js. The existing Node.js request handler continues to provide the API, authentication, admin, payments, uploads and demo routes.

**Website pages**
- `/` Home: interactive matrix hero, scrolling technology strip, what we do, scroll-driven project slider, how it works, "Tell us about your project" form
- `/services` Seven broad service sections with links to 13 static, search-accessible service pages
- `/about` Studio story, values, questions
- `/privacy-policy` Privacy practices and personal-data requests
- `/terms-of-service` Website, account, subscription and project terms
- `/portfolio` Filterable project grid (real projects from the database)
- `/project/<slug>` Project page: images/videos, description, live demo, source-code package enquiries and prompts for existing subscribers
- `/pricing` Source-code packages (enquiry-only), plus `/login`, `/register` and `/account`

**Admin dashboard: `/admin`**
- Stats, projects (create, edit, publish/draft, delete), image and video upload with progress, project link, source code and prompt
- Users and subscriptions (grant or revoke access)
- Enquiries: submissions are saved here when the database is available; if storage fails the form reports that clearly and offers the studio email as an alternative

Local development uses Node's built-in SQLite database and stores uploads in `uploads/`. Render deployment uses Neon PostgreSQL and Neon Object Storage for uploaded media. Vercel runs the same Node request handler as a serverless function and requires persistent PostgreSQL plus S3-compatible media storage.

## Run it
1. Install **Node.js 22.13+**.
2. Copy `.env.example` to `.env` and set `JWT_SECRET` (run `node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"`), `ADMIN_EMAIL`, `ADMIN_PASSWORD`.
3. `npm run dev`, then open http://localhost:3000 and http://localhost:3000/admin
4. On first start 6 sample projects are added unless `SEED_DEMO=false` is set.
5. For production, run `npm run build` followed by `npm start`. The Node API listens on loopback at port 3001 by default; Next.js serves the public port.

## Home page slider
The "Featured projects" slider reads published projects from the database every time the page loads:
- **Images or video**: the first image or video you upload for a project is its slider picture.
- **Video loading**: portfolio videos show WebP posters first. Homepage cards load a video only on hover; project pages load their selected video when visible. Sources are retained after first initialization, and only one video plays at a time.
- **Links**: a bundled demo opens from the slide; "Project details" opens the project page. An optional external project URL can also be added in Admin.
- **Control**: in Admin > Projects tick "Show on the home page slider" and set "Slider order" (lower numbers first). Up to 8 projects show. If none are ticked, the latest 7 are used.
- If there are no published projects, the slider shows an honest empty state.

## Live project demos
Project demo content is stored as JSON in `app/demo/content/` and rendered by the Node.js handler at `/demo/<slug>`; its styles, scripts and media remain in `public/demo/<slug>/`. The project API exposes a demo link only when matching converted page data exists. Demo documents receive a restrictive sandbox Content Security Policy: scripts can run for the preview, but the page has an isolated origin and cannot submit forms or connect to external services. Treat imported bundles as untrusted; keep project code and assets inside their own demo folder.

## Make it yours
- **Hero and branding**: the homepage uses the interactive matrix hero on a warm cream background. The technology strip below it scrolls continuously and respects reduced-motion preferences. Light and dark Eaglebytes logo variants are in `public/`.
- **Text, services, contact details**: main page content is in `content/site-pages.json`, services are in `service-pages.json` and `public/site.js` (`SVC`). Contact details appear in `content/site-pages.json` and `public/site.js`.
- **Service landing pages**: edit `service-pages.json`; Next.js and the Node.js fallback render routes, metadata and sitemap entries directly from this data. Run `npm run validate:service-pages` to validate it. No generated HTML files are needed.
- **Source-code package prices**: ₹1,599 for one website or ₹4,099 for any three; update the package entries in `public/site.js`.
- The subscription payment API and `PRICE_MONTHLY`/`PRICE_YEARLY` settings are retained for existing subscriptions, but new subscriptions are not offered on the website.

## Offline video workflow
- Run `npm run optimize:media -- --input-dir "C:\path\to\source-videos"` with FFmpeg and ffprobe installed. It creates 720p desktop and 480p mobile H.264 MP4s, WebP posters and a manifest under `public/media/optimized/`; it never overwrites source videos.
- The manifest maps existing media filenames to derivatives without changing Neon rows. The admin editor displays original and optimized sizes when a video has a matching manifest entry. Encoding is local/offline, never performed in the Render request path.
- Run `npm run prepare:demo-media` after changing demo content. It extracts inline MP4 data from converted JSON, creates WebP posters for local demo MP4s and updates their manifest. Demo video sources are deferred until needed.
- Review generated files and run `npm run test:seo` before deployment. Existing Neon objects are not migrated or rewritten by either command.

## Payments (Razorpay)
Add `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` to `.env`. Payments are verified on the server with a signed check before access is granted. `DEMO_PAYMENTS=true` gives free subscriptions for testing: **never enable it in production**. You can also grant access by hand in Admin > Users.

## Going live
- `render.yaml` configures a free Render web service. Connect the GitHub repository and create the service from the Blueprint.
- Create a Neon PostgreSQL project in a supported Object Storage region, then create an `eaglebytes-media` bucket with `public_read` access. Neon Free currently includes 5 GB of object storage per project; do not upgrade the Neon project if you require a strictly free deployment.
- Configure the Render environment with the Neon `DATABASE_URL`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BUCKET`, `MEDIA_PUBLIC_URL`, `ADMIN_EMAIL`, and a strong `ADMIN_PASSWORD`. Render generates `JWT_SECRET`.
- `MEDIA_PUBLIC_URL` is the Neon public object URL including the bucket name, for example `https://<branch-id>.storage.c-<N>.<region>.aws.neon.tech/eaglebytes-media`. The S3 endpoint and region are shown in Neon Object Storage settings. Keep storage credentials private; only the bucket's public-read objects are exposed.
- To migrate public portfolio data, configure the same Neon and storage variables in a local `.env`, start the app once to create the database schema, then run `npm run migrate:public`. This transfers only published project fields and their referenced media files from `data.db` and `uploads/`. It does not migrate user accounts, subscriptions, enquiries, private source code, or prompts. Do not commit `.env`, `data.db`, or `uploads/`.
- Render's free web service can sleep while idle. Neon Free includes limited database and object-storage quotas; monitor usage and do not upgrade the project if you require a strictly free deployment.
- For local self-hosting, serve behind HTTPS, set `NODE_ENV=production`, and back up `data.db` and `uploads/`.
- Enquiries are stored in the dashboard, not emailed. Check Admin > Enquiries regularly. If database persistence is unavailable, the form does not show success and offers the email contact as a fallback.

## SEO and performance checks
- `npm run test:seo` starts an isolated temporary copy of the app and checks robots/sitemap responses, database-outage behavior, privacy-safe SEO request diagnostics, public and private indexing headers, canonical redirects, project metadata, consent-gated analytics, media-manifest mapping, demo lazy sources, compression, cache validators and video byte ranges. It does not write to the configured production database.
- Consent-gated analytics events are limited to allow-listed interaction labels. They include no form field values and are sent only after optional analytics consent; verify configured GTM triggers and GA4 events separately after deployment.
- `robots.txt` is served by `server.js` from `public/robots.txt`; `sitemap.xml` is generated by `server.js`. Keep both on the application origin and verify they return HTTP 200 after a Render deploy.
- Static routes start independently of PostgreSQL initialization. The sitemap keeps published project paths from the last successful query in the current process; on a cold start with the database unavailable, it lists only checked-in public pages and demos rather than inventing project URLs.
- Public project lists have a checked-in snapshot of published card fields with static demos and verified static video-poster previews where available. When PostgreSQL is unavailable, the project API returns HTTP 503 with an explicit fallback marker; the home and portfolio pages display the saved cards with a notice and link to their available demos. The snapshot contains no source code, prompts, accounts, or enquiries. Refresh it from the local published-project database with `npm run export:public-fallback` when public project details change.
- Render app logs record structured diagnostics for `/`, `/robots.txt` and `/sitemap.xml`: path, method, status, host category, a user-agent hint and Cloudflare Ray ID when present. The application logger omits client IPs, full user-agent strings, cookies, referrers and query parameters; a user-agent hint alone does not verify a crawler.
- Public content pages are indexable. `/admin`, `/account`, `/login` and `/register` remain `noindex`/`no-store`; API responses are marked `noindex`. Do not add authentication to public pages or block their rendering assets in robots rules.
- Configure the optional `INDEXNOW_KEY` Render environment variable to enable the key-file endpoint and project create/update/delete URL notifications. Leave it unset to disable IndexNow.
- `vercel.json` routes the existing API and isolated demos to the Node serverless function; the Next.js app serves website pages. Vercel deployments require `DATABASE_URL`, the six `AWS_*`/media variables listed in `.env.example`, and `PRIVATE_MEDIA_BUCKET`; set `JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `GTM_ID`, `SEED_DEMO=false`, and any payment or IndexNow variables used by the live site in Vercel's Environment Variables. `VERCEL` is set by the platform. Never copy secrets into GitHub or this file.
- Connect Vercel to GitHub for deployments rather than uploading the project with the CLI on Hobby: the checked-in public assets total 136.58 MiB, above Vercel's 100 MB Hobby CLI source-upload limit. The largest individual public asset is 16.25 MiB.
- Reuse the current Neon database and public media bucket to preserve live projects and media. Configure `PRIVATE_MEDIA_BUCKET` as a separate non-public bucket for subscriber ZIP archives. Configure both storage buckets' CORS to allow `PUT` from the production and Vercel preview origins with the `Content-Type` request header; admin uploads use short-lived signed URLs to avoid Vercel's request-body limit. Existing archives stored in PostgreSQL remain downloadable.
- Deploy to a Vercel preview URL first and verify login, project and admin APIs, media uploads, subscriber ZIP downloads, contact submissions, the generated sitemap, and demo pages. Do not change the production DNS/domain until those checks pass. Keep the Render service available until Vercel is verified and the domain is serving correctly.
- `ASSET_INVENTORY.csv` records local public assets, the exact production video-object sizes, and generated desktop/mobile/poster sizes. Production PageSpeed results remain separate from local browser measurements until these changes are approved and deployed.

## Layout
```
app/[[...slug]]/page.jsx          Next.js routing and SEO for content/site-pages.json
content/site-pages.json           React-rendered content for the main website
app/demo/content/*.json           Converted demo page content rendered by Node.js
server.js                         Node API, auth, uploads, payments and demo routes
scripts/start-next.js             Starts Next.js and the loopback Node API together
public/site.js, home.js, lib.js   shared navigation/footer/page logic, home slider and form, helpers
public/site.css, style.css        website styles, app and admin styles
public/matrix-hero.css, matrix-hero.js  interactive homepage hero
public/demo/<slug>/               isolated project demo assets
data.db, uploads/                 created on first run
```
