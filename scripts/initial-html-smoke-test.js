'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const sitePages = JSON.parse(fs.readFileSync(path.join(root, 'content', 'site-pages.json'), 'utf8'));
const seoPages = JSON.parse(fs.readFileSync(path.join(root, 'content', 'seo-page-content.json'), 'utf8'));
const servicePages = JSON.parse(fs.readFileSync(path.join(root, 'service-pages.json'), 'utf8')).pages;
const projectFallback = JSON.parse(fs.readFileSync(path.join(root, 'published-projects-fallback.json'), 'utf8'));
const baseUrl = process.env.SEO_BASE_URL;
const publicSiteUrl = (process.env.PUBLIC_SITE_URL || 'https://www.eaglebytes.in').replace(/\/$/, '');
const validatedRoutePaths = new Set();

if (!baseUrl) throw new Error('Set SEO_BASE_URL to the running production build URL');

function nodeText(node) {
  if (typeof node === 'string') return node;
  if (Array.isArray(node)) return node.map(nodeText).join('');
  if (!node || typeof node !== 'object') return '';
  return nodeText(node.children || []);
}

function findHeading(nodes) {
  for (const node of nodes || []) {
    if (node && typeof node === 'object' && node.tag === 'h1') return nodeText(node.children);
    if (node && typeof node === 'object') {
      const nested = findHeading(node.children);
      if (nested) return nested;
    }
  }
  return '';
}

function decodeHtml(value) {
  return value
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&#x27;|&apos;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>');
}

function attribute(tag, name) {
  const match = tag.match(new RegExp(`\\b${name}=(["'])(.*?)\\1`, 'i'));
  return match ? decodeHtml(match[2]) : '';
}

function metaContent(html, key, value) {
  const tag = [...html.matchAll(/<meta\b[^>]*>/gi)]
    .map((match) => match[0])
    .find((item) => attribute(item, key) === value);
  return tag ? attribute(tag, 'content') : '';
}

function contentText(html) {
  return decodeHtml(html.replace(/<script\b[\s\S]*?<\/script>|<style\b[\s\S]*?<\/style>/gi, '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim());
}

function assertHeadingStructure(html, routePath) {
  const markup = html.replace(/<script\b[\s\S]*?<\/script>|<style\b[\s\S]*?<\/style>/gi, '');
  const headings = [...markup.matchAll(/<h([1-6])\b([^>]*)>([\s\S]*?)<\/h\1>/gi)]
    .map((match) => ({
      level: Number(match[1]),
      attrs: match[2],
      text: contentText(match[3])
    }));
  const h1s = headings.filter((heading) => heading.level === 1);
  assert.equal(h1s.length, 1, `${routePath} should have exactly one H1`);
  assert.ok(h1s[0].text, `${routePath} H1 should be meaningful`);
  assert.doesNotMatch(h1s[0].attrs, /\baria-hidden\s*=\s*["']true["']/i, `${routePath} H1 should be available to assistive technology`);
  for (const heading of headings) {
    assert.ok(heading.text, `${routePath} H${heading.level} should not be empty`);
  }
  let hasH2 = false;
  for (const heading of headings) {
    if (heading.level === 2) hasH2 = true;
    if (heading.level === 3) {
      assert.ok(hasH2, `${routePath} should not use H3 before an H2`);
    }
  }
}

async function validateRoute({ path: routePath, title, description, heading, canonicalPath, expectedText }) {
  const response = await fetch(new URL(routePath, baseUrl), { redirect: 'manual' });
  assert.equal(response.status, 200, `${routePath} should return HTTP 200`);
  assert.doesNotMatch(response.headers.get('x-robots-tag') || '', /noindex/i, `${routePath} should not be noindex`);
  validatedRoutePaths.add(routePath);
  const html = await response.text();
  assertHeadingStructure(html, routePath);
  assert.doesNotMatch(html, /<meta\b[^>]*name=["'](?:robots|googlebot)["'][^>]*content=["'][^"']*noindex/i, `${routePath} should not be noindex`);
  const titleMatch = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  assert.ok(titleMatch, `${routePath} should contain a page title`);
  assert.equal(contentText(titleMatch[1]), title, `${routePath} should have the expected title`);
  assert.equal(metaContent(html, 'name', 'description'), description, `${routePath} should have the expected meta description`);
  assert.equal(metaContent(html, 'property', 'og:title'), title, `${routePath} should have an Open Graph title`);
  assert.equal(metaContent(html, 'property', 'og:description'), description, `${routePath} should have an Open Graph description`);
  assert.equal(metaContent(html, 'name', 'twitter:title'), title, `${routePath} should have a Twitter title`);
  assert.equal(metaContent(html, 'name', 'twitter:description'), description, `${routePath} should have a Twitter description`);
  const canonicalTag = [...html.matchAll(/<link\b[^>]*>/gi)]
    .map((match) => match[0])
    .find((tag) => attribute(tag, 'rel') === 'canonical');
  assert.ok(canonicalTag, `${routePath} should contain a canonical link`);
  assert.equal(attribute(canonicalTag, 'href'), `${publicSiteUrl}${canonicalPath}`, `${routePath} canonical should be correct`);

  const mainMatch = html.match(/<main\b[^>]*id="app"[^>]*>([\s\S]*?)<\/main>/i);
  assert.ok(mainMatch, `${routePath} should contain its main app region in initial HTML`);
  const main = mainMatch[1];
  const headings = [...main.matchAll(/<h1\b[^>]*>([\s\S]*?)<\/h1>/gi)]
    .map((match) => contentText(match[1]));
  assert.deepEqual(headings, [heading], `${routePath} should contain exactly one expected H1 in initial HTML`);
  const text = contentText(main);
  assert.ok(text.length >= 80, `${routePath} should contain meaningful main content in initial HTML`);
  if (expectedText) assert.ok(text.includes(expectedText), `${routePath} should include its expected introduction`);
  assert.match(main, /<a\b[^>]*href="\/[^/]/i, `${routePath} should contain an internal link in initial HTML`);
  if (routePath === '/portfolio') {
    const projectLinks = new Set([...main.matchAll(/<a\b[^>]*href="(\/project\/[\w-]+)"/gi)].map((match) => match[1]));
    for (const project of projectFallback) {
      assert.ok(projectLinks.has(`/project/${project.slug}`), `Portfolio should link to ${project.slug} in initial HTML`);
    }
  }
}

async function validateSitemapRoutes() {
  const response = await fetch(new URL('/sitemap.xml', baseUrl), { redirect: 'manual' });
  assert.equal(response.status, 200, '/sitemap.xml should return HTTP 200');
  assert.match(response.headers.get('content-type') || '', /application\/xml/i, '/sitemap.xml should be served as XML');
  const xml = await response.text();
  assert.match(xml, /^<\?xml\b/i, '/sitemap.xml should contain an XML declaration');
  const urls = [...xml.matchAll(/<loc>([\s\S]*?)<\/loc>/gi)]
    .map((match) => decodeHtml(match[1].trim()));
  assert.ok(urls.length, '/sitemap.xml should contain canonical URLs');
  assert.equal(new Set(urls).size, urls.length, '/sitemap.xml should not contain duplicate URLs');
  if (process.env.SEO_EXPECTED_SITEMAP_COUNT) {
    assert.equal(urls.length, Number(process.env.SEO_EXPECTED_SITEMAP_COUNT), 'sitemap should contain the expected number of URLs');
  }
  assert.doesNotMatch(xml, /<lastmod>/i, 'sitemap must omit unverified last-modified dates');

  const publicOrigin = new URL(publicSiteUrl).origin;
  const publicPaths = new Set();
  for (const location of urls) {
    const url = new URL(location);
    assert.equal(url.origin, publicOrigin, `${location} should use the canonical host`);
    assert.equal(url.search, '', `${location} should not contain a query string`);
    assert.equal(url.hash, '', `${location} should not contain a fragment`);
    assert.doesNotMatch(url.pathname, /^\/(?:admin|account|login|register|api)(?:\/|$)/i, `${location} should not be a private or API route`);
    assert.doesNotMatch(url.pathname, /\.(?:txt|xml)$/i, `${location} should be an HTML page`);
    assert.ok(!/contact/i.test(url.pathname), `${location} should not be a redirecting contact route`);
    publicPaths.add(url.pathname);

    if (validatedRoutePaths.has(url.pathname)) continue;
    const pageResponse = await fetch(new URL(url.pathname, baseUrl), { redirect: 'manual' });
    assert.equal(pageResponse.status, 200, `${url.pathname} in sitemap should not redirect or fail`);
    const html = await pageResponse.text();
    assert.match(pageResponse.headers.get('content-type') || '', /text\/html/i, `${url.pathname} should return HTML`);
    assertHeadingStructure(html, url.pathname);
    assert.doesNotMatch(html, /<meta\b[^>]*name=["'](?:robots|googlebot)["'][^>]*content=["'][^"']*noindex/i, `${url.pathname} should not be noindex`);
    assert.doesNotMatch(pageResponse.headers.get('x-robots-tag') || '', /noindex/i, `${url.pathname} should not be noindex`);
    const canonicalTag = [...html.matchAll(/<link\b[^>]*>/gi)]
      .map((match) => match[0])
      .find((tag) => attribute(tag, 'rel') === 'canonical');
    assert.ok(canonicalTag, `${url.pathname} should contain a canonical link`);
    assert.equal(attribute(canonicalTag, 'href'), location, `${url.pathname} should canonicalize to its sitemap URL`);
    if (url.pathname.startsWith('/project/')) {
      assert.doesNotMatch(html, /"source_code"\s*:|"prompt"\s*:/i, 'initial project HTML must not expose protected project fields');
    }
  }

  const expectedPaths = [
    '/',
    '/about',
    '/services',
    '/solutions',
    '/portfolio',
    '/pricing',
    '/privacy-policy',
    '/terms-of-service',
    ...servicePages.map((service) => `/services/${service.slug}`)
  ];
  for (const expectedPath of expectedPaths) {
    assert.ok(publicPaths.has(expectedPath), `${expectedPath} should be included in the sitemap`);
  }
  return urls.length;
}

async function main() {
  const contactResponse = await fetch(new URL('/contact', baseUrl), { redirect: 'manual' });
  assert.equal(contactResponse.status, 308, '/contact should permanently redirect to the homepage enquiry section');
  assert.equal(contactResponse.headers.get('location'), '/#start', '/contact should preserve the existing enquiry destination');

  const routes = [
    { path: '/', route: 'home', expectedText: 'Creative Design. Intelligent Technology.' },
    { path: '/about', route: 'about' },
    { path: '/services', route: 'services', expectedText: seoPages.services.intro },
    { path: '/solutions', route: 'solutions', expectedText: seoPages.solutions.intro },
    { path: '/portfolio', route: 'portfolio', expectedText: seoPages.portfolio.intro },
    { path: '/pricing', route: 'pricing', expectedText: seoPages.pricing.intro },
    { path: '/privacy-policy', route: 'privacy-policy' },
    { path: '/terms-of-service', route: 'terms-of-service' }
  ];

  for (const { path: routePath, route, expectedText } of routes) {
    const page = sitePages[route];
    await validateRoute({
      path: routePath,
      title: page.title,
      description: page.description,
      heading: seoPages[route]?.heading || findHeading(page.content),
      canonicalPath: routePath === '/' ? '' : routePath,
      expectedText
    });
  }

  for (const service of servicePages) {
    await validateRoute({
      path: `/services/${service.slug}`,
      title: service.title,
      description: service.description,
      heading: service.name,
      canonicalPath: `/services/${service.slug}`,
      expectedText: service.intro
    });
  }

  if (process.env.SEO_PROJECT_SLUG) {
    const slug = process.env.SEO_PROJECT_SLUG;
    const routePath = `/project/${encodeURIComponent(slug)}`;
    const response = await fetch(new URL(routePath, baseUrl), { redirect: 'manual' });
    assert.equal(response.status, 200, `${routePath} should return HTTP 200`);
    const html = await response.text();
    assert.match(html, /<main\b[^>]*id="app"[^>]*>[\s\S]*?data-server-rendered-page="project"/i);
    assert.match(html, /<h1\b[^>]*>[^<]+<\/h1>/i, `${routePath} should include a project H1 in initial HTML`);
    assert.match(html, /<meta\b[^>]*name="description"[^>]*content="[^"]+"/i);
    const canonicalTag = [...html.matchAll(/<link\b[^>]*>/gi)]
      .map((match) => match[0])
      .find((tag) => attribute(tag, 'rel') === 'canonical');
    assert.ok(canonicalTag, `${routePath} should contain a canonical link`);
    assert.equal(attribute(canonicalTag, 'href'), `${publicSiteUrl}${routePath}`);
    assert.doesNotMatch(html, /"source_code"\s*:|"prompt"\s*:/i, 'initial project HTML must not expose protected project fields');
  }

  const sitemapRouteCount = await validateSitemapRoutes();
  console.log(`Initial HTML heading, canonical, and sitemap checks passed for ${sitemapRouteCount} sitemap routes.`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
