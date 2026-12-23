import { notFound, permanentRedirect } from 'next/navigation';
import sitePages from '../../content/site-pages.json';
import serviceData from '../../service-pages.json';
import ServiceLanding from '../../components/ServiceLanding';
import SitePage from '../../components/SitePage';
import { buildSeoSchemas } from '../../components/SeoSchema';
import getGtmId from '../../gtm-config.js';

const SITE_URL = 'https://www.eaglebytes.in';
const getCanonicalUrl = pathname => pathname === '/' ? SITE_URL : `${SITE_URL}${pathname}`;
const SERVICE_PAGES = serviceData.pages;
const STATIC_ROUTES = [
  'about',
  'account',
  'admin',
  'login',
  'portfolio',
  'pricing',
  'privacy-policy',
  'register',
  'services',
  'solutions',
  'terms-of-service'
];
const SERVICE_SHELL = {
  title: '',
  description: '',
  bodyAttrs: { 'data-page': 'service-detail' },
  styles: ['/style.css', '/site.css'],
  scripts: ['/analytics.js', '/lib.js', '/site.js', '/interaction-guard.js'],
  inlineStyles: [],
  content: []
};
const SERVICE_LINKS = SERVICE_PAGES.map(({ slug, name }) => ({ slug, name }));

function routePath(slug = []) {
  return slug.join('/');
}

function getPage(slug = []) {
  const route = routePath(slug);
  if (route === '') return sitePages.home;
  if (slug.length === 2 && slug[0] === 'services') {
    return SERVICE_PAGES.find((service) => service.slug === slug[1]) || null;
  }
  if (slug.length !== 1 || slug[0] === 'project') return null;
  return sitePages[slug[0]] || null;
}

function jsonLd(value) {
  return JSON.stringify(value)
    .replace(/</g, '\\u003c')
    .replace(/>/g, '\\u003e')
    .replace(/&/g, '\\u0026');
}

function getSeoMetadata(page, slug) {
  const overrides = {
    '': ['Website & Software Development Kolkata | EagleBytes', 'EagleBytes builds websites, custom software and AI solutions for Kolkata and Indian businesses. Discuss your requirements and request a clear project quote.'],
    about: ['About EagleBytes | Kolkata Web & Software Studio in India', 'Meet EagleBytes, a Kolkata web and software studio building accessible websites, custom systems and digital growth solutions for businesses across India.'],
    services: ['Web & Software Services in Kolkata, India | EagleBytes', 'Explore EagleBytes website, software, CRM, automation and marketing services for Kolkata and Indian businesses. Request a written quote for your project.'],
    solutions: ['Digital Solutions for Indian Businesses | EagleBytes', 'Explore EagleBytes solutions for healthcare, finance, education, manufacturing, e-commerce and startups, with scope agreed after a practical discovery.'],
    portfolio: ['Website & Software Portfolio in Kolkata | EagleBytes', 'Browse EagleBytes website and software portfolio to review available project examples, demonstrations and source-code package options before starting.'],
    pricing: ['Website & Software Pricing in Kolkata | EagleBytes', 'Review EagleBytes website source-code packages and custom design and hosting options, then request a written quote for your exact requirements today.'],
    'privacy-policy': ['EagleBytes Privacy Policy | Data Use & Protection Details', 'Learn how EagleBytes collects, uses, protects and retains personal information when you browse our website, contact our team or use an account or service.'],
    'terms-of-service': ['EagleBytes Website Terms of Service | Use and Accounts', 'Read the terms for using the EagleBytes website, account, project library and subscriptions, and learn how custom studio engagements are agreed online.']
  };
  if (slug.length === 2 && slug[0] === 'services') {
    const serviceTitles = {
      'crm-development': 'CRM Software Development Company in Kolkata | EagleBytes',
      'ecommerce-development': 'E-commerce Development Company in Kolkata | EagleBytes',
      'ai-automation': 'AI Automation Services in Kolkata, India | EagleBytes',
      'digital-marketing': 'Digital Marketing Agency in Kolkata, India | EagleBytes',
      'seo-services': 'SEO Services Agency in Kolkata, India | EagleBytes',
      'mobile-app-development': 'Mobile App Development Company in Kolkata | EagleBytes'
    };
    return {
      title: serviceTitles[page.slug] || `${page.name} in Kolkata | EagleBytes`,
      description: page.description
    };
  }
  const override = overrides[slug.join('/')];
  return { title: override?.[0] || page.title, description: override?.[1] || page.description };
}

export async function generateStaticParams() {
  return [
    { slug: [] },
    ...STATIC_ROUTES.map((route) => ({ slug: [route] })),
    ...SERVICE_PAGES.map((service) => ({ slug: ['services', service.slug] }))
  ];
}

export async function generateMetadata({ params }) {
  const { slug = [] } = await params;
  const page = getPage(slug);
  if (!page) return { title: 'Page not found – EagleBytes', robots: { index: false, follow: false } };

  const { title, description } = getSeoMetadata(page, slug);
  const pathname = slug.length ? `/${slug.join('/')}` : '/';
  const canonicalUrl = getCanonicalUrl(pathname);
  const noIndex = ['admin', 'account', 'login', 'register'].includes(slug[0]);
  return {
    title,
    description,
    alternates: { canonical: canonicalUrl },
    robots: noIndex
      ? { index: false, follow: false, googleBot: { index: false, follow: false } }
      : {
          index: true,
          follow: true,
          googleBot: { index: true, follow: true, maxImagePreview: 'large', maxSnippet: -1, maxVideoPreview: -1 }
        },
    openGraph: {
      type: 'website',
      locale: 'en_IN',
      url: canonicalUrl,
      title,
      description,
      siteName: 'EagleBytes',
      images: [{ url: '/eaglebytes-logo-light.png', alt: 'EagleBytes web design and development studio' }]
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
      images: ['/eaglebytes-logo-light.png']
    }
  };
}

export default async function Page({ params, searchParams }) {
  const { slug = [] } = await params;
  const lastSegment = slug.at(-1);
  if (lastSegment?.toLowerCase().endsWith('.html')) {
    const cleanSlug = [...slug];
    cleanSlug[cleanSlug.length - 1] = lastSegment.replace(/\.html$/i, '');
    if (cleanSlug.at(-1)?.toLowerCase() === 'index') cleanSlug.pop();
    const query = await searchParams;
    const search = new URLSearchParams();
    for (const [key, value] of Object.entries(query || {})) {
      for (const item of Array.isArray(value) ? value : [value]) search.append(key, item);
    }
    const suffix = search.size ? `?${search}` : '';
    permanentRedirect(`${cleanSlug.length ? `/${cleanSlug.join('/')}` : '/'}${suffix}`);
  }
  const page = getPage(slug);
  if (!page) notFound();

  const servicePages = SERVICE_LINKS;
  const gtmId = getGtmId();
  const pathname = slug.length ? `/${slug.join('/')}` : '/';
  const { title, description } = getSeoMetadata(page, slug);
  const canonicalUrl = getCanonicalUrl(pathname);
  const noIndex = ['admin', 'account', 'login', 'register'].includes(slug[0]);
  const service = slug[0] === 'services' && slug.length > 1 ? page : null;
  const initialSeoRoute = ['services', 'solutions', 'portfolio', 'pricing'].includes(slug[0]) && slug.length === 1
    ? slug[0]
    : undefined;
  const structuredData = buildSeoSchemas({ canonicalUrl, title, description, pathname, service, noIndex });

  if (!noIndex && pathname === '/services') {
    structuredData.push({
      '@context': 'https://schema.org',
      '@type': 'ItemList',
      itemListElement: servicePages.map((item, index) => ({
        '@type': 'ListItem',
        position: index + 1,
        item: {
          '@type': 'Service',
          name: item.name,
          url: `${SITE_URL}/services/${item.slug}`,
          provider: { '@id': `${SITE_URL}/#organization` }
        }
      }))
    });
  }

  return (
    <>
      {structuredData.map((schema, index) => (
        <script key={index} type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(schema) }} />
      ))}
      <SitePage
        page={service ? SERVICE_SHELL : page}
        servicePages={servicePages}
        gtmId={gtmId}
        initialSeoRoute={initialSeoRoute}
      >
        {service ? <ServiceLanding service={service} /> : null}
      </SitePage>
    </>
  );
}
