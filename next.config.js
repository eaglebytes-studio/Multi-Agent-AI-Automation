'use strict';

const backendPort = process.env.BACKEND_PORT || '3001';
const backendUrl = process.env.BACKEND_URL || `http://127.0.0.1:${backendPort}`;
const isVercel = process.env.VERCEL === '1';
const mediaOrigin = process.env.MEDIA_PUBLIC_URL ? new URL(process.env.MEDIA_PUBLIC_URL).origin : '';
const devScriptPolicy = process.env.NODE_ENV === 'development' ? " 'unsafe-eval'" : '';
const devConnectPolicy = process.env.NODE_ENV === 'development' ? ' ws: wss:' : '';
const contentSecurityPolicy = `default-src 'self'; script-src 'self' 'unsafe-inline'${devScriptPolicy} https://checkout.razorpay.com https://www.googletagmanager.com https://www.google-analytics.com; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data: blob: ${mediaOrigin} https://www.googletagmanager.com https://www.google-analytics.com https://*.google-analytics.com; media-src 'self' blob: ${mediaOrigin}; connect-src 'self'${devConnectPolicy} https://*.razorpay.com https://www.googletagmanager.com https://www.google-analytics.com https://*.google-analytics.com; frame-src https://api.razorpay.com https://www.googletagmanager.com; object-src 'none'; base-uri 'self'; form-action 'self'`;

module.exports = {
  turbopack: {
    root: process.cwd()
  },
  outputFileTracingIncludes: {
    '/*': ['./content/site-pages.json', './app/demo/content/*.json', './service-pages.json', './scripts/generate-service-pages.js']
  },
  async redirects() {
    return [{ source: '/contact', destination: '/#start', permanent: true }];
  },
  async rewrites() {
    if (isVercel) return [];
    return {
      beforeFiles: [
        { source: '/api/:path*', destination: `${backendUrl}/api/:path*` },
        { source: '/demo/:slug', destination: `${backendUrl}/demo/:slug` },
        { source: '/sitemap.xml', destination: `${backendUrl}/sitemap.xml` },
        { source: '/robots.txt', destination: `${backendUrl}/robots.txt` },
        { source: '/uploads/:file', destination: `${backendUrl}/uploads/:file` },
        { source: '/:key.txt', destination: `${backendUrl}/:key.txt` }
      ]
    };
  },
  async headers() {
    return [
      {
        source: '/((?!demo/).*)',
        headers: [
          { key: 'Content-Security-Policy', value: contentSecurityPolicy },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'Referrer-Policy', value: 'same-origin' }
        ]
      },
      {
        source: '/(admin|account|login|register)',
        headers: [
          { key: 'X-Robots-Tag', value: 'noindex,nofollow,noarchive' },
          { key: 'Cache-Control', value: 'no-store' }
        ]
      },
      {
        source: '/api/:path*',
        headers: [
          { key: 'X-Robots-Tag', value: 'noindex,nofollow,noarchive' },
          { key: 'Cache-Control', value: 'no-store' }
        ]
      },
      {
        source: '/demo/:path*',
        headers: [
          {
            key: 'Content-Security-Policy',
            value: "sandbox allow-scripts; default-src 'self' data: blob:; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'self'; form-action 'none'"
          },
          { key: 'Access-Control-Allow-Origin', value: '*' }
        ]
      }
    ];
  }
};
