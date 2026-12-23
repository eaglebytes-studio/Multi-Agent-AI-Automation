'use strict';

const assert = require('node:assert/strict');
const getGtmId = require('../gtm-config');
const getProjectApiOrigin = require('../project-api-origin');

const defaultGtmId = getGtmId({ VERCEL: '1', VERCEL_ENV: 'production' });

assert.equal(
  getProjectApiOrigin({
    VERCEL: '1',
    VERCEL_ENV: 'preview',
    VERCEL_URL: 'eaglebytes-git-preview-123.vercel.app',
    BACKEND_URL: 'https://www.eaglebytes.in'
  }),
  'https://eaglebytes-git-preview-123.vercel.app'
);
assert.equal(
  getProjectApiOrigin({ VERCEL: '1', BACKEND_URL: 'https://www.eaglebytes.in' }),
  ''
);
assert.equal(
  getProjectApiOrigin({ VERCEL_ENV: 'preview', BACKEND_URL: 'https://www.eaglebytes.in' }),
  ''
);
assert.equal(
  getProjectApiOrigin({ VERCEL: '1', VERCEL_URL: 'www.eaglebytes.in' }),
  ''
);
assert.equal(
  getProjectApiOrigin({ BACKEND_URL: 'http://127.0.0.1:3100/' }),
  'http://127.0.0.1:3100'
);
assert.equal(getProjectApiOrigin({}), 'http://127.0.0.1:3001');

assert.match(defaultGtmId, /^GTM-[A-Z0-9]+$/);
assert.equal(getGtmId({ VERCEL: '1', VERCEL_ENV: 'preview' }), '');
assert.equal(getGtmId({ VERCEL: '1', VERCEL_ENV: 'preview', GTM_ID: 'GTM-PREVIEW123' }), '');
assert.equal(getGtmId({ VERCEL: '1' }), '');
assert.equal(getGtmId({ VERCEL_URL: 'eaglebytes-preview.vercel.app', GTM_ID: 'GTM-PREVIEW123' }), '');
assert.equal(getGtmId({ VERCEL: '1', VERCEL_ENV: 'production' }), defaultGtmId);
assert.equal(getGtmId({ VERCEL: '1', VERCEL_ENV: 'production', GTM_ID: 'GTM-PROD123' }), 'GTM-PROD123');
assert.equal(getGtmId({}), defaultGtmId);

console.log('Preview isolation checks passed.');
