'use client';

import * as React from 'react';
import CurvedLensCarousel from './ui/3d-curved-carousel';

const MAX_PROJECTS = 8;
const VIDEO_POSTER = '/media/video-poster-placeholder.svg';

function getProjectImage(project) {
  if (project.cover_url) return project.cover_url;
  if (project.cover?.optimization?.poster?.url) return project.cover.optimization.poster.url;
  if (project.cover?.kind === 'image' && project.cover.file) {
    return `/uploads/${encodeURIComponent(project.cover.file)}`;
  }
  return VIDEO_POSTER;
}

function toSlides(projects, fallback = false) {
  const featured = projects
    .filter((project) => project.featured)
    .sort((a, b) => (a.sort || 0) - (b.sort || 0) || b.id - a.id);
  const selected = (featured.length ? featured : projects.slice(0, 7)).slice(0, MAX_PROJECTS);

  return selected.map((project) => ({
    title: project.title,
    caption: project.summary || 'A project by EagleBytes.',
    image: getProjectImage(project),
    alt: `${project.title} project preview`,
    href: (fallback || project.fallback) && project.demo_url
      ? project.demo_url
      : project.slug
        ? `/project/${encodeURIComponent(project.slug)}`
        : ''
  }));
}

export default function HomeProjects() {
  const [slides, setSlides] = React.useState([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState('');

  React.useEffect(() => {
    let active = true;

    async function loadProjects() {
      try {
        const response = await fetch('/api/projects', { credentials: 'same-origin' });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok && payload.fallback !== true) {
          throw new Error(payload.error || 'Projects could not be loaded.');
        }
        if (!Array.isArray(payload.projects)) {
          throw new Error('The project service returned an invalid response.');
        }
        if (active) {
          setSlides(toSlides(payload.projects, payload.fallback === true));
        }
      } catch (loadError) {
        console.error('Homepage projects could not be loaded:', loadError);
        if (active) setError(loadError.message || 'Projects could not be loaded.');
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadProjects();
    return () => {
      active = false;
    };
  }, []);

  return (
    <section
      className="clc-showcase"
      id="work"
      aria-label="Selected work"
      style={slides.length ? { height: `${slides.length * 100}svh`, minHeight: '100svh' } : undefined}
    >
      {loading ? <p className="clc-showcase__state" role="status">Loading projects…</p> : null}
      {error ? <p className="clc-showcase__state" role="alert">Projects could not be loaded. {error}</p> : null}
      {!loading && !error && !slides.length ? <p className="clc-showcase__state">No published projects are available.</p> : null}
      {slides.length ? (
        <CurvedLensCarousel
          slides={slides}
          label="Featured projects"
          background="var(--bg)"
          ink="var(--fg)"
          height="100svh"
          className="clc-project-carousel"
          scrollDriven
        />
      ) : null}
    </section>
  );
}
