'use strict';

const DEFAULT_GTM_ID = 'GTM-T7KT6JZ8';
const GTM_ID_PATTERN = /^GTM-[A-Z0-9]+$/;

function getGtmId(environment = process.env) {
  const configuredId = typeof environment.GTM_ID === 'string' && GTM_ID_PATTERN.test(environment.GTM_ID)
    ? environment.GTM_ID
    : '';
  const isVercel = environment.VERCEL === '1'
    || environment.VERCEL_ENV === 'preview'
    || environment.VERCEL_ENV === 'production'
    || typeof environment.VERCEL_URL === 'string';

  if (isVercel && environment.VERCEL_ENV !== 'production') {
    return '';
  }

  return configuredId || DEFAULT_GTM_ID;
}

module.exports = getGtmId;
