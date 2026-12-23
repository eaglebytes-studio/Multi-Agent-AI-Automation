'use strict';

const {vercelHandler}=require('../server');

const REWRITTEN_PATHS=[
  '/',
  '/about',
  '/services',
  '/solutions',
  '/privacy-policy',
  '/terms-of-service',
  '/portfolio',
  '/pricing',
  '/login',
  '/register',
  '/account',
  '/admin',
  '/sitemap.xml',
  '/robots.txt',
  '/__site-config.js'
];

function isAllowedPath(pathname){
  return REWRITTEN_PATHS.includes(pathname)||
    /^\/api\/[a-z0-9/_-]+$/i.test(pathname)||
    /^\/services\/[a-z0-9-]+$/i.test(pathname)||
    /^\/project\/[\w-]+$/i.test(pathname)||
    /^\/demo\/[\w-]+\/?$/i.test(pathname)||
    /^\/uploads\/[a-f0-9]{24}\.\w+$/i.test(pathname)||
    /^\/[a-z0-9-]+\.txt$/i.test(pathname)
}

module.exports=async function handler(req,res){
  const requestUrl=new URL(req.url,'http://vercel.local');
  const pathname=requestUrl.searchParams.get('__path');
  if(!pathname||!pathname.startsWith('/')||pathname.startsWith('//')||pathname.includes('\\')||!isAllowedPath(pathname)){
    res.writeHead(404,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store'});
    return res.end(JSON.stringify({error:'Not found'}))
  }
  requestUrl.searchParams.delete('__path');
  req.url=pathname+(requestUrl.search||'');
  return vercelHandler(req,res)
};
