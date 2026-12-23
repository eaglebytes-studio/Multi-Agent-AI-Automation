import { cache } from 'react';
import { notFound } from 'next/navigation';
import sitePages from '../../../content/site-pages.json';
import serviceData from '../../../service-pages.json';
import SitePage from '../../../components/SitePage';
import getGtmId from '../../../gtm-config.js';
import getProjectApiOrigin from '../../../project-api-origin.js';

const SITE_URL = 'https://www.eaglebytes.in';
const SERVICE_PAGES = serviceData.pages.map(({ slug: serviceSlug, name }) => ({
  slug: serviceSlug,
  name
}));

function jsonLd(value) {
  return JSON.stringify(value)
    .replace(/</g, '\\u003c')
    .replace(/>/g, '\\u003e')
    .replace(/&/g, '\\u0026');
}

function projectDescription(project) {
  let description = projectContent(project);
  if (description.length > 160) {
    const clipped = description.slice(0, 157);
    description = `${clipped.slice(0, clipped.lastIndexOf(' '))}...`;
  }
  return description;
}

function projectContent(project) {
  return [...new Set([project.summary, project.description]
    .map((value) => String(value || '').replace(/\s+/g, ' ').trim())
    .filter(Boolean))].join(' ');
}

function isIndexableProject(project) {
  return String(project.title || '').trim().length >= 3 && projectContent(project).length >= 40;
}

const getProject = cache(async (slug) => {
  if (!/^[\w-]+$/.test(slug)) return null;

  try {
    const apiOrigin = getProjectApiOrigin(process.env);
    if (!apiOrigin) {
      throw new Error('Vercel deployment URL is unavailable or invalid; refusing an external project API fallback');
    }
    const url = `${apiOrigin}/api/projects/${encodeURIComponent(slug)}`;
    const response = await fetch(url, { cache: 'no-store' });
    if (response.status === 404) return null;
    if (!response.ok) throw new Error(`Project metadata request failed with status ${response.status}`);
    const project = await response.json();
    const description = projectDescription(project);
    return {
      title: `${project.title} – EagleBytes`,
      description,
      indexable: isIndexableProject(project),
      category: project.category || '',
      initialProject: {
        slug: project.slug,
        title: project.title,
        category: project.category || '',
        summary: project.summary || '',
        description: project.description || '',
        live_url: project.live_url || '',
        demo_url: project.demo_url || '',
        media: Array.isArray(project.media) ? project.media : [],
        locked: project.locked !== false,
        has_source: Boolean(project.has_source),
        has_prompt: Boolean(project.has_prompt),
        has_archive: Boolean(project.has_archive)
      }
    };
  } catch (error) {
    console.error('Project metadata could not be loaded:', error);
    throw error;
  }
});

export async function generateMetadata({ params }) {
  const { slug } = await params;
  const project = await getProject(slug);
  if (!project) return { title: 'Page not found – EagleBytes', robots: { index: false, follow: false } };

  const canonicalUrl = `${SITE_URL}/project/${slug}`;
  const robots = project.indexable
    ? { index: true, follow: true, googleBot: { index: true, follow: true, maxImagePreview: 'large', maxSnippet: -1, maxVideoPreview: -1 } }
    : { index: false, follow: true, googleBot: { index: false, follow: true } };
  return {
    title: project.title,
    ...(project.description ? { description: project.description } : {}),
    alternates: { canonical: canonicalUrl },
    robots,
    openGraph: {
      type: 'article',
      locale: 'en_IN',
      url: canonicalUrl,
      title: project.title,
      ...(project.description ? { description: project.description } : {}),
      siteName: 'EagleBytes',
      images: [{ url: '/eaglebytes-logo-light.png', alt: 'EagleBytes web design and development studio' }]
    },
    twitter: {
      card: 'summary_large_image',
      title: project.title,
      ...(project.description ? { description: project.description } : {}),
      images: ['/eaglebytes-logo-light.png']
    }
  };
}

export default async function ProjectPage({ params }) {
  const { slug } = await params;
  const project = await getProject(slug);
  if (!project) notFound();

  const page = sitePages.project;
  const gtmId = getGtmId();
  const canonicalUrl = `${SITE_URL}/project/${slug}`;
  const organizationId = `${SITE_URL}/#organization`;
  const websiteId = `${SITE_URL}/#website`;
  const structuredData = project.indexable ? [
    {
      '@context': 'https://schema.org',
      '@type': 'Organization',
      '@id': organizationId,
      name: 'EagleBytes',
      url: SITE_URL,
      logo: { '@type': 'ImageObject', url: `${SITE_URL}/favicon.svg` },
      areaServed: [
        { '@type': 'City', name: 'Kolkata' },
        { '@type': 'AdministrativeArea', name: 'West Bengal' },
        { '@type': 'Country', name: 'India' }
      ],
      contactPoint: {
        telephone: '+91-89101-56533',
        email: 'hello@eaglebytes.in',
        contactType: 'customer service',
        areaServed: 'IN'
      }
    },
    {
      '@context': 'https://schema.org',
      '@type': 'WebSite',
      '@id': websiteId,
      name: 'EagleBytes',
      url: SITE_URL,
      publisher: { '@id': organizationId },
      inLanguage: 'en-IN'
    },
    {
      '@context': 'https://schema.org',
      '@type': 'WebPage',
      '@id': `${canonicalUrl}#webpage`,
      name: project.title,
      description: project.description,
      url: canonicalUrl,
      inLanguage: 'en-IN',
      isPartOf: { '@id': websiteId },
      about: project.category
        ? { '@type': 'CreativeWork', name: project.title, genre: project.category }
        : { '@id': organizationId }
    },
    {
      '@context': 'https://schema.org',
      '@type': 'BreadcrumbList',
      '@id': `${canonicalUrl}#breadcrumb`,
      itemListElement: [
        { '@type': 'ListItem', position: 1, name: 'Home', item: SITE_URL },
        { '@type': 'ListItem', position: 2, name: 'Portfolio', item: `${SITE_URL}/portfolio` },
        { '@type': 'ListItem', position: 3, name: project.title.replace(/ – EagleBytes$/, ''), item: canonicalUrl }
      ]
    }
  ] : [];

  return (
    <>
      {structuredData.map((schema, index) => (
        <script key={index} type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(schema) }} />
      ))}
      <SitePage
        page={page}
        servicePages={SERVICE_PAGES}
        gtmId={gtmId}
        initialProject={project.initialProject}
      >
        <>
          <nav id="nav" aria-label="Main" />
          <div id="drop" />
          <main id="app" className="pg">
            <div className="wrap">
              <div className="detail">
                <div>
                  <div className="view" id="project-media" aria-label={`${project.initialProject.title} project media`} />
                  <div className="thumbs" id="project-thumbs" />
                </div>
                <div className="info" data-server-rendered-page="project">
                  <a href="/portfolio" className="muted">← All projects</a>
                  <div className="cat" style={{ marginTop: 14 }}>{project.initialProject.category || 'Project'}</div>
                  <h1>{project.initialProject.title}</h1>
                  {project.initialProject.summary && <p className="muted">{project.initialProject.summary}</p>}
                  {project.initialProject.description && <div className="desc">{project.initialProject.description}</div>}
                  {project.initialProject.demo_url && (
                    <a className="btn" href={project.initialProject.demo_url} target="_blank" rel="noopener noreferrer">Open live demo ↗</a>
                  )}
                  {!project.initialProject.demo_url && project.initialProject.live_url && (
                    <a className="btn ghost" href={project.initialProject.live_url} target="_blank" rel="noopener noreferrer">Open live project ↗</a>
                  )}
                  <div id="project-access" />
                </div>
              </div>
            </div>
          </main>
          <footer id="foot" className="ft" />
        </>
      </SitePage>
    </>
  );
}
