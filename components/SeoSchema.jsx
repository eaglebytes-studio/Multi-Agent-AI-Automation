export function buildSeoSchemas({
  canonicalUrl,
  title,
  description,
  pathname,
  service,
  noIndex = false
}) {
  if (noIndex) return [];

  const siteUrl = 'https://www.eaglebytes.in';
  const organizationId = `${siteUrl}/#organization`;
  const localBusinessId = `${siteUrl}/#localbusiness`;
  const websiteId = `${siteUrl}/#website`;
  const schemas = [
    {
      '@context': 'https://schema.org',
      '@type': 'Organization',
      '@id': organizationId,
      name: 'EagleBytes',
      url: siteUrl,
      logo: { '@type': 'ImageObject', url: `${siteUrl}/favicon.svg` },
      email: 'hello@eaglebytes.in',
      telephone: '+91-89101-56533',
      areaServed: [
        { '@type': 'City', name: 'Kolkata' },
        { '@type': 'AdministrativeArea', name: 'West Bengal' },
        { '@type': 'Country', name: 'India' }
      ],
      contactPoint: {
        '@type': 'ContactPoint',
        telephone: '+91-89101-56533',
        email: 'hello@eaglebytes.in',
        contactType: 'customer service',
        areaServed: 'IN'
      }
    },
    {
      '@context': 'https://schema.org',
      '@type': 'ProfessionalService',
      '@id': localBusinessId,
      name: 'EagleBytes',
      url: siteUrl,
      image: `${siteUrl}/eaglebytes-logo-light.png`,
      email: 'hello@eaglebytes.in',
      telephone: '+91-89101-56533',
      address: {
        '@type': 'PostalAddress',
        addressLocality: 'Kolkata',
        addressRegion: 'West Bengal',
        addressCountry: 'IN'
      },
      areaServed: [
        { '@type': 'City', name: 'Kolkata' },
        { '@type': 'Country', name: 'India' }
      ],
      parentOrganization: { '@id': organizationId }
    },
    {
      '@context': 'https://schema.org',
      '@type': 'WebSite',
      '@id': websiteId,
      name: 'EagleBytes',
      url: siteUrl,
      publisher: { '@id': organizationId },
      inLanguage: 'en-IN'
    },
    {
      '@context': 'https://schema.org',
      '@type': 'WebPage',
      '@id': `${canonicalUrl}#webpage`,
      name: title,
      description,
      url: canonicalUrl,
      inLanguage: 'en-IN',
      isPartOf: { '@id': websiteId },
      about: service ? { '@id': `${canonicalUrl}#service` } : { '@id': organizationId }
    }
  ];

  if (pathname !== '/') {
    const breadcrumbs = [{ name: 'Home', url: siteUrl }];
    if (pathname.startsWith('/services/') || pathname === '/services') {
      breadcrumbs.push({ name: 'Services', url: `${siteUrl}/services` });
    }
    if (pathname !== '/services') {
      breadcrumbs.push({ name: service?.name || title, url: canonicalUrl });
    }
    schemas.push({
      '@context': 'https://schema.org',
      '@type': 'BreadcrumbList',
      '@id': `${canonicalUrl}#breadcrumb`,
      itemListElement: breadcrumbs.map((item, index) => ({
        '@type': 'ListItem',
        position: index + 1,
        name: item.name,
        item: item.url
      }))
    });
  }

  if (service) {
    schemas.push({
      '@context': 'https://schema.org',
      '@type': 'Service',
      '@id': `${canonicalUrl}#service`,
      name: service.name,
      serviceType: service.name,
      description: service.description,
      url: canonicalUrl,
      provider: { '@id': organizationId },
      areaServed: [{ '@type': 'City', name: 'Kolkata' }, { '@type': 'Country', name: 'India' }]
    });

    if (Array.isArray(service.faqs) && service.faqs.length) {
      schemas.push({
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        '@id': `${canonicalUrl}#faq`,
        mainEntity: service.faqs.map(({ question, answer }) => ({
          '@type': 'Question',
          name: question,
          acceptedAnswer: { '@type': 'Answer', text: answer }
        }))
      });
    }
  }

  return schemas;
}
