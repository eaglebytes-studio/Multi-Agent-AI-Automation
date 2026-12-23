'use strict';

const VERCEL_DEPLOYMENT_HOST = /^(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+vercel\.app$/i;

function getProjectApiOrigin(environment = process.env) {
  const isVercel = environment.VERCEL === '1'
    || environment.VERCEL_ENV === 'preview'
    || environment.VERCEL_ENV === 'production'
    || typeof environment.VERCEL_URL === 'string';

  if (isVercel) {
    const deploymentHost = typeof environment.VERCEL_URL === 'string'
      ? environment.VERCEL_URL.trim()
      : '';

    return VERCEL_DEPLOYMENT_HOST.test(deploymentHost)
      ? `https://${deploymentHost.toLowerCase()}`
      : '';
  }

  if (typeof environment.BACKEND_URL === 'string' && environment.BACKEND_URL.trim()) {
    return environment.BACKEND_URL.trim().replace(/\/+$/, '');
  }

  return `http://127.0.0.1:${environment.BACKEND_PORT || '3001'}`;
}

module.exports = getProjectApiOrigin;
