'use strict';

const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const sitePages = JSON.parse(fs.readFileSync(path.join(root, 'content', 'site-pages.json'), 'utf8'));
const seoPages = JSON.parse(fs.readFileSync(path.join(root, 'content', 'seo-page-content.json'), 'utf8'));
const servicePages = JSON.parse(fs.readFileSync(path.join(root, 'service-pages.json'), 'utf8')).pages;

function assertText(value, label) {
  if (typeof value !== 'string' || !value.trim()) throw new Error(`${label} must not be empty`);
}

function assertContentDate(value, label) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    throw new Error(`${label} must be a valid YYYY-MM-DD content date`);
  }
  const date = new Date(`${value}T00:00:00.000Z`);
  if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== value) {
    throw new Error(`${label} must be a valid YYYY-MM-DD content date`);
  }
}

function containsHeading(nodes, level) {
  return (nodes || []).some((node) => typeof node === 'object'
    && node
    && (node.tag === level || containsHeading(node.children, level)));
}

function validateImageAlt(nodes, route) {
  for (const node of nodes || []) {
    if (!node || typeof node !== 'object') continue;
    if (node.tag === 'img' && !Object.prototype.hasOwnProperty.call(node.attrs || {}, 'alt')) {
      throw new Error(`${route} contains an image without an alt attribute`);
    }
    validateImageAlt(node.children, route);
  }
}

function assertInternalPath(href, label) {
  if (typeof href !== 'string' || !href.startsWith('/') || href.startsWith('//')) {
    throw new Error(`${label} must be an internal absolute path`);
  }
}

function validate() {
  const coreRoutes = ['home', 'about', 'services', 'solutions', 'portfolio', 'pricing', 'privacy-policy', 'terms-of-service'];
  const seoRoutes = new Set(['services', 'solutions', 'portfolio', 'pricing']);
  const titles = new Map();
  const descriptions = new Map();

  for (const route of coreRoutes) {
    const page = sitePages[route];
    if (!page) throw new Error(`Missing site page content for ${route}`);
    assertText(page.title, `${route} title`);
    assertText(page.description, `${route} description`);
    assertContentDate(page.lastModified, `${route} lastModified`);
    if (seoRoutes.has(route)) {
      const content = seoPages[route];
      if (!content) throw new Error(`Missing server-rendered SEO content for ${route}`);
      assertText(content.heading, `${route} H1`);
      assertText(content.intro, `${route} introduction`);
    } else if (!containsHeading(page.content, 'h1')) {
      throw new Error(`${route} must include an H1 in its JSON markup`);
    }
    validateImageAlt(page.content, route);

    if (titles.has(page.title)) throw new Error(`Duplicate page title for ${route} and ${titles.get(page.title)}`);
    if (descriptions.has(page.description)) throw new Error(`Duplicate page description for ${route} and ${descriptions.get(page.description)}`);
    titles.set(page.title, route);
    descriptions.set(page.description, route);
  }

  for (const [index, industry] of (seoPages.solutions.industries || []).entries()) {
    assertText(industry.title, `solutions industry ${index + 1} title`);
    assertText(industry.description, `solutions industry ${index + 1} description`);
  }
  if (!seoPages.solutions.industries?.length) throw new Error('Solutions must contain at least one industry');
  for (const [index, item] of (seoPages.portfolio.links || []).entries()) {
    assertText(item.label, `portfolio link ${index + 1} label`);
    assertInternalPath(item.href, `Portfolio link ${index + 1}`);
  }
  if (!seoPages.portfolio.links?.length) throw new Error('Portfolio must contain at least one internal link');
  assertInternalPath(seoPages.pricing.portfolioLink?.href, 'Pricing portfolio link');
  for (const [index, item] of (seoPages.pricing.packages || []).entries()) {
    assertText(item.title, `pricing package ${index + 1} title`);
    assertText(item.price, `pricing package ${index + 1} price`);
    assertText(item.details, `pricing package ${index + 1} details`);
    assertText(item.message, `pricing package ${index + 1} enquiry message`);
  }
  if (!seoPages.pricing.packages?.length) throw new Error('Pricing must contain at least one package');

  for (const service of servicePages) {
    assertText(service.slug, 'service slug');
    if (!/^[a-z0-9-]+$/.test(service.slug)) throw new Error(`Invalid service slug: ${service.slug}`);
    assertText(service.name, `${service.slug} service name`);
    assertText(service.title, `${service.slug} title`);
    assertText(service.description, `${service.slug} description`);
    assertText(service.intro, `${service.slug} introduction`);
    assertContentDate(service.lastModified, `${service.slug} lastModified`);
    if (titles.has(service.title)) throw new Error(`Duplicate page title for service ${service.slug} and ${titles.get(service.title)}`);
    if (descriptions.has(service.description)) throw new Error(`Duplicate page description for service ${service.slug} and ${descriptions.get(service.description)}`);
    titles.set(service.title, service.slug);
    descriptions.set(service.description, service.slug);
  }

  return { coreRoutes: coreRoutes.length, serviceRoutes: servicePages.length };
}

if (require.main === module) {
  const result = validate();
  console.log(`SEO content is complete: ${result.coreRoutes} primary routes and ${result.serviceRoutes} service routes checked.`);
}

module.exports = { validate };
