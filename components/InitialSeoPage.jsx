import seoPageContent from '../content/seo-page-content.json';
import serviceData from '../service-pages.json';
import projectFallback from '../published-projects-fallback.json';

function enquiryLink(message) {
  return `/?enquiry=${encodeURIComponent(message)}#start`;
}

function SolutionsPage() {
  const content = seoPageContent.solutions;
  return (
    <div className="wrap solutions-wrap" data-server-rendered-page="solutions">
      <header className="solutions-head">
        <p className="eyebrow">Industry solutions</p>
        <h1>{content.heading}</h1>
        <p className="lead">{content.intro}</p>
      </header>
      <section className="industry-grid" aria-label="Industries we serve">
        {content.industries.map(({ number, title, description }) => (
          <article className="industry-card" key={number}>
            <span className="industry-number">{number}</span>
            <h2>{title}</h2>
            <p>{description}</p>
            <a className="industry-link" href={enquiryLink(`I would like to discuss a project for the ${title} industry.`)}>
              Discuss your project →
            </a>
          </article>
        ))}
      </section>
      <div className="pcta">
        <a className="btn" href="/services">Explore services →</a>
        <a className="link" href="/#start">Start a project ↗</a>
      </div>
    </div>
  );
}

function ServicesPage() {
  const content = seoPageContent.services;
  return (
    <div className="wrap" data-server-rendered-page="services">
      <header className="pagehead">
        <h1>{content.heading}</h1>
      </header>
      <p className="lead">{content.intro}</p>
      <div id="services-interactive-top" />
      <section className="service-detail-links" aria-labelledby="service-detail-links-title">
        <h2 id="service-detail-links-title">{content.directoryHeading}</h2>
        <div className="service-link-grid">
          {serviceData.pages.map((service) => (
            <a className="service-link-card" href={`/services/${service.slug}`} key={service.slug}>
              <h3>{service.name}</h3>
              <p>{service.intro}</p>
              <span>View service details →</span>
            </a>
          ))}
        </div>
      </section>
      <div id="services-interactive-bottom" />
    </div>
  );
}

function PortfolioPage() {
  const content = seoPageContent.portfolio;
  return (
    <div className="wrap portfolio-wrap" data-server-rendered-page="portfolio">
      <header className="pagehead portfolio-head">
        <h1>{content.heading}</h1>
        <p>{content.intro}</p>
      </header>
      <div className="portfolio-seo-links">
        {content.links.map(({ href, label }) => (
          <a className={href === '/#start' ? 'btn' : 'link'} href={href} key={href}>{label}</a>
        ))}
      </div>
      <div id="portfolio-results">
        <p className="work-notice" id="portfolio-notice" role="status">Loading projects…</p>
        <div id="portfolio-filters" />
        <div className="grid" id="portfolio-grid">
          {projectFallback.map((project, index) => {
            const projectUrl = `/project/${project.slug}`;
            return (
              <article className="card portfolio-card" key={project.slug}>
                {project.cover_url && (
                  <a className="portfolio-cover" href={projectUrl} aria-label={`View ${project.title} project details`}>
                    <div className="box">
                      <img src={project.cover_url} alt={`${project.title} project preview`} loading="lazy" />
                    </div>
                  </a>
                )}
                <div className="portfolio-meta">
                  <div className="portfolio-copy">
                    <a className="portfolio-title" href={projectUrl}>
                      <small>{String(index + 1).padStart(2, '0')}</small>
                      <h2>{project.title}</h2>
                    </a>
                    <p>{project.summary || project.category || 'Website project'}</p>
                  </div>
                  <a className="portfolio-arrow" href={projectUrl} aria-label={`View ${project.title} project details`}>↗</a>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </div>
  );
}

function PricingPage() {
  const content = seoPageContent.pricing;
  return (
    <div className="wrap" data-server-rendered-page="pricing">
      <div className="pagehead">
        <h1>{content.heading}</h1>
      </div>
      <p className="lead">{content.intro}</p>
      <a className="link" href={content.portfolioLink.href}>{content.portfolioLink.label}</a>
      <div className="plans">
        {content.packages.map((item) => (
          <article className="plan" key={item.title}>
            <h2>{item.title}</h2>
            <div className="pr">{item.price}</div>
            <p className="muted">{item.details}</p>
            <a className="btn" href={enquiryLink(item.message)}>{item.cta}</a>
          </article>
        ))}
      </div>
      <p className="muted">{content.note}</p>
    </div>
  );
}

export default function InitialSeoPage({ route }) {
  if (route === 'services') return <ServicesPage />;
  if (route === 'solutions') return <SolutionsPage />;
  if (route === 'portfolio') return <PortfolioPage />;
  if (route === 'pricing') return <PricingPage />;
  return null;
}
