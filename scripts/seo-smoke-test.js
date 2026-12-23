'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const http=require('node:http');
const os=require('node:os');
const path=require('node:path');
const vm=require('node:vm');
const {spawn,spawnSync}=require('node:child_process');
const {DatabaseSync}=require('node:sqlite');

const root=path.resolve(__dirname,'..');
const getGtmId=require('../gtm-config');
const defaultGtmId=getGtmId({VERCEL_ENV:'production'});
assert.match(defaultGtmId,/^GTM-[A-Z0-9]+$/);
assert.equal(getGtmId({VERCEL_ENV:'preview'}),'','Preview must not fall back to the default GTM container');
assert.equal(getGtmId({VERCEL_ENV:'preview',GTM_ID:defaultGtmId}),'','Preview must reject the default GTM container even when explicitly configured');
assert.equal(getGtmId({VERCEL_ENV:'preview',GTM_ID:'not-a-container'}),'','Preview must ignore invalid container configuration');
assert.equal(getGtmId({VERCEL:'1',VERCEL_ENV:'preview',GTM_ID:'GTM-PREVIEW123'}),'','Preview must not load a container without verified isolation');
assert.equal(getGtmId({VERCEL:'1',GTM_ID:'GTM-PREVIEW123'}),'','Unknown Vercel environments must fail closed');
assert.equal(getGtmId({VERCEL:'1',VERCEL_ENV:'production'}),defaultGtmId,'Production must retain its existing fallback');
const serviceGenerator=require('./generate-service-pages');
const seoContentValidator=require('./validate-seo-content');
const demoSlugs=fs.readdirSync(path.join(root,'app','demo','content'))
  .filter(name=>name.endsWith('.json'))
  .map(name=>path.basename(name,'.json'))
  .sort();
const sitePages=JSON.parse(fs.readFileSync(path.join(root,'content','site-pages.json'),'utf8'));
const serviceData=JSON.parse(fs.readFileSync(path.join(root,'service-pages.json'),'utf8'));
const demoPageData=new Map(demoSlugs.map(slug=>[slug,JSON.parse(fs.readFileSync(path.join(root,'app','demo','content',`${slug}.json`),'utf8'))]));
const temporaryDemoSlug='lazy-media-smoke';
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'eaglebytes-seo-test-'));
const portServer=http.createServer();
const request=(port,url,headers={})=>new Promise((resolve,reject)=>{
  const req=http.request({hostname:'127.0.0.1',port,path:url,headers},res=>{
    const chunks=[];res.on('data',chunk=>chunks.push(chunk));res.on('end',()=>{const body=Buffer.concat(chunks);resolve({status:res.statusCode,headers:res.headers,body:body.toString('utf8'),bytes:body.length})});
  });
  req.setTimeout(5000,()=>req.destroy(new Error(`Request timed out: ${url}`)));
  req.on('error',reject);req.end();
});
const postJson=(port,url,value,headers={})=>new Promise((resolve,reject)=>{
  const body=JSON.stringify(value);
  const req=http.request({hostname:'127.0.0.1',port,path:url,method:'POST',headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(body),...headers}},res=>{
    const chunks=[];res.on('data',chunk=>chunks.push(chunk));res.on('end',()=>{const responseBody=Buffer.concat(chunks);resolve({status:res.statusCode,headers:res.headers,body:responseBody.toString('utf8'),bytes:responseBody.length})});
  });
  req.setTimeout(5000,()=>req.destroy(new Error(`Request timed out: ${url}`)));
  req.on('error',reject);req.end(body);
});
const putJson=(port,url,value,headers={})=>new Promise((resolve,reject)=>{
  const body=JSON.stringify(value);
  const req=http.request({hostname:'127.0.0.1',port,path:url,method:'PUT',headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(body),...headers}},res=>{
    const chunks=[];res.on('data',chunk=>chunks.push(chunk));res.on('end',()=>{const responseBody=Buffer.concat(chunks);resolve({status:res.statusCode,headers:res.headers,body:responseBody.toString('utf8'),bytes:responseBody.length})});
  });
  req.setTimeout(5000,()=>req.destroy(new Error(`Request timed out: ${url}`)));
  req.on('error',reject);req.end(body);
});
const putBinary=(port,url,value,headers={})=>new Promise((resolve,reject)=>{
  const req=http.request({hostname:'127.0.0.1',port,path:url,method:'PUT',headers:{'Content-Type':'application/zip','Content-Length':value.length,...headers}},res=>{
    const chunks=[];res.on('data',chunk=>chunks.push(chunk));res.on('end',()=>{const body=Buffer.concat(chunks);resolve({status:res.statusCode,headers:res.headers,body,bytes:body.length})});
  });
  req.setTimeout(5000,()=>req.destroy(new Error(`Request timed out: ${url}`)));
  req.on('error',reject);req.end(value);
});
const getPort=()=>new Promise((resolve,reject)=>{portServer.once('error',reject);portServer.listen(0,'127.0.0.1',()=>{const port=portServer.address().port;portServer.close(error=>error?reject(error):resolve(port))})});
const findHtmlFiles=dir=>fs.readdirSync(dir,{withFileTypes:true}).flatMap(entry=>{
  const file=path.join(dir,entry.name);
  return entry.isDirectory()?findHtmlFiles(file):entry.isFile()&&entry.name.toLowerCase().endsWith('.html')?[file]:[];
});
const sitemapLocations=xml=>{
  const rootMatch=xml.match(/^<\?xml version="1\.0" encoding="UTF-8"\?>\s*<urlset xmlns="http:\/\/www\.sitemaps\.org\/schemas\/sitemap\/0\.9">([\s\S]*)<\/urlset>\s*$/);
  assert.ok(rootMatch,'sitemap must be a complete XML document with the sitemap namespace');
  const body=rootMatch[1];
  const urlNodes=[...body.matchAll(/<url>([\s\S]*?)<\/url>/g)];
  assert.ok(urlNodes.length,'sitemap must contain URL elements');
  assert.equal(body.replace(/<url>[\s\S]*?<\/url>/g,'').trim(),'','sitemap must not contain malformed URL elements or text');
  return urlNodes.map(([,node])=>{
    const match=node.trim().match(/^<loc>([^<>]*)<\/loc>(?:<lastmod>\d{4}-\d{2}-\d{2}<\/lastmod>)?(?:<changefreq>(?:always|hourly|daily|weekly|monthly|yearly|never)<\/changefreq>)?(?:<priority>(?:0(?:\.\d+)?|1(?:\.0+)?)<\/priority>)?$/);
    assert.ok(match,'each sitemap URL element must contain one well-formed location and valid optional metadata');
    assert.doesNotMatch(match[1],/&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-f]+;)/i,'sitemap locations must use valid XML entities');
    return match[1];
  });
};
const collectOutput=child=>{
  const chunks=[];
  child.stdout.on('data',chunk=>chunks.push(chunk.toString()));
  child.stderr.on('data',chunk=>chunks.push(chunk.toString()));
  return chunks;
};
const waitForOutput=async(chunks,predicate)=>{
  for(let i=0;i<100;i++){
    const output=chunks.join('');
    if(predicate(output))return output;
    await new Promise(resolve=>setTimeout(resolve,10));
  }
  return chunks.join('');
};
const waitForFile=async filename=>{
  for(let i=0;i<200;i++){
    if(fs.existsSync(filename))return true;
    await new Promise(resolve=>setTimeout(resolve,10));
  }
  return false;
};
const waitForExit=child=>child.exitCode!==null||child.signalCode!==null?Promise.resolve():new Promise(resolve=>child.once('exit',resolve));
const stopChild=async child=>{
  if(!child)return;
  if(child.exitCode===null&&child.signalCode===null)child.kill();
  await waitForExit(child)
};

(async()=>{
  const port=await getPort();
  assert.deepEqual(findHtmlFiles(path.join(root,'public')),[],'public pages and demos must not depend on checked-in HTML files');
  const vercelConfig=JSON.parse(fs.readFileSync(path.join(root,'vercel.json'),'utf8'));
  const nextConfig=require(path.join(root,'next.config.js'));
  assert.deepEqual(await nextConfig.redirects(),[{source:'/contact',destination:'/#start',permanent:true}],'contact should permanently redirect to the existing homepage enquiry section');
  assert.equal(fs.existsSync(path.join(root,'public','sitemap.xml')),false,'Vercel must not serve a static sitemap ahead of the dynamic Node endpoint');
  const vercelFunction=vercelConfig.functions['api/server.js'];
  assert.equal(typeof vercelFunction.includeFiles,'string','Vercel includeFiles must be a supported glob string');
  for(const includedFile of ['server.js','gtm-config.js','service-pages.json','published-projects-fallback.json','content/site-pages.json','app/demo/content/*.json','public/robots.txt','public/llms.txt']){
    assert.ok(vercelFunction.includeFiles.includes(includedFile),`Vercel function must include ${includedFile}`)
  }
  const rewriteSources=new Set(vercelConfig.rewrites.map(rewrite=>rewrite.source));
  for(const route of ['/api/:path*','/demo/:slug','/sitemap.xml','/robots.txt','/__site-config.js','/uploads/:file','/:key.txt']){
    assert.ok(rewriteSources.has(route),`Vercel must preserve the backend route ${route}`)
  }
  const sitemapRewrite=vercelConfig.rewrites.find(rewrite=>rewrite.source==='/sitemap.xml');
  assert.equal(sitemapRewrite.destination,'/api/server?__path=/sitemap.xml','the sitemap must use the existing Node endpoint rewrite');
  assert.equal(rewriteSources.has('/'),false,'Next.js must serve the homepage rather than the legacy request handler');
  const missingVercelSecret=spawnSync(process.execPath,['-e',"try{require('./server.js')}catch(error){console.log(error.message)}"],{
    cwd:root,encoding:'utf8',env:{...process.env,VERCEL:'1',JWT_SECRET:''}
  });
  assert.equal(missingVercelSecret.status,0,'missing Vercel configuration must throw without terminating the serverless worker');
  assert.match(missingVercelSecret.stdout,/Set JWT_SECRET/);
  const expectedStaticPaths=['/','/about','/services','/solutions','/portfolio','/pricing','/privacy-policy','/terms-of-service',...serviceData.pages.map(service=>`/services/${service.slug}`)];
  const expectedStaticLocs=expectedStaticPaths.map(route=>`https://www.eaglebytes.in${route==='/'?'':route}`);
  const expectedDemoLocs=demoSlugs.map(slug=>`https://www.eaglebytes.in/demo/${slug}`);
  assert.equal(expectedStaticLocs.length,21,'the existing sitemap inventory must retain all 21 static URLs');
  assert.equal(expectedDemoLocs.length,10,'the demo content source must contain exactly 10 expected demo URLs');
  serviceGenerator.validate();
  const seoContentResult=seoContentValidator.validate();
  assert.equal(seoContentResult.coreRoutes,8);
  assert.equal(seoContentResult.serviceRoutes,serviceData.pages.length);
  const escapedService=serviceGenerator.render({...serviceData.pages[0],intro:'<script>alert("x")</script>'});
  assert.doesNotMatch(escapedService,/<script>alert/,'service content must not inject executable markup');
  assert.match(escapedService,/&lt;script&gt;alert\(&quot;x&quot;\)&lt;\/script&gt;/);
  const htmlEscape=value=>String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const xmlEscape=value=>String(value).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&apos;');
  const regexEscape=value=>String(value).replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const decodeHtml=value=>value.replace(/&apos;|&#39;/g,"'").replace(/&quot;/g,'"').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
  const indexedDescriptions=new Map();
  const readSingleMetaContent=(html,pattern,label)=>{
    const matches=[...html.matchAll(pattern)];
    assert.equal(matches.length,1,`${label} should appear exactly once`);
    return decodeHtml(matches[0][2]);
  };
  const assertPublicPageMetadata=(pathname,html,hasWebPageSchema=true)=>{
    const titleMatch=html.match(/<title[^>]*>(.*?)<\/title>/i);
    assert.ok(titleMatch,`${pathname} should have a title`);
    const title=decodeHtml(titleMatch[1].replace(/<[^>]+>/g,''));
    const description=readSingleMetaContent(html,/<meta\b(?=[^>]*\bname=(?:"description"|'description'))[^>]*\bcontent=(["'])(.*?)\1[^>]*>/gi,`${pathname} meta description`);
    assert.ok(description.trim(),`${pathname} meta description should not be empty`);
    assert.equal(indexedDescriptions.has(description),false,`${pathname} description should be unique`);
    indexedDescriptions.set(description,pathname);
    assert.equal(readSingleMetaContent(html,/<meta\b(?=[^>]*\bproperty=(?:"og:title"|'og:title'))[^>]*\bcontent=(["'])(.*?)\1[^>]*>/gi,`${pathname} Open Graph title`),title);
    assert.equal(readSingleMetaContent(html,/<meta\b(?=[^>]*\bname=(?:"twitter:title"|'twitter:title'))[^>]*\bcontent=(["'])(.*?)\1[^>]*>/gi,`${pathname} Twitter title`),title);
    assert.equal(readSingleMetaContent(html,/<meta\b(?=[^>]*\bproperty=(?:"og:description"|'og:description'))[^>]*\bcontent=(["'])(.*?)\1[^>]*>/gi,`${pathname} Open Graph description`),description);
    assert.equal(readSingleMetaContent(html,/<meta\b(?=[^>]*\bname=(?:"twitter:description"|'twitter:description'))[^>]*\bcontent=(["'])(.*?)\1[^>]*>/gi,`${pathname} Twitter description`),description);
    if(hasWebPageSchema){
      const schemas=[...html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(match=>JSON.parse(match[1]));
      assert.equal(schemas.filter(schema=>schema['@type']==='WebPage').length,1,`${pathname} should have one WebPage schema`);
      assert.equal(schemas.find(schema=>schema['@type']==='WebPage').name,title);
      assert.equal(schemas.find(schema=>schema['@type']==='WebPage').description,description);
    }
    return description;
  };
  const analyticsCalls=[];
  const analyticsWindow={
    gtag:(...args)=>analyticsCalls.push(args),
    location:{href:'https://www.eaglebytes.in/?enquiry=Name%3A%20Ada%20Lovelace%20ada%40example.test&source=service#start'},
    history:{state:{navigation:'test'},replaceState(state,title,url){this.state=state;this.url=url}}
  };
  vm.runInNewContext(fs.readFileSync(path.join(root,'public','analytics.js'),'utf8'),{window:analyticsWindow,URL});
  assert.equal(analyticsWindow.EaglebytesAnalytics.takeEnquiryContext(),'Name: Ada Lovelace ada@example.test');
  assert.equal(analyticsWindow.history.url,'/?source=service#start','the enquiry query must be removed before consented analytics can load');
  assert.equal(analyticsWindow.EaglebytesAnalytics.track('service_view'),false,'analytics should remain off before consent');
  analyticsWindow.EaglebytesAnalytics.setConsent(true);
  assert.equal(analyticsWindow.EaglebytesAnalytics.track('unapproved_event'),false,'unapproved events should not be sent');
  assert.equal(analyticsWindow.EaglebytesAnalytics.track('generate_lead',{email:'must-not-be-sent@example.test'}),true);
  assert.equal(analyticsWindow.EaglebytesAnalytics.track('contact_cta_click'),true);
  assert.deepEqual(analyticsCalls,[['event','generate_lead'],['event','contact_cta_click']],'consented analytics must send only allow-listed event names');
  analyticsWindow.EaglebytesAnalytics.setConsent(false);
  assert.equal(analyticsWindow.EaglebytesAnalytics.track('generate_lead'),false,'analytics should stop after consent is withdrawn');
  fs.mkdirSync(path.join(temp,'public','demo'),{recursive:true});
  fs.mkdirSync(path.join(temp,'public','media'),{recursive:true});
  fs.mkdirSync(path.join(temp,'public','fonts'),{recursive:true});
  fs.mkdirSync(path.join(temp,'public','media','optimized'),{recursive:true});
  fs.mkdirSync(path.join(temp,'app','demo','content'),{recursive:true});
  fs.mkdirSync(path.join(temp,'content'),{recursive:true});
  fs.mkdirSync(path.join(temp,'scripts'),{recursive:true});
  fs.cpSync(path.join(root,'app','demo','content'),path.join(temp,'app','demo','content'),{recursive:true});
  fs.copyFileSync(path.join(root,'content','site-pages.json'),path.join(temp,'content','site-pages.json'));
  const demoTestDir=path.join(temp,'public','demo',temporaryDemoSlug);
  fs.mkdirSync(demoTestDir,{recursive:true});
  fs.writeFileSync(path.join(temp,'app','demo','content',`${temporaryDemoSlug}.json`),JSON.stringify({
    slug:temporaryDemoSlug,title:'Demo video test',description:'Converted demo media smoke test',lastModified:'2026-12-18',
    htmlAttrs:{lang:'en'},meta:[],bodyAttrs:{},styles:[],scripts:[],
    children:[{tag:'video',attrs:{src:'media/clip.mp4',autoplay:true,muted:true,preload:'auto'},children:[]}]
  }));
  const copyDemoAssets=(slug)=>fs.cpSync(path.join(root,'public','demo',slug),path.join(temp,'public','demo',slug),{
    recursive:true,filter:source=>!source.toLowerCase().endsWith('.html')
  });
  for(const slug of ['kolibri-studio','pardus-studio','tavola','velluto'])copyDemoAssets(slug);
  fs.cpSync(path.join(root,'public','demo','media-posters'),path.join(temp,'public','demo','media-posters'),{recursive:true});
  fs.copyFileSync(path.join(root,'server.js'),path.join(temp,'server.js'));
  fs.copyFileSync(path.join(root,'gtm-config.js'),path.join(temp,'gtm-config.js'));
  fs.copyFileSync(path.join(root,'scripts','generate-service-pages.js'),path.join(temp,'scripts','generate-service-pages.js'));
  fs.copyFileSync(path.join(root,'published-projects-fallback.json'),path.join(temp,'published-projects-fallback.json'));
  fs.copyFileSync(path.join(root,'service-pages.json'),path.join(temp,'service-pages.json'));
  fs.copyFileSync(path.join(root,'public','robots.txt'),path.join(temp,'public','robots.txt'));
  fs.copyFileSync(path.join(root,'public','llms.txt'),path.join(temp,'public','llms.txt'));
  for(const name of ['style.css','site.css','matrix-hero.css','lib.js','site.js','home.js','matrix-hero.js','analytics.js','interaction-guard.js','eaglebytes-logo-light.png','eaglebytes-logo-dark.png','favicon.svg']){
    fs.copyFileSync(path.join(root,'public',name),path.join(temp,'public',name));
  }
  for(const name of fs.readdirSync(path.join(root,'public','fonts')).filter(name=>name.endsWith('.woff2'))){
    fs.copyFileSync(path.join(root,'public','fonts',name),path.join(temp,'public','fonts',name));
  }
  fs.copyFileSync(path.join(root,'public','media','video-poster-placeholder.svg'),path.join(temp,'public','media','video-poster-placeholder.svg'));
  for(const name of fs.readdirSync(path.join(root,'public','media')).filter(name=>name.startsWith('hero-')&&(name.endsWith('.mp4')||name.endsWith('.webp')))){
    fs.copyFileSync(path.join(root,'public','media',name),path.join(temp,'public','media',name));
  }
  const optimizedDir=path.join(root,'public','media','optimized');
  if(fs.existsSync(optimizedDir)){
    for(const name of fs.readdirSync(optimizedDir))fs.copyFileSync(path.join(optimizedDir,name),path.join(temp,'public','media','optimized',name));
  }
  const child=spawn(process.execPath,[path.join(temp,'server.js')],{cwd:temp,stdio:['ignore','pipe','pipe'],env:{...process.env,JWT_SECRET:'seo-smoke-test-secret-string-123456',PORT:String(port),BIND_HOST:'127.0.0.1',SEED_DEMO:'false',DATABASE_URL:'',AWS_ENDPOINT_URL_S3:'',AWS_REGION:'',AWS_ACCESS_KEY_ID:'',AWS_SECRET_ACCESS_KEY:'',MEDIA_BUCKET:'',MEDIA_PUBLIC_URL:'',INDEXNOW_KEY:'seo-test-key-12345',NODE_PATH:path.join(root,'node_modules')}});
  const childOutput=collectOutput(child);
  let quotaChild,connectionChild,fallbackChild;
  try{
    let ready=false;
    for(let i=0;i<80;i++){
      if(child.exitCode!==null)throw new Error(`Test server exited with ${child.exitCode}`);
      try{const response=await request(port,'/robots.txt');if(response.status===200){ready=true;break}}catch{}
      await new Promise(resolve=>setTimeout(resolve,125));
    }
    assert.equal(ready,true,'test server did not start');

    const badOrigin=await postJson(port,'/api/login',{email:'test@example.test',password:'incorrect-password'},{Origin:'https://attacker.example'});
    assert.equal(badOrigin.status,403,'cross-origin API writes should be rejected');
    const forwardedOrigin=await postJson(port,'/api/login',{email:'test@example.test',password:'incorrect-password'},{Origin:'https://www.eaglebytes.in','X-Forwarded-Host':'www.eaglebytes.in'});
    assert.notEqual(forwardedOrigin.status,403,'same-origin API writes through the local Next proxy should pass the origin check');

    const robots=await request(port,'/robots.txt');
    assert.equal(robots.status,200);assert.equal(robots.headers['content-type'],'text/plain; charset=utf-8');
    assert.equal(robots.headers['x-robots-tag'],undefined);assert.equal(robots.body.charCodeAt(0)===0xfeff,false);
    assert.match(robots.body,/^User-agent: \*\r?\nAllow: \//);
    assert.equal((robots.body.match(/^User-agent:/gm)||[]).length,1);
    assert.match(robots.body,/^Disallow: \/api\/$/m);
    for(const route of ['/admin','/account','/login','/register'])assert.doesNotMatch(robots.body,new RegExp(`^Disallow: ${route.replace('/','\\/')}\\s*$`,'m'),`${route} must remain crawlable so search engines can see its noindex directive`);
    assert.match(robots.headers['cache-control'],/max-age=300/);
    assert.doesNotMatch(robots.body,/Disallow: \/uploads\//);
    assert.match(robots.body,/Sitemap: https:\/\/www\.eaglebytes\.in\/sitemap\.xml/);
    assert.match(robots.body,/\nSitemap:/);

    const llms=await request(port,'/llms.txt');
    assert.equal(llms.status,200);assert.equal(llms.headers['content-type'],'text/plain; charset=utf-8');
    assert.match(llms.body,/^# EagleBytes/m);
    assert.match(llms.body,/https:\/\/www\.eaglebytes\.in\/contact/);
    assert.match(llms.body,/hello@eaglebytes\.in/);
    assert.doesNotMatch(llms.body,/sameAs|linkedin\.com|instagram\.com|facebook\.com/i);

    const sitemap=await request(port,'/sitemap.xml');
    assert.equal(sitemap.status,200);assert.match(sitemap.headers['content-type'],/application\/xml/);
    assert.match(sitemap.body,/<urlset[^>]+sitemaps\.org\/schemas\/sitemap/);
    assert.doesNotMatch(sitemap.body,/\/(admin|account|login|register)(?:<|\/)/);
    const sitemapLocs=sitemapLocations(sitemap.body);
    assert.equal(sitemapLocs.includes('https://www.eaglebytes.in/contact'),false,'a redirecting contact route must not be included in the sitemap');
    assert.equal((sitemap.body.match(/<url>/g)||[]).length,sitemapLocs.length,'every sitemap URL must have one location');
    assert.equal(new Set(sitemapLocs).size,sitemapLocs.length,'sitemap locations must be unique');
    assert.ok(sitemapLocs.every(location=>new URL(location).origin==='https://www.eaglebytes.in'),'sitemap locations must use the canonical HTTPS host');
    assert.doesNotMatch(sitemap.body,/\/api\/projects|[?&](?:q|filter)=/,'API and search URLs must not appear in the sitemap');
    assert.doesNotMatch(sitemap.body,/<lastmod>/,'omit lastmod until substantive modification dates are independently verified');
    assert.equal((await request(port,'/sitemap.xml')).body,sitemap.body,'unchanged source data should produce deterministic sitemap XML');
    for(const location of expectedStaticLocs)assert.ok(sitemapLocs.includes(location),`dynamic sitemap should retain static URL ${location}`);
    const actualDemoLocs=sitemapLocs.filter(location=>location.startsWith('https://www.eaglebytes.in/demo/')).sort();
    assert.ok(expectedDemoLocs.every(location=>actualDemoLocs.includes(location)),'dynamic sitemap should retain all 10 demo URLs from the JSON content source');
    assert.deepEqual(actualDemoLocs.filter(location=>!expectedDemoLocs.includes(location)),[`https://www.eaglebytes.in/demo/${temporaryDemoSlug}`],'only the isolated media-test fixture may supplement the 10 production demo URLs');

    const home=await request(port,'/');
    assert.equal(home.status,200);    assert.match(home.body,/<link rel="canonical" href="https:\/\/www\.eaglebytes\.in">/);
    assert.equal(home.body.match(/<title>Website &amp; Software Development Company in India \| EagleBytes<\/title>/)?.length,1);
    assert.equal(assertPublicPageMetadata('/',home.body),'Kolkata-based EagleBytes builds websites and custom software for businesses across India, alongside CRM, AI automation, SEO and digital marketing services.');
    assert.equal(home.headers['last-modified'],undefined,'generated HTML must not expose an unverified source-file modification date');
    const cachedHome=await request(port,'/',{'If-None-Match':home.headers.etag});
    assert.equal(cachedHome.status,304,'generated HTML should continue to support ETag revalidation');
    for(const route of ['/about','/solutions','/portfolio','/pricing','/privacy-policy','/terms-of-service']){
      const response=await request(port,route);
      assert.equal(response.status,200,`${route} should be publicly available`);
      assertPublicPageMetadata(route,response.body);
    }
    const csp=Object.fromEntries(home.headers['content-security-policy'].split(';').map(directive=>{const[name,...sources]=directive.trim().split(/\s+/);return[name,sources]}));
    assert.ok(csp['img-src'].includes('https://www.googletagmanager.com'),'img-src should allow GTM tracking images');
    assert.ok(csp['script-src'].includes('https://www.googletagmanager.com'),'script-src should allow GTM');
    assert.ok(csp['connect-src'].includes('https://www.googletagmanager.com'),'connect-src should allow GTM');
    assert.ok(csp['connect-src'].includes('https://*.google-analytics.com'),'connect-src should allow GA collection endpoints');
    assert.ok(csp['frame-src'].includes('https://www.googletagmanager.com'),'frame-src should allow GTM');
    assert.match(home.body,/<meta name="robots" content="index,follow/);
    assert.match(home.body,/<script type="application\/ld\+json">[\s\S]*"@type":"WebPage"/);
    assert.match(home.body,/"@type":"Organization","@id":"https:\/\/www\.eaglebytes\.in\/#organization"/);
    assert.match(home.body,/twitter:card" content="summary_large_image"/);
    assert.match(home.body,/window\.SERVICE_DETAIL_PAGES=/);
    assert.match(home.body,/script defer src="\/analytics\.js"/);
    const homeSchemas=[...home.body.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(([,value])=>JSON.parse(value));
    const organizationSchema=homeSchemas.find(schema=>schema['@type']==='Organization');
    assert.ok(organizationSchema,'homepage should include Organization schema');
    assert.equal(organizationSchema.name,'EagleBytes');
    assert.equal(organizationSchema.url,'https://www.eaglebytes.in');
    const websiteSchema=homeSchemas.find(schema=>schema['@type']==='WebSite');
    assert.equal(websiteSchema.url,'https://www.eaglebytes.in');
    assert.equal(organizationSchema.logo.url,'https://www.eaglebytes.in/favicon.svg');
    assert.equal(Object.hasOwn(organizationSchema,'sameAs'),false,'Organization schema must not claim unverified social profiles');
    assert.ok(organizationSchema.areaServed.some(area=>area.name==='India'),'Organization schema should represent India service coverage');
    assert.equal(organizationSchema.contactPoint.telephone,'+91-89101-56533');
    assert.equal(organizationSchema.contactPoint.email,'hello@eaglebytes.in');
    assert.match(home.body,/class="matrix-hero"/);
    assert.match(home.body,/<h1 id="hero-title">Website and software development for growing businesses<\/h1>/);
    assert.doesNotMatch(home.body,/data-video-src-(?:mobile|desktop)="\/media\/hero-/);
    assert.doesNotMatch(home.body,/fonts\.googleapis\.com/);
    assert.match(home.body,/fonts\/archivo-latin-[a-f0-9]{12}\.woff2/);
    assert.match(home.body,/href="\/style\.css"><link rel="stylesheet" href="\/site\.css"><link rel="stylesheet" href="\/matrix-hero\.css"/);
    assert.match(home.body,/<script defer src="\/lib\.js"><\/script><script defer src="\/site\.js"><\/script><script defer src="\/home\.js"><\/script><script defer src="\/matrix-hero\.js"><\/script>/);
    assert.match(home.body,/window\.loadTagManager=function/);
    assert.doesNotMatch(home.body,/<script[^>]+src="https:\/\/www\.googletagmanager\.com\/gtm\.js/);
    for(const asset of ['/style.css','/site.js','/analytics.js','/matrix-hero.css','/matrix-hero.js','/eaglebytes-logo-light.png','/eaglebytes-logo-dark.png','/favicon.svg'])assert.equal((await request(port,asset)).status,200,`${asset} should remain publicly accessible`);
    const services=await request(port,'/services');
    assertPublicPageMetadata('/services',services.body);
    assert.match(services.body,/"@type":"ItemList"/);assert.match(services.body,/"@type":"Service"/);
    for(const service of serviceData.pages)assert.match(services.body,new RegExp(`<a href="/services/${service.slug}">${regexEscape(htmlEscape(service.name))}<\\/a>`),'service links should be present in no-script HTML');
    const serviceIndexSchema=[...services.body.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(match=>JSON.parse(match[1])).find(item=>item['@type']==='ItemList');
    assert.equal(serviceIndexSchema.itemListElement.length,serviceData.pages.length);
    assert.match(services.body,/<noscript><section class="wrap">[\s\S]*<h2>SEO &amp; SEM<\/h2>/);
    for(const service of serviceData.pages){
      const response=await request(port,`/services/${service.slug}`);
      assert.equal(response.status,200,`${service.slug} should be publicly available`);
      assertPublicPageMetadata(`/services/${service.slug}`,response.body);
      assert.match(response.body,new RegExp(`<title>${regexEscape(htmlEscape(service.title))}<\\/title>`));
      assert.match(response.body,new RegExp(`<meta name="description" content="${regexEscape(xmlEscape(service.description))}">`));
      assert.match(response.body,new RegExp(`<h1>${regexEscape(htmlEscape(service.name))}<\\/h1>`));
      assert.match(response.body,new RegExp(regexEscape(htmlEscape(service.intro))));
      assert.match(response.body,new RegExp(`<link rel="canonical" href="https:\\/\\/www\\.eaglebytes\\.in\\/services\\/${service.slug}">`));
      assert.match(response.body,/"@type":"Service"/);
      assert.match(response.body,/"@type":"BreadcrumbList"/);
      const structuredData=[...response.body.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(match=>JSON.parse(match[1]));
      const serviceSchema=structuredData.find(item=>item['@type']==='Service');
      const breadcrumbSchema=structuredData.find(item=>item['@type']==='BreadcrumbList');
      assert.equal(serviceSchema.name,service.name);
      assert.equal(serviceSchema.url,`https://www.eaglebytes.in/services/${service.slug}`);
      assert.equal(serviceSchema.provider['@id'],'https://www.eaglebytes.in/#organization');
      assert.deepEqual(breadcrumbSchema.itemListElement.map(item=>item.name),['Home','Services',service.name]);
      assert.match(sitemap.body,new RegExp(`<loc>https:\\/\\/www\\.eaglebytes\\.in\\/services\\/${service.slug}<\\/loc>`));
    }
    const unknownService=await request(port,'/services/unknown-service');
    assert.equal(unknownService.status,404);
    assert.equal(unknownService.headers['x-robots-tag'],'noindex,nofollow,noarchive');
    const trappedContact=await postJson(port,'/api/contact',{website_confirm:'automated submission'});
    assert.equal(trappedContact.status,400,'the hidden anti-spam field should be rejected before persistence');
    const savedContact=await postJson(port,'/api/contact',{
      name:'SEO Smoke Contact',
      email:'seo-contact@example.test',
      phone:'+91 90000 00000',
      website:'example.test',
      services:['Website'],
      budget:'Not sure yet',
      timeline:'Flexible',
      message:'Test-only enquiry used to verify the existing contact submission flow.',
      website_confirm:''
    });
    assert.equal(savedContact.status,200,'a valid local contact enquiry should be stored successfully');
    assert.deepEqual(JSON.parse(savedContact.body),{ok:true});
    const demo=await request(port,'/demo/lazy-media-smoke');
    assert.equal(demo.status,200);
    assert.match(demo.body,/data-eb-src="media\/clip\.mp4"/);
    assert.match(demo.body,/data-eb-autoplay="true"/);
    assert.match(demo.body,/preload="none"/);
    assert.match(demo.body,/poster="\/media\/video-poster-placeholder\.svg"/);
    assert.match(demo.body,/HTMLMediaElement\.prototype\.play/);
    assert.doesNotMatch(demo.body,/\ssrc="media\/clip\.mp4"/);
    const demoSlugs=fs.readdirSync(path.join(root,'app','demo','content')).filter(name=>name.endsWith('.json')).map(name=>path.basename(name,'.json'));
    for(const slug of demoSlugs){
      const response=await request(port,`/demo/${slug}`);
      assert.equal(response.status,200,`${slug} demo should be publicly available`);
      assertPublicPageMetadata(`/demo/${slug}`,response.body,false);
      const headings=[...response.body.matchAll(/<h1\b([^>]*)>([\s\S]*?)<\/h1>/gi)];
      const visibleHeadings=headings.filter(([,attributes])=>!/\baria-hidden=["']true["']/i.test(attributes));
      assert.equal(visibleHeadings.length,1,`${slug} demo should expose one accessible primary H1`);
      const headingText=visibleHeadings[0][2].replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').trim();
      assert.ok(headingText.length>=3,`${slug} demo H1 should contain useful text`);
      const expectedHeading={ 'natural-coffee':'Slow down. Pour natural.','trimurti-dham':'One reality, three faces' }[slug];
      if(expectedHeading)assert.equal(headingText,expectedHeading,`${slug} should render its visible primary heading in initial HTML`);
      assert.match(sitemap.body,new RegExp(`<loc>https:\\/\\/www\\.eaglebytes\\.in\\/demo\\/${regexEscape(slug)}<\\/loc>`));
    }
    const tavolaDemo=await request(port,'/demo/tavola');
    const tavolaScripts=[...tavolaDemo.body.matchAll(/<script\b[^>]*\bsrc="([^"]+)"[^>]*>/gi)].map(match=>match[1]).filter(src=>src.includes('/_next/static/chunks/'));
    assert.equal(tavolaScripts.length,6,'Tavola should load its recovered Next.js runtime chunks');
    assert.doesNotMatch(tavolaDemo.body,/react-interactions\.js/,'Tavola should not reference the missing interaction asset');
    assert.ok(tavolaDemo.body.indexOf(tavolaScripts[0])<tavolaDemo.body.indexOf('<body>'),'Tavola should load its original runtime chunks in the document head');
    assert.match(tavolaDemo.body,/\(self\.__next_f=self\.__next_f\|\|\[\]\)\.push\(\[0\]\)/,'Tavola should initialize the Next.js Flight queue');
    assert.equal((tavolaDemo.body.match(/self\.__next_f\.push\(\[1,/g)||[]).length,4,'Tavola should include its recovered Next.js Flight records');
    assert.match(tavolaDemo.body,/<div hidden="">\s*<!--\$-->\s*<!--\/\$-->\s*<\/div>/,'Tavola should preserve its original React streaming boundary');
    assert.match(tavolaDemo.body,/<main><h1[^>]*>Tavola — open kitchen, Lisbon<\/h1><section class="tavola"/,'Tavola should render its page H1 before the interactive menu');
    assert.equal((tavolaDemo.body.match(/<h2\b[^>]*\baria-hidden=/gi)||[]).length,8,'Tavola should retain eight dish headings');
    for(const src of tavolaScripts){
      const asset=await request(port,src);
      assert.equal(asset.status,200,`${src} should be available locally`);
      assert.match(asset.headers['content-type']||'',/javascript/i,`${src} should have a JavaScript content type`);
    }
    const vellutoDemo=await request(port,'/demo/velluto');
    assert.equal(vellutoDemo.status,200,'Velluto demo should load at its EagleBytes URL');
    assert.equal((await request(port,'/demo/velluto/')).status,200,'Velluto demo should also load with a trailing slash');
    assert.equal((await request(port,'/demo/velluto/media/p-hazel.jpg')).status,200,'Velluto demo media should load locally');
    for(const[slug,filename]of [['kolibri-studio','inline-867a45c0aade.mp4'],['pardus-studio','inline-70a8898d7d76.mp4']]){
      const actualDemo=await request(port,`/demo/${slug}`);
      assert.equal(actualDemo.status,200,`${slug} demo should load`);
      assert.match(actualDemo.body,new RegExp(`data-eb-src="/demo/${slug}/media/${filename.replace(/\./g,'\\.')}"`));
      assert.match(actualDemo.body,/poster="\/demo\/media-posters\/demo-[a-f0-9]{12}\.webp"/);
      assert.match(actualDemo.body,/preload="none"/);
      assert.doesNotMatch(actualDemo.body,/src="data:video\/mp4;base64/);
    }

    const admin=await request(port,'/admin');
    assert.equal(admin.status,200);assert.equal(admin.headers['x-robots-tag'],'noindex,nofollow,noarchive');
    assert.equal(admin.headers['cache-control'],'no-store');assert.match(admin.body,/noindex,nofollow/);
    const unauthenticatedAdminApi=await request(port,'/api/admin/projects');
    assert.equal(unauthenticatedAdminApi.status,401);assert.equal(unauthenticatedAdminApi.headers['x-robots-tag'],'noindex,nofollow,noarchive');
    const defaultSiteSettings=JSON.parse((await request(port,'/api/site-settings')).body);
    assert.equal(defaultSiteSettings.brandName,'EagleBytes');
    assert.equal(defaultSiteSettings.brandColor,'#c2410c');
    assert.deepEqual(defaultSiteSettings.socialLinks,[{platform:'whatsapp',url:'https://wa.me/918910156533'}]);
    assert.equal((await request(port,'/api/admin/site-settings')).status,401,'website settings must require admin access');
    for(const route of ['/account','/login','/register']){
      const privatePage=await request(port,route);
      assert.equal(privatePage.status,200,`${route} should remain crawlable so search engines can see its noindex directive`);
      assert.equal(privatePage.headers['x-robots-tag'],'noindex,nofollow,noarchive',`${route} should not be indexed`);
      assert.equal(privatePage.headers['cache-control'],'no-store',`${route} should not be publicly cached`);
      assert.match(privatePage.body,/noindex,nofollow/,`${route} should include a noindex directive in its HTML`);
    }

    const missing=await request(port,'/project/not-a-published-project');
    assert.equal(missing.status,404);assert.equal(missing.headers['x-robots-tag'],'noindex,nofollow,noarchive');
    const database=new DatabaseSync(path.join(temp,'data.db'));
    const savedContactRow=database.prepare('select name,email,message from enquiries where email=?').get('seo-contact@example.test');
    assert.deepEqual(savedContactRow&&{name:savedContactRow.name,email:savedContactRow.email,message:savedContactRow.message},{
      name:'SEO Smoke Contact',
      email:'seo-contact@example.test',
      message:'Test-only enquiry used to verify the existing contact submission flow.'
    },'the local contact form API should persist a valid enquiry');
    const insertProject=database.prepare('insert into projects(slug,title,category,summary,description,published,featured,sort,created_at) values(?,?,?,?,?,?,?,?,?)');
    const projectId=Number(insertProject.run('seo-smoke','SEO smoke case study','Case study','A verified sample website project describing its audience, purpose, visual details and key features.','Detailed project content.',1,1,0,new Date().toISOString()).lastInsertRowid);
    database.prepare('update projects set source_code=?,prompt=? where id=?').run('export const answer = 42;','Build a safe sample project.',projectId);
    const fallbackProjects=JSON.parse(fs.readFileSync(path.join(root,'published-projects-fallback.json'),'utf8'));
    for(const project of fallbackProjects)insertProject.run(project.slug,project.title,project.category,project.summary,project.summary,1,1,project.sort,new Date().toISOString());
    const localCoverProjectSlug='velluto-soft-serve';
    insertProject.run(localCoverProjectSlug,'Velluto Soft Serve','Food & Beverage','A local demo cover project with enough public copy to exercise the route and sitemap regression test.','The test fixture verifies that a local cover image can be rendered without relying on production project records.',1,1,0,new Date().toISOString());
    const manifest=JSON.parse(fs.readFileSync(path.join(root,'public','media','optimized','manifest.json'),'utf8'));
    const sourceFile=Object.keys(manifest.sources)[0];
    database.prepare('insert into media(project_id,kind,file,pos) values(?,?,?,?)').run(projectId,'video',sourceFile,0);
    insertProject.run('seo-draft','Unpublished draft','Private category','Draft summary.','Draft description.',0,1,0,new Date().toISOString());
    insertProject.run('unsafe/slug','Invalid route project','Public category','This is a sufficiently long summary for an otherwise public project.','Project details.',1,1,0,new Date().toISOString());
    insertProject.run('empty-content','Empty content project','Public category','','',1,1,0,new Date().toISOString());
    insertProject.run('short-content','Short content project','Public category','Too short.','',1,1,0,new Date().toISOString());
    const expectedFixtureProjectLocs=database.prepare('select slug,title,summary,description from projects where published=1').all()
      .filter(project=>{
        const content=[...new Set([project.summary,project.description].map(value=>String(value||'').replace(/\s+/g,' ').trim()).filter(Boolean))].join(' ');
        return typeof project.slug==='string'&&/^[\w-]+$/.test(project.slug)&&String(project.title||'').trim().length>=3&&content.length>=40;
      })
      .map(project=>`https://www.eaglebytes.in/project/${project.slug}`)
      .sort();
    database.close();
    const unpublished=await request(port,'/project/seo-draft');
    assert.equal(unpublished.status,404);assert.doesNotMatch((await request(port,'/sitemap.xml')).body,/\/project\/seo-draft/);
    const project=await request(port,'/project/seo-smoke');
    assert.equal(project.status,200);assert.match(project.body,/<title>SEO smoke case study – EagleBytes<\/title>/);
    const projectDescription=assertPublicPageMetadata('/project/seo-smoke',project.body);
    assert.equal(projectDescription,'A verified sample website project describing its audience, purpose, visual details and key features. Detailed project content.');
    assert.doesNotMatch(projectDescription,/Explore website design/,'project metadata must not append generic claims absent from the visible project copy');
    assert.match(project.body,/<link rel="canonical" href="https:\/\/www\.eaglebytes\.in\/project\/seo-smoke">/);
    assert.match(project.body,/"@type":"CreativeWork","name":"SEO smoke case study – EagleBytes","genre":"Case study"/);
    assert.match(project.body,/<\/head>\s*<body data-page="project">/);
    assert.match(project.body,/<script defer src="\/lib\.js"><\/script><script defer src="\/site\.js"><\/script>/);
    assert.equal(project.headers['last-modified'],undefined);
    for(const fallbackProject of fallbackProjects){
      const response=await request(port,`/project/${fallbackProject.slug}`);
      assert.equal(response.status,200,`${fallbackProject.slug} project should be publicly available`);
      const description=assertPublicPageMetadata(`/project/${fallbackProject.slug}`,response.body);
      assert.equal(description,fallbackProject.summary,`${fallbackProject.slug} metadata should use its published, visible project summary`);
    }
    for(const slug of ['empty-content','short-content']){
      const response=await request(port,`/project/${slug}`);
      assert.equal(response.status,200,`${slug} should remain reachable`);
      assert.match(response.body,/<meta name="robots" content="noindex,nofollow,noarchive">/,`${slug} should not be indexed without useful project copy`);
      assert.doesNotMatch(response.body,/<script type="application\/ld\+json">/,`${slug} should not emit structured data while noindexed`);
      if(slug==='empty-content'){
        assert.doesNotMatch(response.body,/<meta name="description"/,`${slug} should not receive a synthetic description`);
      }else{
        assert.match(response.body,/<meta name="description" content="Too short\.">/,`${slug} should only use its actual visible text as metadata`);
        assert.doesNotMatch(response.body,/Explore website design/,`${slug} should not receive generic project-description padding`);
      }
    }
    const projectApi=await request(port,'/api/projects/seo-smoke');
    const projectData=JSON.parse(projectApi.body);
    assert.equal(projectApi.status,200);
    assert.equal(projectData.has_source,true);assert.equal(projectData.has_prompt,true);assert.equal(projectData.has_archive,false);
    assert.equal((await request(port,'/api/projects/seo-smoke/download/source')).status,401,'source downloads should require login');
    assert.equal(projectData.media[0].optimization.sourceBytes,manifest.sources[sourceFile].sourceBytes);
    assert.match(projectData.media[0].optimization.desktop.url,/^\/media\/optimized\/.*-desktop-[a-f0-9]{12}\.mp4$/);
    assert.match(projectData.media[0].optimization.mobile.url,/^\/media\/optimized\/.*-mobile-[a-f0-9]{12}\.mp4$/);
    assert.match(projectData.media[0].optimization.poster.url,/^\/media\/optimized\/.*-poster-[a-f0-9]{12}\.webp$/);
    const projectList=JSON.parse((await request(port,'/api/projects')).body);
    assert.equal(projectList.projects.find(item=>item.slug==='seo-smoke').cover.optimization.sourceBytes,manifest.sources[sourceFile].sourceBytes);
    const localCovers=new Map([
      [localCoverProjectSlug,'/demo/velluto/media/p-choco.jpg'],
      ['natural-coffee','/demo/media-posters/demo-6891fcd9c656.webp'],
      ['zahrya-kunafa','/demo/media-posters/demo-4fb3b2ce0cb2.webp'],
      ['tavola','/demo/tavola/dishes/dish-01.webp'],
    ]);
    for(const [slug,coverUrl] of localCovers){
      assert.equal(projectList.projects.find(item=>item.slug===slug).cover_url,coverUrl,`${slug} should use a local demo cover`);
      assert.equal((await request(port,coverUrl)).status,200,`${slug} local cover should load`);
    }
    const adminRegistration=await postJson(port,'/api/register',{name:'Archive Test Admin',email:'archive-admin@example.test',password:'ArchiveTestPassword1!'});
    assert.equal(adminRegistration.status,200);
    const adminCookie=adminRegistration.headers['set-cookie'][0].split(';',1)[0];
    const memberRegistration=await postJson(port,'/api/register',{name:'Archive Test Member',email:'archive-member@example.test',password:'ArchiveTestPassword1!'});
    assert.equal(memberRegistration.status,200);
    const memberCookie=memberRegistration.headers['set-cookie'][0].split(';',1)[0];
    const authDatabase=new DatabaseSync(path.join(temp,'data.db'));
    authDatabase.prepare("update users set role='admin' where email=?").run('archive-admin@example.test');
    const member=authDatabase.prepare('select id from users where email=?').get('archive-member@example.test');
    authDatabase.prepare("insert into subs(user_id,plan,status,ends_at,created_at) values(?,'monthly','active',?,?)").run(member.id,new Date(Date.now()-86400000).toISOString(),new Date().toISOString());
    authDatabase.close();
    const websiteSettings={
      brandName:'Example Studio',
      footerDescription:'Independent web and software studio.',
      brandColor:'#123abc',
      socialLinks:[{platform:'instagram',url:'https://instagram.com/example-studio/'}]
    };
    const savedWebsiteSettings=await putJson(port,'/api/admin/site-settings',websiteSettings,{Cookie:adminCookie});
    assert.equal(savedWebsiteSettings.status,200);
    assert.deepEqual(JSON.parse(savedWebsiteSettings.body),websiteSettings);
    assert.deepEqual(JSON.parse((await request(port,'/api/site-settings')).body),websiteSettings,'public website settings should reflect admin changes');
    const invalidWebsiteSettings=await putJson(port,'/api/admin/site-settings',{...websiteSettings,socialLinks:[{platform:'instagram',url:'https://example.test/profile'}]},{Cookie:adminCookie});
    assert.equal(invalidWebsiteSettings.status,400,'social links must use their platform domain');
    assert.deepEqual(JSON.parse((await request(port,'/api/site-settings')).body),websiteSettings,'invalid updates must not overwrite saved settings');
    const archive=Buffer.from('504b0506000000000000000000000000000000000000','hex');
    assert.equal((await putBinary(port,`/api/admin/projects/${projectId}/archive`,archive)).status,401,'archive upload should require admin access');
    assert.equal((await putBinary(port,`/api/admin/projects/${projectId}/archive`,Buffer.alloc(22),{Cookie:adminCookie})).status,415,'non-ZIP uploads should be rejected');
    const uploadedArchive=await putBinary(port,`/api/admin/projects/${projectId}/archive`,archive,{Cookie:adminCookie});
    assert.equal(uploadedArchive.status,200);assert.equal(JSON.parse(uploadedArchive.body.toString()).filename,'seo-smoke-source.zip');
    const lockedMember=await request(port,'/api/projects/seo-smoke/download/source',{Cookie:memberCookie});
    assert.equal(lockedMember.status,403,'downloads should require an active subscription');
    assert.equal((await request(port,'/api/projects/seo-smoke/download/archive',{Cookie:memberCookie})).status,403,'ZIP downloads should require an active subscription');
    const publicProjectWithArchive=JSON.parse((await request(port,'/api/projects/seo-smoke')).body);
    assert.equal(publicProjectWithArchive.has_archive,true);assert.equal(publicProjectWithArchive.archive_data,undefined);
    const memberDatabase=new DatabaseSync(path.join(temp,'data.db'));
    memberDatabase.prepare("update subs set ends_at=? where user_id=?").run(new Date(Date.now()+86400000).toISOString(),member.id);
    memberDatabase.close();
    for(const [kind,expected,filename] of [['source','export const answer = 42;','seo-smoke-source-code.txt'],['prompt','Build a safe sample project.','seo-smoke-prompt.txt']]){
      const downloaded=await request(port,`/api/projects/seo-smoke/download/${kind}`,{Cookie:memberCookie});
      assert.equal(downloaded.status,200);assert.equal(downloaded.body,expected);
      assert.match(downloaded.headers['content-disposition'],new RegExp(`attachment; filename="${filename}"`));
      assert.equal(downloaded.headers['cache-control'],'private, no-store');
    }
    const downloadedArchive=await request(port,'/api/projects/seo-smoke/download/archive',{Cookie:memberCookie});
    assert.equal(downloadedArchive.status,200);assert.equal(downloadedArchive.bytes,archive.length);
    assert.equal(downloadedArchive.headers['content-type'],'application/zip');
    assert.match(downloadedArchive.headers['content-disposition'],/attachment; filename="seo-smoke-source\.zip"/);
    const adminProjects=JSON.parse((await request(port,'/api/admin/projects',{Cookie:adminCookie})).body);
    assert.equal(adminProjects.projects.find(item=>item.id===projectId).archive_name,'seo-smoke-source.zip');
    assert.equal(adminProjects.projects.find(item=>item.id===projectId).archive_data,undefined);
    const optimizedVideo=await request(port,projectData.media[0].optimization.desktop.url,{Range:'bytes=0-31'});
    assert.equal(optimizedVideo.status,206);assert.equal(optimizedVideo.bytes,32);
    assert.equal(optimizedVideo.headers['content-type'],'video/mp4');
    assert.match(optimizedVideo.headers['cache-control'],/max-age=31536000, immutable/);
    assert.equal(optimizedVideo.headers['accept-ranges'],'bytes');
    const revalidatedProject=await request(port,'/project/seo-smoke',{'If-Modified-Since':new Date().toUTCString()});
    assert.equal(revalidatedProject.status,200);
    assert.equal(projectList.projects.some(item=>item.slug==='seo-draft'),false,'unpublished projects must not be returned as public projects');
    const updatedSitemap=await request(port,'/sitemap.xml');
    const updatedSitemapLocs=sitemapLocations(updatedSitemap.body);
    assert.equal((await request(port,'/sitemap.xml')).body,updatedSitemap.body,'published project rows should produce deterministic sitemap XML');
    const actualProjectLocs=updatedSitemapLocs.filter(location=>location.startsWith('https://www.eaglebytes.in/project/')).sort();
    assert.equal(fallbackProjects.length+1,10,'the existing public project fixtures and local-cover fixture should cover the 10 published projects');
    const expectedProductionFixtureLocs=[...fallbackProjects.map(project=>`https://www.eaglebytes.in/project/${project.slug}`),`https://www.eaglebytes.in/project/${localCoverProjectSlug}`].sort();
    assert.ok(expectedProductionFixtureLocs.every(location=>actualProjectLocs.includes(location)),'sitemap should include all 10 existing published project fixtures');
    assert.deepEqual(actualProjectLocs,expectedFixtureProjectLocs,'sitemap project URLs should match only eligible published project fixture rows');
    assert.equal(new Set(updatedSitemapLocs).size,updatedSitemapLocs.length,'updated sitemap locations must remain unique');
    assert.ok(updatedSitemapLocs.every(location=>new URL(location).origin==='https://www.eaglebytes.in'),'updated sitemap must use canonical HTTPS URLs only');
    assert.doesNotMatch(updatedSitemap.body,/\/project\/(seo-draft|unsafe\/slug|empty-content|short-content)/,'draft, invalid and incomplete projects must be excluded');
    const projectUrlBlocks=[...updatedSitemap.body.matchAll(/<url>([\s\S]*?)<\/url>/g)].filter(([,block])=>block.includes('/project/'));
    assert.equal(projectUrlBlocks.length,expectedFixtureProjectLocs.length);
    for(const[,block]of projectUrlBlocks)assert.doesNotMatch(block,/<lastmod>/,'project lastmod must be omitted without a reliable modified date');
    assert.doesNotMatch(updatedSitemap.body,/<lastmod>/,'static and demo lastmod values must be omitted without verified substantive dates');
    for(const location of actualProjectLocs){
      const route=new URL(location).pathname;
      const publicProject=await request(port,route);
      assert.equal(publicProject.status,200,`${route} listed in the sitemap must be publicly accessible`);
      assert.match(publicProject.body,new RegExp(`<link rel="canonical" href="${regexEscape(location)}">`));
    }
    const heroPoster=await request(port,'/media/hero-poster-4d6250b3bf44.webp');
    assert.equal(heroPoster.status,200);assert.match(heroPoster.headers['cache-control'],/max-age=31536000, immutable/);
    const font=await request(port,'/fonts/archivo-latin-8f704806dbed.woff2');
    assert.equal(font.status,200);assert.equal(font.headers['content-type'],'font/woff2');assert.match(font.headers['cache-control'],/max-age=31536000, immutable/);

    const key=await request(port,'/seo-test-key-12345.txt');
    assert.equal(key.status,200);assert.equal(key.body,'seo-test-key-12345');

    const script=await request(port,'/lib.js',{ 'Accept-Encoding':'gzip' });
    assert.equal(script.status,200);assert.equal(script.headers['content-encoding'],'gzip');
    assert.match(script.headers.vary,/Accept-Encoding/);
    const scriptCached=await request(port,'/lib.js',{ 'If-None-Match':script.headers.etag });
    assert.equal(scriptCached.status,304);

    const heroName=fs.readdirSync(path.join(temp,'public','media')).find(name=>name.startsWith('hero-mobile-')&&name.endsWith('.mp4'));
    const hero=await request(port,`/media/${heroName}`,{Range:'bytes=0-31'});
    assert.equal(hero.status,206);assert.equal(hero.bytes,32);assert.match(hero.headers['cache-control'],/immutable/);

    const redirect=await request(port,'/about?src=test',{'X-Forwarded-Host':'eaglebytes.in','X-Forwarded-Proto':'https'});
    assert.equal(redirect.status,308);assert.equal(redirect.headers.location,'https://www.eaglebytes.in/about?src=test');

    await request(port,'/robots.txt',{'User-Agent':'Google-InspectionTool Chrome/99.0','CF-Ray':'abcd1234abcd1234-BOM','X-Forwarded-Host':'www.eaglebytes.in','X-Forwarded-Proto':'https'});
    await request(port,'/sitemap.xml',{'User-Agent':'bingbot/2.0','X-Forwarded-Host':'www.eaglebytes.in','X-Forwarded-Proto':'https'});
    await request(port,'/?token=query-secret',{'User-Agent':'Mozilla/5.0 Diagnostic Browser','X-Forwarded-Host':'www.eaglebytes.in','X-Forwarded-Proto':'https','X-Forwarded-For':'203.0.113.99','Cookie':'session=cookie-secret'});
    const diagnosticOutput=await waitForOutput(childOutput,output=>output.includes('abcd1234abcd1234-BOM'));
    const diagnosticEvents=diagnosticOutput.split(/\r?\n/).filter(line=>line.includes('"event":"seo_request"')).map(line=>JSON.parse(line));
    const robotsDiagnostic=diagnosticEvents.find(event=>event.cfRay==='abcd1234abcd1234-BOM');
    const sitemapDiagnostic=diagnosticEvents.find(event=>event.path==='/sitemap.xml'&&event.uaHint==='bingbot');
    const homeDiagnostic=diagnosticEvents.find(event=>event.path==='/'&&event.uaHint==='other'&&event.timestamp);
    assert.equal(robotsDiagnostic.status,200);assert.equal(robotsDiagnostic.uaHint,'google-inspectiontool');assert.equal(robotsDiagnostic.host,'www');
    assert.equal(sitemapDiagnostic.status,200);assert.equal(homeDiagnostic.status,200);
    assert.doesNotMatch(diagnosticOutput,/Chrome\/99\.0|bingbot\/2\.0|Mozilla\/5\.0|203\.0\.113\.99|query-secret|cookie-secret/);

    await stopChild(child);
    const mockPg=path.join(temp,'node_modules','pg');
    fs.mkdirSync(mockPg,{recursive:true});
    const validatedProjectSlug='known-validated-test-project';
    fs.writeFileSync(path.join(mockPg,'index.js'),`
const fs=require('node:fs');
class Pool{
  async query(sql){
    const mode=process.env.MOCK_PG_MODE;
    if(mode==='published-cache'){
      if(sql.toLowerCase().includes('create table')){fs.writeFileSync('db-initialized','ready');return{rows:[],rowCount:0}}
      if(sql.toLowerCase().includes('select slug,title,summary,description from projects where published=1')){
        if(fs.existsSync('db-offline')){const error=new Error('The account or project has exceeded the quota');error.code='53000';throw error}
        return{rows:[
          {slug:'${validatedProjectSlug}',title:'Known validation project',summary:'A verified public project with enough descriptive content for a meaningful detail page.',description:'A clear project description.'},
          {slug:'${validatedProjectSlug}',title:'Known validation project',summary:'A verified public project with enough descriptive content for a meaningful detail page.',description:'A clear project description.'},
          {slug:'unsafe/slug',title:'Unsafe route project',summary:'A verified public project with enough descriptive content for a meaningful detail page.',description:'A clear project description.'},
          {slug:'empty-content',title:'Empty content project',summary:'',description:''}
        ],rowCount:4}
      }
    }
    if(mode==='startup-pending'){
      while(!fs.existsSync('db-release'))await new Promise(resolve=>setTimeout(resolve,5))
    }
    const connectionError=mode==='connection';
    const error=new Error(connectionError?'connect ECONNREFUSED test database':'The account or project has exceeded the quota');
    error.code=connectionError?'ECONNREFUSED':'53000';
    throw error
  }
}
module.exports={Pool};
`);
    const spawnPgServer=mode=>spawn(process.execPath,[path.join(temp,'server.js')],{cwd:temp,stdio:['ignore','pipe','pipe'],env:{...process.env,JWT_SECRET:'quota-smoke-test-secret-string-123456',PORT:String(port),SEED_DEMO:'false',DATABASE_URL:'postgres://quota-test',AWS_ENDPOINT_URL_S3:'https://storage.example.test',AWS_REGION:'us-east-1',AWS_ACCESS_KEY_ID:'test-access-key',AWS_SECRET_ACCESS_KEY:'test-secret-key',MEDIA_BUCKET:'eaglebytes-test',MEDIA_PUBLIC_URL:'https://media.example.test/eaglebytes-test',INDEXNOW_KEY:'seo-test-key-12345',NODE_PATH:path.join(root,'node_modules'),MOCK_PG_MODE:mode}});
    quotaChild=spawnPgServer('startup-pending');
    const quotaOutput=collectOutput(quotaChild);
    let quotaReady=false;
    for(let i=0;i<80;i++){
      if(quotaChild.exitCode!==null)throw new Error(`Quota test server exited with ${quotaChild.exitCode}`);
      try{const response=await request(port,'/');if(response.status===200){quotaReady=true;break}}catch{}
      await new Promise(resolve=>setTimeout(resolve,125));
    }
    assert.equal(quotaReady,true,'static pages should start before Neon initialization finishes');
    const quotaRobots=await request(port,'/robots.txt');
    assert.equal(quotaRobots.status,200);assert.equal(quotaRobots.headers['content-type'],'text/plain; charset=utf-8');
    assert.match(quotaRobots.headers['cache-control'],/max-age=300/);assert.match(quotaRobots.body,/^User-agent: \*/);
    const quotaHome=await request(port,'/');
    assert.ok(quotaHome.headers['content-security-policy'].split(';').some(directive=>directive.trim().startsWith('img-src ')&&directive.includes('https://www.googletagmanager.com')));
    for(const asset of ['/style.css','/site.js','/analytics.js','/favicon.svg'])assert.equal((await request(port,asset)).status,200,`${asset} should load while database initialization is pending`);
    const pendingService=await request(port,'/services/website-design-development');
    assert.equal(pendingService.status,200,'service pages should remain static during database initialization');
    const quotaKey=await request(port,'/seo-test-key-12345.txt');
    assert.equal(quotaKey.status,200);assert.equal(quotaKey.body,'seo-test-key-12345');
    const pendingSitemap=await request(port,'/sitemap.xml');
    assert.equal(pendingSitemap.status,200);assert.doesNotMatch(pendingSitemap.body,/\/project\//);
    assert.match(pendingSitemap.body,/<loc>https:\/\/www\.eaglebytes\.in\/services\/website-design-development<\/loc>/);
    const pendingApi=await request(port,'/api/projects');
    assert.equal(pendingApi.status,503);assert.equal(pendingApi.headers['retry-after'],'30');
    const pendingProjects=JSON.parse(pendingApi.body);
    assert.equal(pendingProjects.fallback,true);assert.equal(pendingProjects.locked,true);
    assert.ok(pendingProjects.projects.some(project=>project.slug==='kolibri-studio'));
    assert.ok(pendingProjects.projects.every(project=>project.fallback&&project.demo_url&&project.cover===null));
    assert.ok(pendingProjects.projects.every(project=>project.source_code===undefined&&project.prompt===undefined));
    for(const project of pendingProjects.projects){
      assert.equal((await request(port,project.demo_url)).status,200);
      if(project.cover_url){
        const poster=await request(port,project.cover_url);
        assert.equal(poster.status,200,`fallback poster should load for ${project.slug}`);
        assert.match(poster.headers['content-type'],/^image\/webp/);
      }
    }
    const filteredPending=await request(port,'/api/projects?q=KOLIBRI');
    assert.deepEqual(JSON.parse(filteredPending.body).projects.map(project=>project.slug),['kolibri-studio']);
    const pendingAdminApi=await request(port,'/api/admin/projects');
    assert.equal(pendingAdminApi.status,503);assert.equal(pendingAdminApi.headers['x-robots-tag'],'noindex,nofollow,noarchive');
    fs.writeFileSync(path.join(temp,'db-release'),'release');
    const quotaStartupOutput=await waitForOutput(quotaOutput,output=>output.includes('Neon database quota exceeded'));
    assert.match(quotaStartupOutput,/continuing with static routes/);
    const quotaProjects=await request(port,'/api/projects');
    assert.equal(quotaProjects.status,503,'project reads should expose their fallback while Neon is unavailable');
    assert.equal(JSON.parse(quotaProjects.body).fallback,true);
    assert.ok(JSON.parse(quotaProjects.body).projects.length>0);
    const unavailableEnquiry=await postJson(port,'/api/contact',{name:'Test User',email:'test@example.test',message:'Test enquiry',website_confirm:''});
    assert.equal(unavailableEnquiry.status,503,'a contact form outage must not look like a saved enquiry');
    assert.match(JSON.parse(unavailableEnquiry.body).error,/not saved/i);
    assert.match(JSON.parse(unavailableEnquiry.body).error,/email link/i);
    const quotaAdminApi=await request(port,'/api/admin/projects');
    assert.equal(quotaAdminApi.status,401,'the admin API must remain authenticated while Neon is unavailable');
    const quotaSitemap=await request(port,'/sitemap.xml');
    assert.equal(quotaSitemap.status,200,'the static sitemap should remain available while Neon is unavailable');
    assert.match(quotaSitemap.body,/<loc>https:\/\/www\.eaglebytes\.in<\/loc>/);
    assert.doesNotMatch(quotaSitemap.body,/\/project\//,'the outage fallback must not invent project URLs');
    await stopChild(quotaChild);
    connectionChild=spawnPgServer('connection');
    const connectionOutput=collectOutput(connectionChild);
    let connectionReady=false;
    for(let i=0;i<80;i++){
      if(connectionChild.exitCode!==null)throw new Error(`Connection-failure test server exited with ${connectionChild.exitCode}`);
      try{const response=await request(port,'/robots.txt');if(response.status===200){connectionReady=true;break}}catch{}
      await new Promise(resolve=>setTimeout(resolve,125));
    }
    assert.equal(connectionReady,true,'connection failures should not prevent static pages from starting');
    const connectionStartupOutput=await waitForOutput(connectionOutput,output=>output.includes('Database initialization failed'));
    assert.match(connectionStartupOutput,/continuing with static routes/);
    const connectionProjects=await request(port,'/api/projects');
    assert.equal(connectionProjects.status,503);
    assert.equal(JSON.parse(connectionProjects.body).fallback,true);
    await stopChild(connectionChild);

    fallbackChild=spawnPgServer('published-cache');
    const fallbackOutput=collectOutput(fallbackChild);
    let fallbackReady=false;
    for(let i=0;i<80;i++){
      if(fallbackChild.exitCode!==null)throw new Error(`Sitemap fallback test server exited with ${fallbackChild.exitCode}`);
      try{const response=await request(port,'/');if(response.status===200){fallbackReady=true;break}}catch{}
      await new Promise(resolve=>setTimeout(resolve,125));
    }
    assert.equal(fallbackReady,true);
    assert.equal(await waitForFile(path.join(temp,'db-initialized')),true,'test database schema should initialize');
    let validatedSitemap;
    for(let i=0;i<80;i++){
      validatedSitemap=await request(port,'/sitemap.xml');
      if(validatedSitemap.body.includes(`/project/${validatedProjectSlug}`))break;
      await new Promise(resolve=>setTimeout(resolve,10));
    }
    const validatedProjectLocs=sitemapLocations(validatedSitemap.body).filter(location=>location.startsWith('https://www.eaglebytes.in/project/'));
    assert.deepEqual(validatedProjectLocs,[`https://www.eaglebytes.in/project/${validatedProjectSlug}`],'duplicate, invalid and incomplete database rows must produce only one eligible project URL');
    assert.doesNotMatch(validatedSitemap.body,/\/project\/unsafe\/slug/);
    fs.writeFileSync(path.join(temp,'db-offline'),'offline');
    const fallbackSitemap=await request(port,'/sitemap.xml');
    assert.equal(fallbackSitemap.status,200);
    assert.ok(fallbackSitemap.body.includes(`https://www.eaglebytes.in/project/${validatedProjectSlug}`),'database outage should retain the previously validated published URL');
    assert.doesNotMatch(fallbackSitemap.body,/\/project\/unsafe\/slug/);
    assert.match((await waitForOutput(fallbackOutput,output=>output.includes('Failed to include published projects in sitemap'))),/quota/);
    console.log('SEO/media smoke checks passed: database-independent startup, static SEO assets, privacy-safe diagnostics, published-URL sitemap fallback, auth headers, analytics, media delivery, caching, gzip, validators, ranges and redirects.');
  }finally{
    fs.writeFileSync(path.join(temp,'db-release'),'release');
    for(const childProcess of [quotaChild,connectionChild,fallbackChild,child])await stopChild(childProcess);
    fs.rmSync(temp,{recursive:true,force:true});
    if(portServer.listening)portServer.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1});
