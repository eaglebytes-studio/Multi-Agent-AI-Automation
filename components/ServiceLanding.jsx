function ItemList({ title, items }) {
  return (
    <section className="service-detail-section">
      <h2>{title}</h2>
      <ul>
        {items.map((item) => <li key={item}>{item}</li>)}
      </ul>
    </section>
  );
}

export default function ServiceLanding({ service }) {
  const enquiry = `/?enquiry=${encodeURIComponent(`I would like to discuss ${service.name}. My requirements are: `)}#start`;

  return (
    <>
      <nav id="nav" aria-label="Main" />
      <div id="drop" />
      <main id="app" className="pg">
        <article className="wrap service-detail">
          <nav className="service-breadcrumb" aria-label="Breadcrumb">
            <a href="/">Home</a><span aria-hidden="true">/</span>
            <a href="/services">Services</a><span aria-hidden="true">/</span>
            <span aria-current="page">{service.name}</span>
          </nav>
          <header className="service-detail-head">
            <p className="eyebrow">EagleBytes services · Kolkata, India</p>
            <h1>{service.name}</h1>
            <p className="lead">{service.intro}</p>
            <a className="btn" href={enquiry}>Discuss your requirements ↗</a>
          </header>
          <section className="service-detail-section">
            <h2>When this service fits</h2>
            <p>{service.fit}</p>
          </section>
          <ItemList title="Problems we help clarify" items={service.challenges} />
          <ItemList title="What a scoped project may include" items={service.deliverables} />
          <ItemList title="How we work" items={service.process} />
          <section className="service-detail-section">
            <h2>Technology and scope</h2>
            <p>{service.technology}</p>
          </section>
          <section className="service-detail-section">
            <h2>Relevant work</h2>
            <p>
              Browse the <a href="/portfolio">current EagleBytes portfolio</a> for available design and build
              examples. EagleBytes plans each engagement around the client’s chosen scope, including the
              technology stack, review milestones, written timeline and post-launch support responsibilities.
            </p>
          </section>
          <section className="service-detail-section faq">
            <h2>Frequently asked questions</h2>
            {service.faqs.map(({ question, answer }) => (
              <details key={question}>
                <summary>{question}</summary>
                <p>{answer}</p>
              </details>
            ))}
          </section>
          <section className="pcta">
            <a className="btn" href={enquiry}>Request a written quote ↗</a>
            <a className="link" href="/services">All services →</a>
          </section>
        </article>
      </main>
      <footer id="foot" />
    </>
  );
}
