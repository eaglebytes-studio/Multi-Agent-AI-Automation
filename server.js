'use strict';
const http=require('http'),fs=require('fs'),path=require('path'),crypto=require('crypto');
const zlib=require('zlib');
const {DatabaseSync}=require('node:sqlite'),{pipeline}=require('stream/promises'),{Transform}=require('stream');
const {Pool}=require('pg');
const {S3Client,PutObjectCommand,DeleteObjectCommand,HeadObjectCommand,GetObjectCommand}=require('@aws-sdk/client-s3');
const {getSignedUrl}=require('@aws-sdk/s3-request-presigner');
const getGtmId=require('./gtm-config');
const E=process.env,PORT=+E.PORT||3000,SECRET=E.JWT_SECRET||'',MAXMB=+E.MAX_UPLOAD_MB||300,MAX_ARCHIVE_BYTES=10*1024*1024;
function startupFailure(message){if(E.VERCEL==='1')throw new Error(message);console.error(message);process.exit(1)}
if(SECRET.length<24)startupFailure('Set JWT_SECRET (24+ characters) in .env');
const ROOT=__dirname,UP=path.join(ROOT,'uploads'),PUB=path.join(ROOT,'public');
const GTM_ID=getGtmId(E);
const SITE_URL='https://www.eaglebytes.in';
const LLMS_TXT=fs.readFileSync(path.join(PUB,'llms.txt'),'utf8');
const SOCIAL_PLATFORMS={
  instagram:['Instagram','instagram.com'],
  linkedin:['LinkedIn','linkedin.com'],
  facebook:['Facebook','facebook.com'],
  whatsapp:['WhatsApp','wa.me','whatsapp.com'],
  youtube:['YouTube','youtube.com','youtu.be'],
  x:['X','x.com','twitter.com'],
  tiktok:['TikTok','tiktok.com'],
  pinterest:['Pinterest','pinterest.com']
};
const DEFAULT_SITE_SETTINGS={
  brandName:'EagleBytes',
  footerDescription:'Websites, custom software, CRM, AI automation, SEO and digital marketing for businesses across India.',
  brandColor:'#c2410c',
  socialLinks:[{platform:'whatsapp',url:'https://wa.me/918910156533'}]
};
const ROBOTS_TXT=fs.readFileSync(path.join(PUB,'robots.txt'),'utf8');
const PUBLIC_PROJECT_FALLBACK=JSON.parse(fs.readFileSync(path.join(ROOT,'published-projects-fallback.json'),'utf8'));
if(!Array.isArray(PUBLIC_PROJECT_FALLBACK))throw new Error('Published project fallback must be an array');
const SITE_PAGE_DATA=JSON.parse(fs.readFileSync(path.join(ROOT,'content','site-pages.json'),'utf8'));
if(!SITE_PAGE_DATA.home||!SITE_PAGE_DATA.services||!SITE_PAGE_DATA.project)throw new Error('Unsupported site-page data format');
const SEO_PAGE_DATA_PATH=path.join(ROOT,'content','seo-page-content.json');
const SEO_PAGE_DATA=fs.existsSync(SEO_PAGE_DATA_PATH)?JSON.parse(fs.readFileSync(SEO_PAGE_DATA_PATH,'utf8')):{};
const SERVICE_PAGE_DATA=JSON.parse(fs.readFileSync(path.join(ROOT,'service-pages.json'),'utf8'));
if(SERVICE_PAGE_DATA.version!==1||!Array.isArray(SERVICE_PAGE_DATA.pages))throw new Error('Unsupported service-page data format');
const SERVICE_PAGES=new Map(SERVICE_PAGE_DATA.pages.map(page=>[page.slug,page]));
if(SERVICE_PAGES.size!==SERVICE_PAGE_DATA.pages.length)throw new Error('Duplicate service-page slug');
const SERVICE_PAGE_RENDERER=require('./scripts/generate-service-pages.js');
const DEMO_CONTENT_DIR=path.join(ROOT,'app','demo','content');
const DEMO_PAGES=new Map(fs.readdirSync(DEMO_CONTENT_DIR)
  .filter(name=>name.endsWith('.json'))
  .map(name=>{
    const page=JSON.parse(fs.readFileSync(path.join(DEMO_CONTENT_DIR,name),'utf8'));
    const slug=path.basename(name,'.json');
    if(page.slug!==slug||!Array.isArray(page.children)||!Array.isArray(page.styles)||!Array.isArray(page.scripts))throw new Error(`Invalid demo page data: ${name}`);
    return[slug,page]
  }));
if(!DEMO_PAGES.size)throw new Error('No converted demo page data found');
if(E.VERCEL!=='1')fs.mkdirSync(UP,{recursive:true});
const MEDIA_VARIANT_MANIFEST=path.join(PUB,'media','optimized','manifest.json');
let optimizedMedia={};
if(fs.existsSync(MEDIA_VARIANT_MANIFEST)){
  const manifest=JSON.parse(fs.readFileSync(MEDIA_VARIANT_MANIFEST,'utf8'));
  if(manifest.version!==1||!manifest.sources||typeof manifest.sources!=='object')throw new Error('Unsupported optimized media manifest format');
  optimizedMedia=manifest.sources
}
const DEMO_POSTER_MANIFEST=path.join(PUB,'demo','media-posters','manifest.json');
let demoPosters={};
if(fs.existsSync(DEMO_POSTER_MANIFEST)){
  const manifest=JSON.parse(fs.readFileSync(DEMO_POSTER_MANIFEST,'utf8'));
  if(manifest.version!==1||!manifest.posters||typeof manifest.posters!=='object')throw new Error('Unsupported demo poster manifest format');
  demoPosters=manifest.posters
}
const pool=E.DATABASE_URL?new Pool({connectionString:E.DATABASE_URL,max:5}):null;
const db=pool?null:(E.VERCEL==='1'?null:new DatabaseSync(path.join(ROOT,'data.db')));
let databaseInitializationComplete=!pool;
let databaseInitializationPending=Boolean(pool);
let databaseInitializationFailed=false;
const STORAGE_KEYS=['AWS_ENDPOINT_URL_S3','AWS_REGION','AWS_ACCESS_KEY_ID','AWS_SECRET_ACCESS_KEY','MEDIA_BUCKET','MEDIA_PUBLIC_URL'];
const storageComplete=STORAGE_KEYS.every(k=>E[k]);
let hasStorage=E.VERCEL==='1'?storageComplete:STORAGE_KEYS.some(k=>E[k]);
if(!E.VERCEL&&hasStorage&&STORAGE_KEYS.some(k=>!E[k])){
  startupFailure('Set all Neon Object Storage variables: '+STORAGE_KEYS.join(', '))
}
if(!E.VERCEL&&pool&&!hasStorage)startupFailure('DATABASE_URL requires Neon Object Storage configuration; Render has no persistent local uploads directory');
let MEDIA_PUBLIC_URL='';
if(hasStorage){try{const endpoint=new URL(E.AWS_ENDPOINT_URL_S3),publicUrl=new URL(E.MEDIA_PUBLIC_URL);
  if(endpoint.protocol!=='https:'||endpoint.username||endpoint.password||endpoint.search||endpoint.hash||
    publicUrl.protocol!=='https:'||publicUrl.username||publicUrl.password||publicUrl.search||publicUrl.hash||
    publicUrl.pathname.replace(/\/+$/,'').split('/').pop()!==E.MEDIA_BUCKET)throw new Error();
  MEDIA_PUBLIC_URL=publicUrl.toString().replace(/\/+$/,'')
}catch(error){if(E.VERCEL){hasStorage=false}else startupFailure('AWS_ENDPOINT_URL_S3 and MEDIA_PUBLIC_URL must be valid HTTPS URLs')}}
const PRIVATE_MEDIA_BUCKET=E.PRIVATE_MEDIA_BUCKET||'';
if(E.VERCEL==='1'&&hasStorage&&(!PRIVATE_MEDIA_BUCKET||PRIVATE_MEDIA_BUCKET===E.MEDIA_BUCKET))hasStorage=false;
const storage=hasStorage?new S3Client({region:E.AWS_REGION,endpoint:E.AWS_ENDPOINT_URL_S3,forcePathStyle:true,requestChecksumCalculation:'WHEN_REQUIRED',credentials:{accessKeyId:E.AWS_ACCESS_KEY_ID,secretAccessKey:E.AWS_SECRET_ACCESS_KEY}}):null;
const SQLITE_SCHEMA=`pragma journal_mode=WAL;pragma foreign_keys=on;
create table if not exists users(id integer primary key,email text unique not null,name text,hash text not null,role text default 'user',created_at text);
create table if not exists projects(id integer primary key,slug text unique not null,title text not null,category text,summary text,description text,live_url text,source_code text,prompt text,published integer default 1,created_at text);
create table if not exists project_archives(id integer primary key,project_id integer unique not null references projects(id) on delete cascade,filename text not null,archive_data blob not null,storage_key text,created_at text not null);
create table if not exists media(id integer primary key,project_id integer not null references projects(id) on delete cascade,kind text not null,file text not null,pos integer default 0);
create table if not exists subs(id integer primary key,user_id integer not null,plan text,status text,ends_at text,order_id text,payment_id text,amount integer,created_at text);
create table if not exists enquiries(id integer primary key,name text,email text,phone text,website text,services text,budget text,timeline text,message text,created_at text);
create table if not exists site_settings(id integer primary key check(id=1),data text not null,updated_at text not null);`;
const POSTGRES_SCHEMA=`create table if not exists users(id serial primary key,email text unique not null,name text,hash text not null,role text default 'user',created_at text);
create table if not exists projects(id serial primary key,slug text unique not null,title text not null,category text,summary text,description text,live_url text,source_code text,prompt text,published integer default 1,featured integer default 1,sort integer default 0,created_at text);
create table if not exists project_archives(id serial primary key,project_id integer unique not null references projects(id) on delete cascade,filename text not null,archive_data bytea not null,storage_key text,created_at text not null);
create table if not exists media(id serial primary key,project_id integer not null references projects(id) on delete cascade,kind text not null,file text not null,pos integer default 0);
create table if not exists subs(id serial primary key,user_id integer not null,plan text,status text,ends_at text,order_id text,payment_id text,amount integer,created_at text);
create table if not exists enquiries(id serial primary key,name text,email text,phone text,website text,services text,budget text,timeline text,message text,created_at text);
create table if not exists site_settings(id integer primary key check(id=1),data text not null,updated_at text not null);
alter table projects add column if not exists featured integer default 1;
alter table projects add column if not exists sort integer default 0;
alter table project_archives add column if not exists storage_key text;`;
async function initDb(){
  if(pool){await pool.query(POSTGRES_SCHEMA);return}
  db.exec(SQLITE_SCHEMA);
  for(const column of ['featured integer default 1','sort integer default 0'])try{db.exec('alter table projects add column '+column)}catch{}
  try{db.exec('alter table project_archives add column storage_key text')}catch{}
}
const pgSql=s=>{let i=0;return s.replace(/\?/g,()=>`$${++i}`)};
async function q(s,...a){if(pool)return(await pool.query(pgSql(s),a)).rows[0];if(!db)throw bad('Database unavailable',503);return db.prepare(s).get(...a)}
async function qa(s,...a){if(pool)return(await pool.query(pgSql(s),a)).rows;if(!db)throw bad('Database unavailable',503);return db.prepare(s).all(...a)}
async function run(s,...a){if(pool){const insert=/^\s*insert\b/i.test(s),r=await pool.query(pgSql(s)+(insert?' returning id':''),a);return{changes:r.rowCount,lastInsertRowid:r.rows[0]?.id}}if(!db)throw bad('Database unavailable',503);return db.prepare(s).run(...a)}
const now=()=>new Date().toISOString();
const PLANS={monthly:{label:'Monthly',days:30,amount:Math.round((+E.PRICE_MONTHLY||499)*100)},yearly:{label:'Yearly',days:365,amount:Math.round((+E.PRICE_YEARLY||4999)*100)}};
const MIME={'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp','image/gif':'.gif','video/mp4':'.mp4','video/webm':'.webm','video/quicktime':'.mov'};
const MIME_BY_EXT=Object.fromEntries(Object.entries(MIME).map(([type,extension])=>[extension,type]));
const MT={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.xml':'application/xml; charset=utf-8','.txt':'text/plain; charset=utf-8','.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp','.gif':'image/gif','.svg':'image/svg+xml','.woff':'font/woff','.woff2':'font/woff2','.mp3':'audio/mpeg','.mp4':'video/mp4','.webm':'video/webm','.mov':'video/quicktime'};
const MEDIA_ORIGIN=MEDIA_PUBLIC_URL?new URL(MEDIA_PUBLIC_URL).origin:'';
const CSP=`default-src 'self'; script-src 'self' 'unsafe-inline' https://checkout.razorpay.com https://www.googletagmanager.com https://www.google-analytics.com; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data: blob: ${MEDIA_ORIGIN} https://www.googletagmanager.com https://www.google-analytics.com https://*.google-analytics.com; media-src 'self' blob: ${MEDIA_ORIGIN}; connect-src 'self' https://*.razorpay.com https://www.googletagmanager.com https://www.google-analytics.com https://*.google-analytics.com; frame-src https://api.razorpay.com https://www.googletagmanager.com; object-src 'none'; base-uri 'self'; form-action 'self'`;
const DEMO_CSP="sandbox allow-scripts; default-src 'self' data: blob:; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'self'; form-action 'none'";
const DEMO_MEDIA_BOOTSTRAP=`<script>(function(){var connection=navigator.connection||navigator.mozConnection||navigator.webkitConnection,low=matchMedia('(prefers-reduced-motion: reduce)').matches||!!connection&&connection.saveData,interactionAt=0,active=null,visible=new Map(),frame=0,nativePlay=HTMLMediaElement.prototype.play;
function deferredSources(video){return video.dataset.ebSrc||video.querySelector('source[data-eb-src]')}
function load(video){if(video.dataset.ebVideoInitialized==='true')return;var sources=video.querySelectorAll('source[data-eb-src]');if(video.dataset.ebSrc)video.src=video.dataset.ebSrc;else if(sources.length)for(var i=0;i<sources.length;i++)sources[i].src=sources[i].dataset.ebSrc;else return;video.dataset.ebVideoInitialized='true';video.preload='none';video.load()}
function playVisible(){if(frame||low)return;frame=requestAnimationFrame(function(){frame=0;var next=Array.from(visible.entries()).filter(function(item){return item[0].dataset.ebAutoplay==='true'}).sort(function(a,b){return b[1]-a[1]})[0];if(next)next[0].play()})}
function register(video){if(video.dataset.ebVideoManaged==='true'||!deferredSources(video))return;video.dataset.ebVideoManaged='true';video.addEventListener('play',function(){if(active&&active!==video)active.pause();active=video});video.addEventListener('pause',function(){if(active===video)active=null});if(observer)observer.observe(video);else if(!low&&!active){load(video);if(video.dataset.ebAutoplay==='true')video.play()}}
HTMLMediaElement.prototype.play=function(){if(this instanceof HTMLVideoElement&&deferredSources(this)){if(low&&Date.now()-interactionAt>1500)return Promise.resolve();load(this);if(active&&active!==this)active.pause();active=this}return nativePlay.apply(this,arguments)};
['pointerdown','touchstart','keydown'].forEach(function(type){document.addEventListener(type,function(){interactionAt=Date.now()},true)});
var observer='IntersectionObserver'in window?new IntersectionObserver(function(entries){for(var i=0;i<entries.length;i++){var entry=entries[i],video=entry.target;if(entry.isIntersecting){visible.set(video,entry.intersectionRatio);if(video.dataset.ebAutoplay==='true')playVisible();else if(!low)load(video)}else{visible.delete(video);if(active===video)video.pause()}}},{rootMargin:'0px',threshold:[0,.2,.5]}):null;
function scan(node){if(node.nodeType!==1)return;if(node.matches('video'))register(node);node.querySelectorAll('video').forEach(register)}
document.addEventListener('DOMContentLoaded',function(){scan(document.documentElement);new MutationObserver(function(records){for(var i=0;i<records.length;i++)records[i].addedNodes.forEach(scan)}).observe(document.documentElement,{childList:true,subtree:true})});
})();</script>`;
/* helpers */
const bad=(m,s=400)=>{const e=new Error(m);e.status=s;return e};
function validateSiteSettings(data){
  if(!data||typeof data!=='object'||Array.isArray(data))throw bad('Invalid website settings');
  const brandName=String(data.brandName??'').trim(),footerDescription=String(data.footerDescription??'').trim(),brandColor=String(data.brandColor??'').trim();
  if(!brandName||brandName.length>80)throw bad('Brand name must be between 1 and 80 characters');
  if(footerDescription.length>300)throw bad('Footer description must be 300 characters or fewer');
  if(!/^#[\da-f]{6}$/i.test(brandColor))throw bad('Choose a valid 6-digit brand color');
  if(!Array.isArray(data.socialLinks)||data.socialLinks.length>12)throw bad('Add no more than 12 social links');
  const seen=new Set(),socialLinks=data.socialLinks.map(link=>{
    const platform=String(link?.platform??'').trim().toLowerCase(),rawUrl=String(link?.url??'').trim(),config=Object.hasOwn(SOCIAL_PLATFORMS,platform)?SOCIAL_PLATFORMS[platform]:null;
    if(!config)throw bad('Choose a supported social platform');
    if(seen.has(platform))throw bad('Each social platform can only be added once');
    seen.add(platform);
    if(rawUrl.length>500)throw bad('Social link URLs must be 500 characters or fewer');
    let url;
    try{url=new URL(rawUrl)}catch{throw bad(`Enter a valid ${config[0]} URL`)}
    if(url.protocol!=='https:'||url.username||url.password||!config.slice(1).some(host=>url.hostname===host||url.hostname.endsWith('.'+host)))throw bad(`Enter a valid HTTPS ${config[0]} URL`);
    return{platform,url:url.toString()}
  });
  return{brandName,footerDescription,brandColor,socialLinks}
}
async function readSiteSettings(){
  const row=await q('select data from site_settings where id=1');
  return row?validateSiteSettings(JSON.parse(row.data)):{...DEFAULT_SITE_SETTINGS,socialLinks:DEFAULT_SITE_SETTINGS.socialLinks.map(link=>({...link}))}
}
const send=(res,c,o)=>{res.writeHead(c,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store'});res.end(JSON.stringify(o))};
const SEO_DIAGNOSTIC_PATHS=new Set(['/','/robots.txt','/sitemap.xml']);
function logSeoRequest(req,res,pathname,hostname){
  const rawAgent=typeof req.headers['user-agent']==='string'?req.headers['user-agent'].toLowerCase():'';
  const uaHint=rawAgent.includes('google-inspectiontool')?'google-inspectiontool':/\bgooglebot\b/.test(rawAgent)?'googlebot':/\bbingbot\b/.test(rawAgent)?'bingbot':'other';
  const host=hostname==='www.eaglebytes.in'?'www':hostname==='eaglebytes.in'?'apex':hostname==='eaglebytes.onrender.com'?'render':'other';
  const event={event:'seo_request',timestamp:new Date().toISOString(),method:req.method==='GET'||req.method==='HEAD'?req.method:'other',path:pathname,status:res.statusCode,host,uaHint};
  const ray=req.headers['cf-ray'];
  if(typeof ray==='string'&&/^[a-f0-9]{16}-[a-z]{3,4}$/i.test(ray))event.cfRay=ray;
  console.info(JSON.stringify(event))
}
async function body(req,max=2e6){let n=0;const ch=[];for await(const c of req){n+=c.length;if(n>max)throw bad('Request too large',413);ch.push(c)}try{return JSON.parse(Buffer.concat(ch).toString()||'{}')}catch{throw bad('Invalid JSON')}}
async function binaryBody(req,max){let n=0;const chunks=[];for await(const chunk of req){n+=chunk.length;if(n>max)throw bad('File too large',413);chunks.push(chunk)}return Buffer.concat(chunks,n)}
const hashPw=pw=>{const s=crypto.randomBytes(16);return s.toString('hex')+':'+crypto.scryptSync(pw,s,64).toString('hex')};
const checkPw=(pw,st)=>{const[s,h]=st.split(':');const x=crypto.scryptSync(pw,Buffer.from(s,'hex'),64);return crypto.timingSafeEqual(x,Buffer.from(h,'hex'))};
const mac=p=>crypto.createHmac('sha256',SECRET).update(p).digest('base64url');
const token=u=>{const p=Buffer.from(JSON.stringify({id:u.id,exp:Date.now()+6048e5})).toString('base64url');return p+'.'+mac(p)};
async function who(req){if(SECRET.length<24)return null;const t=(req.headers.cookie||'').split(/;\s*/).find(s=>s.startsWith('t='));if(!t)return null;const[p,s]=t.slice(2).split('.');if(!p||!s)return null;const x=mac(p);if(s.length!==x.length||!crypto.timingSafeEqual(Buffer.from(s),Buffer.from(x)))return null;
  let d;try{d=JSON.parse(Buffer.from(p,'base64url'))}catch{return null}return d.exp>Date.now()?await q('select id,email,name,role from users where id=?',d.id)||null:null}
const cookie=(res,v,age)=>res.setHeader('Set-Cookie',`t=${v}; HttpOnly; SameSite=Lax; Path=/; Max-Age=${age}${E.NODE_ENV==='production'?'; Secure':''}`);
const hits=new Map();
function limit(req){const ip=req.socket.remoteAddress,t=Date.now(),a=(hits.get(ip)||[]).filter(x=>t-x<9e5);a.push(t);hits.set(ip,a);if(a.length>20)throw bad('Too many attempts. Try again later.',429)}
const activeSub=id=>q("select plan,ends_at from subs where user_id=? and status='active' and ends_at>? order by ends_at desc limit 1",id,now());
async function hasAccess(u){return!!u&&(u.role==='admin'||!!await activeSub(u.id))}
async function extend(uid,days){const cur=await activeSub(uid),base=Math.max(Date.now(),cur?Date.parse(cur.ends_at):0);return new Date(base+days*864e5).toISOString()}
const need=c=>{if(!c.user)throw bad('Please log in',401);return c.user};
const adm=c=>{if(need(c).role!=='admin')throw bad('Admin only',403)};
/* projects */
const F=['title','category','summary','description','live_url','source_code','prompt'];
const slugify=t=>t.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,60)||'project';
function withOptimizedMedia(item){
  if(item?.kind!=='video')return item;
  const variant=optimizedMedia[item.file];
  if(!variant)return item;
  const publicFile=value=>value?.file?`/media/optimized/${encodeURIComponent(value.file)}`:null;
  return{...item,optimization:{sourceBytes:variant.sourceBytes,desktop:{url:publicFile(variant.desktop),bytes:variant.desktop.bytes},mobile:{url:publicFile(variant.mobile),bytes:variant.mobile.bytes},poster:{url:publicFile(variant.poster),bytes:variant.poster.bytes}}}
}
const media=id=>qa('select id,kind,file from media where project_id=? order by pos,id',id).then(rows=>rows.map(withOptimizedMedia));
const demoSlug=slug=>slug==='velluto-soft-serve'?'velluto':slug;
const demoUrl=slug=>{const demo=demoSlug(slug);return DEMO_PAGES.has(demo)?`/demo/${demo}`:null};
const demoCoverImages={'velluto-soft-serve':'/demo/velluto/media/p-choco.jpg',tavola:'/demo/tavola/dishes/dish-01.webp'};
const demoCoverUrl=slug=>{
  const demo=demoSlug(slug);
  const preferred=[`${demo}/media/hero.mp4`,`${demo}/assets/hero.mp4`,`${demo}/assets/trimurti-web.mp4`];
  const source=preferred.find(item=>demoPosters[item])||Object.keys(demoPosters).find(item=>item.startsWith(`${demo}/`));
  return source?demoPosters[source]:demoCoverImages[slug]||null
};
const publicProjectFallback=(search='')=>{
  const normalizedSearch=String(search||'').toLowerCase();
  return PUBLIC_PROJECT_FALLBACK
    .filter(project=>typeof project.slug==='string'&&/^[\w-]+$/.test(project.slug)&&demoUrl(project.slug))
    .filter(project=>!normalizedSearch||(project.title+' '+project.category+' '+project.summary).toLowerCase().includes(normalizedSearch))
    .map(project=>({...project,live_url:'',demo_url:demoUrl(project.slug),cover:null,cover_url:project.cover_url||demoCoverUrl(project.slug),fallback:true}))
};
function sendPublicProjectFallback(res,search=''){
  res.setHeader('X-Robots-Tag','noindex,nofollow,noarchive');
  res.setHeader('Retry-After','30');
  return send(res,503,{error:'Live project data is temporarily unavailable.',fallback:true,locked:true,projects:publicProjectFallback(search)})
}
async function save(id,d){
  const v=F.map(k=>String(d[k]??'').trim());if(!v[0])throw bad('Title is required');
  if(v[4]&&!/^https?:\/\/\S+$/i.test(v[4]))throw bad('Link must start with http:// or https://');
  const pub=d.published?1:0,fe=d.featured?1:0,so=Math.trunc(+d.sort)||0;
  if(id){await run(`update projects set ${F.map(k=>k+'=?').join(',')},published=?,featured=?,sort=? where id=?`,...v,pub,fe,so,id);return id}
  let slug=slugify(v[0]);if(await q('select 1 from projects where slug=?',slug))slug+='-'+crypto.randomBytes(2).toString('hex');
  return Number((await run(`insert into projects(slug,${F.join(',')},published,featured,sort,created_at) values(?,${F.map(()=>'?').join(',')},?,?,?,?)`,slug,...v,pub,fe,so,now())).lastInsertRowid)}
async function dropFiles(rows){await Promise.all(rows.map(async m=>{if(storage)await storage.send(new DeleteObjectCommand({Bucket:E.MEDIA_BUCKET,Key:m.file}));else await fs.promises.rm(path.join(UP,m.file),{force:true})}))}
const indexNowKey=/^[A-Za-z0-9-]{8,128}$/.test(E.INDEXNOW_KEY||'')?E.INDEXNOW_KEY:'';
async function notifyIndexNow(paths){
  if(!indexNowKey||!paths.length)return;
  const urlList=[...new Set(paths)].map(p=>SITE_URL+p);
  try{
    const response=await fetch('https://api.indexnow.org/indexnow',{method:'POST',headers:{'Content-Type':'application/json; charset=utf-8'},signal:AbortSignal.timeout(5000),body:JSON.stringify({host:'www.eaglebytes.in',key:indexNowKey,keyLocation:`${SITE_URL}/${indexNowKey}.txt`,urlList})});
    if(!response.ok)console.error(`IndexNow notification failed with HTTP ${response.status}`);
  }catch(error){console.error('IndexNow notification failed:',error.message)}
}
/* routes */
const routes=[];const R=(m,p,fn)=>routes.push({m,re:new RegExp('^'+p.replace(/:(\w+)/g,'(?<$1>[^/]+)')+'$'),fn});
R('POST','/api/register',async c=>{limit(c.req);const d=await body(c.req),email=String(d.email||'').trim().toLowerCase(),pw=String(d.password||'');
  if(!/^\S+@\S+\.\S+$/.test(email))throw bad('Enter a valid email');if(pw.length<8)throw bad('Password must be at least 8 characters');
  if(await q('select 1 from users where email=?',email))throw bad('An account with this email already exists',409);
  const id=Number((await run('insert into users(email,name,hash,created_at) values(?,?,?,?)',email,String(d.name||'').trim().slice(0,80),hashPw(pw),now())).lastInsertRowid);
  cookie(c.res,token({id}),604800);send(c.res,200,{ok:true})});
R('POST','/api/login',async c=>{limit(c.req);const d=await body(c.req),u=await q('select * from users where email=?',String(d.email||'').trim().toLowerCase());
  if(!u||!checkPw(String(d.password||''),u.hash))throw bad('Wrong email or password',401);cookie(c.res,token(u),604800);send(c.res,200,{ok:true})});
R('POST','/api/logout',async c=>{cookie(c.res,'',0);send(c.res,200,{ok:true})});
R('GET','/api/me',async c=>send(c.res,200,{user:c.user,sub:c.user?(await activeSub(c.user.id))||null:null}));
R('GET','/api/projects',async c=>{
  const search=(c.q.get('q')||'').toLowerCase();
  try{
    const rows=(await qa("select p.id,p.slug,p.title,p.category,p.summary,p.live_url,p.featured,p.sort,(select m.kind from media m where m.project_id=p.id order by m.pos,m.id limit 1) cover_kind,(select m.file from media m where m.project_id=p.id order by m.pos,m.id limit 1) cover_file from projects p where p.published=1 order by p.id desc")).filter(r=>!search||(r.title+' '+r.category+' '+r.summary).toLowerCase().includes(search));
    const projects=rows.map(r=>({...r,demo_url:demoUrl(r.slug),cover:r.cover_file?withOptimizedMedia({kind:r.cover_kind,file:r.cover_file}):null,cover_url:demoCoverUrl(r.slug)}));
    return send(c.res,200,{locked:!(await hasAccess(c.user)),projects})
  }catch(error){
    console.error('Serving published project fallback after database failure:',error.message);
    return sendPublicProjectFallback(c.res,search)
  }
});
R('GET','/api/projects/:slug',async c=>{const p=await q('select * from projects where slug=? and (published=1 or ?)',c.p.slug,c.user?.role==='admin'?1:0);if(!p)throw bad('Project not found',404);
  const open=await hasAccess(c.user),archive=await q('select 1 from project_archives where project_id=?',p.id),o={id:p.id,slug:p.slug,title:p.title,category:p.category,summary:p.summary,description:p.description,live_url:p.live_url,demo_url:demoUrl(p.slug),media:await media(p.id),locked:!open,has_source:!!p.source_code,has_prompt:!!p.prompt,has_archive:!!archive};
  if(open){o.source_code=p.source_code;o.prompt=p.prompt}send(c.res,200,o)});
R('GET','/api/projects/:slug/download/:kind',async c=>{
  if(!c.user)throw bad('Please log in to download project files',401);
  if(!await hasAccess(c.user))throw bad('An active subscription is required',403);
  const p=await q('select id,slug,source_code,prompt from projects where slug=? and (published=1 or ?)',c.p.slug,c.user.role==='admin'?1:0);
  if(!p)throw bad('Project not found',404);
  const safeSlug=slugify(p.slug);let content,filename,type;
  if(c.p.kind==='source'&&p.source_code){content=p.source_code;filename=`${safeSlug}-source-code.txt`;type='text/plain; charset=utf-8'}
  else if(c.p.kind==='prompt'&&p.prompt){content=p.prompt;filename=`${safeSlug}-prompt.txt`;type='text/plain; charset=utf-8'}
  else if(c.p.kind==='archive'){
    const archive=await q('select archive_data,storage_key from project_archives where project_id=?',p.id);
    if(!archive)throw bad('Project ZIP not found',404);
    if(archive.storage_key){
      if(!storage||!PRIVATE_MEDIA_BUCKET)throw bad('Project ZIP storage is not configured',503);
      const location=await getSignedUrl(storage,new GetObjectCommand({Bucket:PRIVATE_MEDIA_BUCKET,Key:archive.storage_key,ResponseContentDisposition:`attachment; filename="${safeSlug}-source.zip"`,ResponseCacheControl:'private, no-store'}),{expiresIn:300});
      c.res.writeHead(302,{'Location':location,'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'});
      return c.res.end()
    }
    content=archive.archive_data;filename=`${safeSlug}-source.zip`;type='application/zip'
  }else throw bad('Project download not found',404);
  const output=Buffer.isBuffer(content)?content:content instanceof Uint8Array?Buffer.from(content):Buffer.from(String(content),'utf8');
  c.res.writeHead(200,{'Content-Type':type,'Content-Disposition':`attachment; filename="${filename}"`,'Content-Length':output.length,'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'});
  c.res.end(output)
});
R('GET','/api/plans',async c=>send(c.res,200,{plans:Object.entries(PLANS).map(([id,p])=>({id,...p})),demo:E.DEMO_PAYMENTS==='true'}));
R('POST','/api/subscribe',async c=>{const u=need(c),d=await body(c.req),p=PLANS[d.plan];if(!p)throw bad('Unknown plan');
  if(E.DEMO_PAYMENTS==='true'){await run("insert into subs(user_id,plan,status,ends_at,amount,created_at) values(?,?,'active',?,?,?)",u.id,d.plan,await extend(u.id,p.days),0,now());return send(c.res,200,{demo:true})}
  if(!E.RAZORPAY_KEY_ID||!E.RAZORPAY_KEY_SECRET)throw bad('Payments are not configured yet',503);
  const r=await fetch('https://api.razorpay.com/v1/orders',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Basic '+Buffer.from(E.RAZORPAY_KEY_ID+':'+E.RAZORPAY_KEY_SECRET).toString('base64')},body:JSON.stringify({amount:p.amount,currency:'INR',receipt:`u${u.id}-${Date.now()}`})});
  const o=await r.json();if(!r.ok)throw bad(o.error?.description||'Payment gateway error',502);
  await run("insert into subs(user_id,plan,status,order_id,amount,created_at) values(?,?,'pending',?,?,?)",u.id,d.plan,o.id,p.amount,now());
  send(c.res,200,{key:E.RAZORPAY_KEY_ID,order_id:o.id,amount:p.amount,name:'EagleBytes',description:p.label+' subscription',email:u.email})});
R('POST','/api/subscribe/verify',async c=>{const u=need(c),d=await body(c.req),oid=String(d.razorpay_order_id||''),pid=String(d.razorpay_payment_id||''),sig=String(d.razorpay_signature||'');
  const x=crypto.createHmac('sha256',E.RAZORPAY_KEY_SECRET||'').update(oid+'|'+pid).digest('hex');
  if(!sig||sig.length!==x.length||!crypto.timingSafeEqual(Buffer.from(sig),Buffer.from(x)))throw bad('Payment verification failed',400);
  const s=await q("select * from subs where order_id=? and user_id=? and status='pending'",oid,u.id);if(!s)throw bad('Order not found',404);
  await run("update subs set status='active',payment_id=?,ends_at=? where id=?",pid,await extend(u.id,PLANS[s.plan].days),s.id);send(c.res,200,{ok:true})});
R('POST','/api/contact',async c=>{limit(c.req);const d=await body(c.req),s=x=>String(x??'').trim(),name=s(d.name).slice(0,120),email=s(d.email).slice(0,160),msg=s(d.message).slice(0,5000);
  if(s(d.website_confirm))throw bad('Unable to process this request');
  if(!name)throw bad('Please enter your name');if(!/^\S+@\S+\.\S+$/.test(email))throw bad('Enter a valid email');if(!msg)throw bad('Please tell us about your project');
  try{
    await run('insert into enquiries(name,email,phone,website,services,budget,timeline,message,created_at) values(?,?,?,?,?,?,?,?,?)',name,email,s(d.phone).slice(0,40),s(d.website).slice(0,200),(Array.isArray(d.services)?d.services:[]).slice(0,10).map(x=>s(x).slice(0,60)).join(', '),s(d.budget).slice(0,60),s(d.timeline).slice(0,60),msg,now());
  }catch(error){
    console.error('Contact enquiry could not be stored:',error.code||error.name);
    throw bad('Your enquiry was not saved. Please try again later or use the email link.',503)
  }
  send(c.res,200,{ok:true})});
/* admin */
R('GET','/api/site-settings',async c=>send(c.res,200,await readSiteSettings()));
R('GET','/api/admin/site-settings',async c=>{adm(c);send(c.res,200,await readSiteSettings())});
R('PUT','/api/admin/site-settings',async c=>{adm(c);const settings=validateSiteSettings(await body(c.req));
  await run('insert into site_settings(id,data,updated_at) values(1,?,?) on conflict(id) do update set data=excluded.data,updated_at=excluded.updated_at',JSON.stringify(settings),now());
  send(c.res,200,settings)});
R('GET','/api/admin/enquiries',async c=>{adm(c);send(c.res,200,{enquiries:await qa('select * from enquiries order by id desc')})});
R('DELETE','/api/admin/enquiries/:id',async c=>{adm(c);await run('delete from enquiries where id=?',c.p.id);send(c.res,200,{ok:true})});
R('GET','/api/admin/stats',async c=>{adm(c);const [projects,users,enquiries,subscribers,revenue]=await Promise.all([
  q('select count(*) n from projects'),q('select count(*) n from users'),q('select count(*) n from enquiries'),
  q("select count(distinct user_id) n from subs where status='active' and ends_at>?",now()),
  q("select coalesce(sum(amount),0) n from subs where status='active'")]);
  send(c.res,200,{projects:Number(projects.n),users:Number(users.n),enquiries:Number(enquiries.n),subscribers:Number(subscribers.n),revenue:Number(revenue.n)/100})});
R('GET','/api/admin/projects',async c=>{adm(c);const rows=await qa('select p.*,a.filename as archive_name from projects p left join project_archives a on a.project_id=p.id order by p.id desc');
  send(c.res,200,{projects:await Promise.all(rows.map(async p=>({...p,media:await media(p.id),demo_url:demoUrl(p.slug)})))})});
R('POST','/api/admin/projects',async c=>{adm(c);const id=await save(0,await body(c.req)),p=await q('select slug,published from projects where id=?',id);if(p?.published)void notifyIndexNow(['/project/'+p.slug]);send(c.res,200,{id,slug:p?.slug})});
R('PUT','/api/admin/projects/:id',async c=>{adm(c);if(!await q('select 1 from projects where id=?',c.p.id))throw bad('Not found',404);const id=await save(+c.p.id,await body(c.req)),p=await q('select slug from projects where id=?',id);if(p)void notifyIndexNow(['/project/'+p.slug]);send(c.res,200,{id})});
R('DELETE','/api/admin/projects/:id',async c=>{adm(c);const p=await q('select slug from projects where id=?',c.p.id),archive=await q('select storage_key from project_archives where project_id=?',c.p.id);await dropFiles(await qa('select file from media where project_id=?',c.p.id));if(archive?.storage_key){if(!storage||!PRIVATE_MEDIA_BUCKET)throw bad('Private archive storage is not configured',503);await storage.send(new DeleteObjectCommand({Bucket:PRIVATE_MEDIA_BUCKET,Key:archive.storage_key}))}await run('delete from media where project_id=?',c.p.id);await run('delete from projects where id=?',c.p.id);if(p)void notifyIndexNow(['/project/'+p.slug]);send(c.res,200,{ok:true})});
R('POST','/api/admin/projects/:id/media/upload-url',async c=>{
  adm(c);if(!storage)return send(c.res,501,{error:'Direct uploads are not configured'});
  if(!await q('select 1 from projects where id=?',c.p.id))throw bad('Project not found',404);
  const d=await body(c.req),type=String(d.contentType||'').trim().toLowerCase(),extension=MIME[type],size=Number(d.size);
  if(!extension)throw bad('Allowed: JPG, PNG, WebP, GIF, MP4, WebM, MOV',415);
  if(!Number.isSafeInteger(size)||size<1||size>MAXMB*1048576)throw bad(`File too large (max ${MAXMB} MB)`,413);
  const file=crypto.randomBytes(12).toString('hex')+extension;
  const uploadUrl=await getSignedUrl(storage,new PutObjectCommand({Bucket:E.MEDIA_BUCKET,Key:file,ContentType:type,ContentLength:size,CacheControl:'public, max-age=31536000, immutable'}),{expiresIn:600});
  send(c.res,200,{file,uploadUrl})
});
R('POST','/api/admin/projects/:id/media/complete',async c=>{
  adm(c);if(!storage)throw bad('Direct uploads are not configured',503);
  if(!await q('select 1 from projects where id=?',c.p.id))throw bad('Project not found',404);
  const d=await body(c.req),file=String(d.file||''),extension=/\.([a-z0-9]+)$/i.exec(file)?.[0]?.toLowerCase(),type=MIME_BY_EXT[extension];
  if(!/^[a-f0-9]{24}\.[a-z0-9]+$/i.test(file)||!type)throw bad('Invalid uploaded file',400);
  let uploaded;
  try{uploaded=await storage.send(new HeadObjectCommand({Bucket:E.MEDIA_BUCKET,Key:file}))}
  catch(error){if(error.name==='NotFound'||error.$metadata?.httpStatusCode===404)throw bad('Upload the media file before completing it',400);throw error}
  if(!Number.isSafeInteger(uploaded.ContentLength)||uploaded.ContentLength<1||uploaded.ContentLength>MAXMB*1048576||uploaded.ContentType!==type)throw bad('Uploaded media failed validation',400);
  const result=await run('insert into media(project_id,kind,file) values(?,?,?)',c.p.id,type.startsWith('video')?'video':'image',file);
  send(c.res,200,{id:Number(result.lastInsertRowid),file})
});
R('POST','/api/admin/projects/:id/archive/upload-url',async c=>{
  adm(c);if(!storage||!PRIVATE_MEDIA_BUCKET)return send(c.res,501,{error:'Private archive storage is not configured'});
  const project=await q('select slug from projects where id=?',c.p.id);if(!project)throw bad('Project not found',404);
  const size=Number((await body(c.req)).size);
  if(!Number.isSafeInteger(size)||size<22||size>MAX_ARCHIVE_BYTES)throw bad('ZIP must be between 22 bytes and 10 MB',413);
  const key=`archives/${crypto.randomBytes(24).toString('hex')}.zip`;
  const uploadUrl=await getSignedUrl(storage,new PutObjectCommand({Bucket:PRIVATE_MEDIA_BUCKET,Key:key,ContentType:'application/zip',ContentLength:size,CacheControl:'private, no-store'}),{expiresIn:600});
  send(c.res,200,{key,uploadUrl})
});
R('POST','/api/admin/projects/:id/archive/complete',async c=>{
  adm(c);if(!storage||!PRIVATE_MEDIA_BUCKET)throw bad('Private archive storage is not configured',503);
  const project=await q('select slug from projects where id=?',c.p.id);if(!project)throw bad('Project not found',404);
  const d=await body(c.req),key=String(d.key||'');
  if(!/^archives\/[a-f0-9]{48}\.zip$/i.test(key))throw bad('Invalid uploaded ZIP',400);
  let uploaded;
  try{uploaded=await storage.send(new HeadObjectCommand({Bucket:PRIVATE_MEDIA_BUCKET,Key:key}))}
  catch(error){if(error.name==='NotFound'||error.$metadata?.httpStatusCode===404)throw bad('Upload the ZIP before completing it',400);throw error}
  if(!Number.isSafeInteger(uploaded.ContentLength)||uploaded.ContentLength<22||uploaded.ContentLength>MAX_ARCHIVE_BYTES||uploaded.ContentType!=='application/zip')throw bad('Uploaded ZIP failed validation',400);
  const firstBytes=await storage.send(new GetObjectCommand({Bucket:PRIVATE_MEDIA_BUCKET,Key:key,Range:'bytes=0-3'}));
  const signature=Buffer.from(await firstBytes.Body.transformToByteArray()).subarray(0,4).toString('hex');
  if(!['504b0304','504b0506','504b0708'].includes(signature))throw bad('The uploaded file is not a ZIP archive',415);
  const filename=`${slugify(project.slug)}-source.zip`,existing=await q('select storage_key from project_archives where project_id=?',c.p.id);
  try{await run('insert into project_archives(project_id,filename,archive_data,storage_key,created_at) values(?,?,?,?,?) on conflict(project_id) do update set filename=excluded.filename,archive_data=excluded.archive_data,storage_key=excluded.storage_key,created_at=excluded.created_at',c.p.id,filename,Buffer.alloc(0),key,now())}
  catch(error){console.error('Project ZIP reference could not be stored:',error.message);throw bad('Could not store the ZIP reference. Check database availability and retry.',503)}
  if(existing?.storage_key&&existing.storage_key!==key)await storage.send(new DeleteObjectCommand({Bucket:PRIVATE_MEDIA_BUCKET,Key:existing.storage_key}));
  send(c.res,200,{filename,bytes:uploaded.ContentLength})
});
R('PUT','/api/admin/projects/:id/archive',async c=>{
  adm(c);const project=await q('select slug from projects where id=?',c.p.id);if(!project)throw bad('Project not found',404);
  const type=(c.req.headers['content-type']||'').split(';')[0].trim().toLowerCase();
  if(!['application/zip','application/x-zip-compressed','application/octet-stream'].includes(type))throw bad('Upload a ZIP archive',415);
  const length=Number(c.req.headers['content-length']);
  if(!Number.isSafeInteger(length)||length<22||length>MAX_ARCHIVE_BYTES)throw bad('ZIP must be between 22 bytes and 10 MB',413);
  const archive=await binaryBody(c.req,MAX_ARCHIVE_BYTES);
  if(archive.length!==length)throw bad('Upload size did not match declared content length');
  const signature=archive.subarray(0,4).toString('hex');
  if(!['504b0304','504b0506','504b0708'].includes(signature))throw bad('The uploaded file is not a ZIP archive',415);
  const filename=`${slugify(project.slug)}-source.zip`;
  const existing=await q('select storage_key from project_archives where project_id=?',c.p.id);
  try{await run('insert into project_archives(project_id,filename,archive_data,storage_key,created_at) values(?,?,?,null,?) on conflict(project_id) do update set filename=excluded.filename,archive_data=excluded.archive_data,storage_key=null,created_at=excluded.created_at',c.p.id,filename,archive,now())}
  catch(error){console.error('Project ZIP could not be stored:',error.message);throw bad('Could not store the ZIP. Check database availability and storage quota, then retry.',503)}
  if(existing?.storage_key&&storage&&PRIVATE_MEDIA_BUCKET)await storage.send(new DeleteObjectCommand({Bucket:PRIVATE_MEDIA_BUCKET,Key:existing.storage_key}));
  send(c.res,200,{filename,bytes:archive.length})
});
R('POST','/api/admin/projects/:id/media',async c=>{adm(c);if(!await q('select 1 from projects where id=?',c.p.id))throw bad('Project not found',404);
  const type=(c.req.headers['content-type']||'').split(';')[0].trim().toLowerCase(),ext=MIME[type];if(!ext)throw bad('Allowed: JPG, PNG, WebP, GIF, MP4, WebM, MOV',415);
  const len=+c.req.headers['content-length']||0;if(!len||len>MAXMB*1048576)throw bad(`File too large (max ${MAXMB} MB)`,413);
  const name=crypto.randomBytes(12).toString('hex')+ext,fp=path.join(UP,name);let n=0;
  const meter=new Transform({transform(ch,enc,cb){n+=ch.length;if(n>MAXMB*1048576)return cb(bad('File too large',413));cb(null,ch)},flush(cb){if(n!==len)return cb(bad('Upload size did not match declared content length'));cb()}});
  try{if(storage)await storage.send(new PutObjectCommand({Bucket:E.MEDIA_BUCKET,Key:name,Body:c.req.pipe(meter),ContentLength:len,ContentType:type,CacheControl:'public, max-age=31536000, immutable'}));
    else await pipeline(c.req,meter,fs.createWriteStream(fp))}catch(e){if(!storage)await fs.promises.rm(fp,{force:true});throw e}
  const id=Number((await run('insert into media(project_id,kind,file) values(?,?,?)',c.p.id,type.startsWith('video')?'video':'image',name)).lastInsertRowid);send(c.res,200,{id,file:name})});
R('DELETE','/api/admin/media/:id',async c=>{adm(c);const m=await q('select * from media where id=?',c.p.id);if(m){await dropFiles([m]);await run('delete from media where id=?',m.id)}send(c.res,200,{ok:true})});
R('GET','/api/admin/users',async c=>{adm(c);const rows=await qa('select id,email,name,role,created_at from users order by id desc');
  send(c.res,200,{users:await Promise.all(rows.map(async u=>({...u,sub:await activeSub(u.id)||null})))})});
R('POST','/api/admin/users/:id/grant',async c=>{adm(c);const d=await body(c.req),days=Math.min(3650,Math.max(1,+d.days||30));if(!await q('select 1 from users where id=?',c.p.id))throw bad('User not found',404);
  await run("insert into subs(user_id,plan,status,ends_at,amount,created_at) values(?,'manual','active',?,0,?)",c.p.id,await extend(+c.p.id,days),now());send(c.res,200,{ok:true})});
R('POST','/api/admin/users/:id/revoke',async c=>{adm(c);await run("update subs set status='revoked' where user_id=? and status='active'",c.p.id);send(c.res,200,{ok:true})});
/* static */
const PUBLIC_STATIC_PAGES=[
  {path:'/',changefreq:'weekly',priority:'1.0'},
  {path:'/about',changefreq:'monthly',priority:'0.8'},
  {path:'/services',changefreq:'monthly',priority:'0.9'},
  {path:'/solutions',changefreq:'monthly',priority:'0.9'},
  {path:'/portfolio',changefreq:'weekly',priority:'0.9'},
  {path:'/pricing',changefreq:'monthly',priority:'0.7'},
  {path:'/privacy-policy',changefreq:'yearly',priority:'0.3'},
  {path:'/terms-of-service',changefreq:'yearly',priority:'0.3'}
];
PUBLIC_STATIC_PAGES.push(...[...SERVICE_PAGES.values()].map(page=>({
  path:`/services/${page.slug}`,changefreq:'monthly',priority:'0.8'
})));
let lastKnownPublishedProjectPaths=[];
const PRIVATE_PAGE_PATHS=new Set(['/admin','/account','/login','/register']);
const projectContent=project=>[...new Set([project.summary,project.description]
  .map(value=>String(value||'').replace(/\s+/g,' ').trim())
  .filter(Boolean))].join(' ');
const projectDescription=project=>{
  let description=projectContent(project);
  if(description.length>160){const clipped=description.slice(0,157);description=`${clipped.slice(0,clipped.lastIndexOf(' '))}...`}
  return description
};
const indexableProject=project=>String(project?.title||'').trim().length>=3&&projectContent(project).length>=40;
const publishedProjectPath=project=>{
  if(typeof project?.slug!=='string'||!/^[\w-]+$/.test(project.slug))return null;
  if(!indexableProject(project))return null;
  return`/project/${project.slug}`
};
const validatedPublishedProjectPaths=rows=>[...new Set(rows.map(publishedProjectPath).filter(Boolean))];
const xmlEscape=value=>String(value).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&apos;');
const HTML_BOOLEAN_ATTRIBUTES=new Set(['allowfullscreen','async','autofocus','autoplay','checked','controls','default','defer','disabled','formnovalidate','hidden','ismap','loop','multiple','muted','nomodule','novalidate','open','playsinline','readonly','required','reversed','selected']);
const HTML_VOID_ELEMENTS=new Set(['area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr']);
const HTML_ATTRIBUTE_NAMES={className:'class',htmlFor:'for',tabIndex:'tabindex',readOnly:'readonly',maxLength:'maxlength',minLength:'minlength',colSpan:'colspan',rowSpan:'rowspan',crossOrigin:'crossorigin',httpEquiv:'http-equiv',acceptCharset:'accept-charset',viewbox:'viewBox',preserveaspectratio:'preserveAspectRatio',viewBox:'viewBox',preserveAspectRatio:'preserveAspectRatio',clipPath:'clip-path',clipRule:'clip-rule',fillOpacity:'fill-opacity',fillRule:'fill-rule',fontFamily:'font-family',fontSize:'font-size',fontWeight:'font-weight',markerEnd:'marker-end',strokeDasharray:'stroke-dasharray',strokeDashoffset:'stroke-dashoffset',strokeLinecap:'stroke-linecap',strokeLinejoin:'stroke-linejoin',strokeMiterlimit:'stroke-miterlimit',strokeOpacity:'stroke-opacity',strokeWidth:'stroke-width',stopColor:'stop-color',stopOpacity:'stop-opacity',textAnchor:'text-anchor',xlinkHref:'xlink:href',xmlSpace:'xml:space'};
const HTML_ELEMENT_NAMES={clippath:'clipPath',foreignobject:'foreignObject',lineargradient:'linearGradient',radialgradient:'radialGradient',textpath:'textPath'};
const escapeHtml=value=>String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
function renderAttributes(attributes={}){
  return Object.entries(attributes).flatMap(([name,value])=>{
    if(/^on/i.test(name)||! /^[a-zA-Z_:][\w:.-]*$/.test(name))return[];
    const attribute=HTML_ATTRIBUTE_NAMES[name]||name;
    if(value===false||value===null||value===undefined)return[];
    if(value===true){
      if(HTML_BOOLEAN_ATTRIBUTES.has(attribute.toLowerCase()))return[` ${attribute}`];
      return[` ${attribute}=""`]
    }
    return[` ${attribute}="${escapeHtml(value)}"`]
  }).join('')
}
function renderMarkup(nodes=[]){
  return nodes.map(node=>{
    if(typeof node==='string')return escapeHtml(node);
    if(!node||typeof node!=='object'||typeof node.tag!=='string')return'';
    const tag=HTML_ELEMENT_NAMES[node.tag]||node.tag;
    if(!/^[a-zA-Z][\w.-]*$/.test(tag))return'';
    const opening=`<${tag}${renderAttributes(node.attrs)}>`;
    if(HTML_VOID_ELEMENTS.has(node.tag))return opening;
    const children=(node.children||[]).map(child=>{
      if(tag.toLowerCase()==='script'&&typeof child==='string')return child.replace(/<\/script/gi,'<\\/script');
      return renderMarkup([child])
    }).join('');
    return`${opening}${children}</${tag}>`
  }).join('')
}
function renderSitePage(page){
  const headLinks=(page.headLinks||[]).map(link=>`<link${renderAttributes(link)}>`).join('');
  const styles=(page.styles||[]).map(style=>typeof style==='string'
    ?`<link rel="stylesheet" href="${escapeHtml(style)}">`
    :`<link${renderAttributes(style)}>`).join('');
  const inlineStyles=(page.inlineStyles||[]).map(style=>`<style>${String(style).replace(/<\/style/gi,'<\\/style')}</style>`).join('');
  const scripts=(page.scripts||[]).filter(src=>src!=='/analytics.js'&&src!=='/interaction-guard.js')
    .map(src=>`<script defer src="${escapeHtml(src)}"></script>`).join('');
  const htmlAttrs=renderAttributes({lang:'en',...(page.htmlAttrs||{})});
  const bodyAttrs=renderAttributes(page.bodyAttrs);
  return`<!doctype html><html${htmlAttrs}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">${headLinks}${styles}${inlineStyles}<link rel="icon" href="/favicon.svg" type="image/svg+xml"><title>${escapeHtml(page.title||'')}</title><meta name="description" content="${escapeHtml(page.description||'')}"></head><body${bodyAttrs}>${renderMarkup(page.content)}${scripts}</body></html>`
}
function renderDemoPage(page){
  const metas=(page.meta||[]).map(meta=>`<meta${renderAttributes(meta)}>`).join('');
  const styles=(page.styles||[]).map(style=>`<link${renderAttributes(style)}>`).join('');
  const renderScript=script=>{
    const{children,head,...attributes}=script;
    return renderMarkup([{tag:'script',attrs:attributes,children:children||[]}])
  };
  const headScripts=(page.scripts||[]).filter(script=>script.head).map(renderScript).join('');
  const scripts=(page.scripts||[]).filter(script=>!script.head).map(renderScript).join('');
  const head=typeof page.headHtml==='string'?page.headHtml:`<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${escapeHtml(page.title||'')}</title><meta name="description" content="${escapeHtml(page.description||'')}">${metas}${styles}`;
  const body=typeof page.bodyHtml==='string'?page.bodyHtml:renderMarkup(page.children);
  const htmlAttrs=renderAttributes({lang:'en',...(page.htmlAttrs||{})});
  const bodyAttrs=renderAttributes(page.bodyAttrs);
  return`<!doctype html><html${htmlAttrs}><head>${head}${headScripts}</head><body${bodyAttrs}>${body}${scripts}</body></html>`
}
function seoInject(html,pathname,metadata){
  const canonicalPath=pathname==='/'?'/':pathname.replace(/\/+$/,'');
  const isDemo=canonicalPath.startsWith('/demo/');
  const privatePage=PRIVATE_PAGE_PATHS.has(canonicalPath)||canonicalPath==='/404'||canonicalPath.startsWith('/api/');
  const noIndex=privatePage||metadata?.noIndex===true;
  const canonicalUrl=SITE_URL+(canonicalPath==='/'?'':canonicalPath);
  const canonical=canonicalPath==='/404'?'':`<link rel="canonical" href="${canonicalUrl}">`;
  const robots=noIndex?'<meta name="robots" content="noindex,nofollow,noarchive">':'<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">';
  const titleMatch=html.match(/<title[^>]*>(.*?)<\/title>/i);
  const descriptionMatch=html.match(/<meta\s+name=(["'])description\1\s+content=(["'])(.*?)\2/i);
  const decodeHtml=value=>String(value).replace(/&(?:amp|lt|gt|quot|apos|#39);/gi,entity=>({'&amp;':'&','&lt;':'<','&gt;':'>','&quot;':'"','&apos;':"'",'&#39;':"'"}[entity.toLowerCase()]));
  const title=metadata?.title|| (titleMatch?decodeHtml(titleMatch[1].replace(/<[^>]+>/g,'')):'');
  const hasMetadataDescription=metadata&&Object.hasOwn(metadata,'description');
  const description=hasMetadataDescription?String(metadata.description||''):(descriptionMatch?decodeHtml(descriptionMatch[3]):'');
  if(metadata?.title)html=html.replace(/<title[^>]*>.*?<\/title>/i,`<title>${xmlEscape(metadata.title)}</title>`);
  if(hasMetadataDescription){
    html=description
      ?html.replace(/<meta\s+name=["']description["'][^>]*>/i,`<meta name="description" content="${xmlEscape(description)}">`)
      :html.replace(/<meta\s+name=["']description["'][^>]*>/i,'')
  }
  const imageUrl=SITE_URL+'/media/hero-poster-4d6250b3bf44.webp';
  const og=`<meta property="og:locale" content="en_IN"><meta property="og:site_name" content="EagleBytes"><meta property="og:type" content="${canonicalPath.startsWith('/project/')?'article':'website'}"><meta property="og:url" content="${canonicalUrl}">${title?`<meta property="og:title" content="${xmlEscape(title)}"><meta name="twitter:title" content="${xmlEscape(title)}">`:''}${description?`<meta property="og:description" content="${xmlEscape(description)}"><meta name="twitter:description" content="${xmlEscape(description)}">`:''}<meta property="og:image" content="${imageUrl}"><meta property="og:image:alt" content="EagleBytes web design and development studio"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="${imageUrl}">`;
  const organizationId=SITE_URL+'/#organization',websiteId=SITE_URL+'/#website',pageId=canonicalUrl+'#webpage';
  const organization={"@context":"https://schema.org","@type":"Organization","@id":organizationId,"name":"EagleBytes","url":SITE_URL,"logo":{"@type":"ImageObject","url":SITE_URL+"/favicon.svg"},"email":"hello@eaglebytes.in","telephone":"+91-89101-56533","areaServed":[{"@type":"City","name":"Kolkata"},{"@type":"AdministrativeArea","name":"West Bengal"},{"@type":"Country","name":"India"}],"contactPoint":{"@type":"ContactPoint","telephone":"+91-89101-56533","email":"hello@eaglebytes.in","contactType":"customer service","areaServed":"IN"}};
  const localBusiness={"@context":"https://schema.org","@type":"ProfessionalService","@id":SITE_URL+"/#localbusiness","name":"EagleBytes","url":SITE_URL,"image":SITE_URL+"/eaglebytes-logo-light.png","email":"hello@eaglebytes.in","telephone":"+91-89101-56533","address":{"@type":"PostalAddress","addressLocality":"Kolkata","addressRegion":"West Bengal","addressCountry":"IN"},"areaServed":[{"@type":"City","name":"Kolkata"},{"@type":"Country","name":"India"}],"parentOrganization":{"@id":organizationId}};
  const website={"@context":"https://schema.org","@type":"WebSite","@id":websiteId,"name":"EagleBytes","url":SITE_URL,"publisher":{"@id":organizationId},"inLanguage":"en-IN"};
  const pageSchema={"@context":"https://schema.org","@type":"WebPage","@id":pageId,"name":title,...(description?{description}:{}),"url":canonicalUrl,"inLanguage":"en-IN","isPartOf":{"@id":websiteId},"about":{"@id":organizationId}};
  if(metadata?.category)pageSchema.about={"@type":"CreativeWork","name":title,"genre":metadata.category};
  const servicePage=metadata?.service;
  const services=canonicalPath==='/services'?{"@context":"https://schema.org","@type":"ItemList","itemListElement":[...SERVICE_PAGES.values()].map((service,index)=>({"@type":"ListItem","position":index+1,"item":{"@type":"Service","name":service.name,"url":SITE_URL+`/services/${service.slug}`,"provider":{"@id":organizationId}}}))}:null;
  const serviceSchema=servicePage?{"@context":"https://schema.org","@type":"Service","@id":canonicalUrl+"#service","name":servicePage.name,"serviceType":servicePage.name,"description":servicePage.description,"url":canonicalUrl,"provider":{"@id":organizationId},"areaServed":[{"@type":"City","name":"Kolkata"},{"@type":"Country","name":"India"}]}:null;
  const faqSchema=servicePage&&Array.isArray(servicePage.faqs)&&servicePage.faqs.length?{"@context":"https://schema.org","@type":"FAQPage","@id":canonicalUrl+"#faq","mainEntity":servicePage.faqs.map(faq=>({"@type":"Question","name":faq.question,"acceptedAnswer":{"@type":"Answer","text":faq.answer}}))}:null;
  const pageNames={'/':'Home','/about':'About','/services':'Services','/solutions':'Solutions','/portfolio':'Portfolio','/pricing':'Pricing','/privacy-policy':'Privacy Policy','/terms-of-service':'Terms of Service'};
  let breadcrumbName=metadata?.breadcrumbName||pageNames[canonicalPath]||title;
  let breadcrumbItems=[{name:'Home',url:SITE_URL}];
  if(canonicalPath.startsWith('/services/'))breadcrumbItems.push({name:'Services',url:SITE_URL+'/services'});
  else if(canonicalPath.startsWith('/project/'))breadcrumbItems.push({name:'Portfolio',url:SITE_URL+'/portfolio'});
  if(canonicalPath!=='/')breadcrumbItems.push({name:breadcrumbName,url:canonicalUrl});
  const breadcrumbs=canonicalPath==='/'?null:{"@context":"https://schema.org","@type":"BreadcrumbList","@id":canonicalUrl+"#breadcrumb","itemListElement":breadcrumbItems.map((item,index)=>({"@type":"ListItem","position":index+1,"name":item.name,"item":item.url}))};
  const structuredData=noIndex||isDemo?'':[organization,localBusiness,website,pageSchema,...(breadcrumbs?[breadcrumbs]:[]),...(services?[services]:[]),...(serviceSchema?[serviceSchema]:[]),...(faqSchema?[faqSchema]:[])].map(value=>`<script type="application/ld+json">${JSON.stringify(value).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/&/g,'\\u0026')}</script>`).join('');
  const tags=`${canonical}\n${robots}\n${og}\n${structuredData}`;
  const headEnd=html.search(/<\/head\s*>/i);
  const seoHtml=headEnd>=0?html.slice(0,headEnd)+tags+html.slice(headEnd):tags+html;
  const h1Overrides={
    '/services':'Website, software and digital marketing services',
    '/solutions':'Digital solutions for healthcare, finance, education and more',
    '/portfolio':'Website and software projects',
    '/pricing':'Website and software project pricing'
  };
  const h1Override=h1Overrides[canonicalPath];
  let headingHtml=seoHtml;
  if(h1Override){
    headingHtml=/<h1\b/i.test(seoHtml)
      ?seoHtml.replace(/<h1\b[^>]*>[\s\S]*?<\/h1>/i,`<h1>${xmlEscape(h1Override)}</h1>`)
      :seoHtml.replace(/<main\b[^>]*>/i,match=>{
        const pageKey=canonicalPath.slice(1);
        const intro=SEO_PAGE_DATA[pageKey]?.intro||'';
        const industryItems=Array.isArray(SEO_PAGE_DATA[pageKey]?.industries)
          ?SEO_PAGE_DATA[pageKey].industries.map(industry=>`<li>${xmlEscape(industry.title)}: ${xmlEscape(industry.description)}</li>`).join('')
          :'';
        const projectItems=canonicalPath==='/portfolio'
          ?PUBLIC_PROJECT_FALLBACK.map(project=>`<li><a href="/project/${encodeURIComponent(project.slug)}">${xmlEscape(project.title)}</a></li>`).join('')
          :'';
        return`${match}<h1>${xmlEscape(h1Override)}</h1>${intro?`<p>${xmlEscape(intro)}</p>`:''}${industryItems?`<ul>${industryItems}</ul>`:''}${projectItems?`<ul>${projectItems}</ul>`:''}<p><a href="/services">Explore EagleBytes services</a></p>`;
      });
  }
  const seoIntro=canonicalPath==='/'?null:(SEO_PAGE_DATA[canonicalPath.slice(1)]?.intro);
  const introHtml=seoIntro
    ?headingHtml
        .replace(/<h1\b[^>]*>[\s\S]*?<\/h1>\s*<p>[\s\S]*?<\/p>/i,`<h1>${xmlEscape(h1Overrides[canonicalPath] || '')}</h1><p>${xmlEscape(seoIntro)}</p>`)
        .replace(/<p\b[^>]*class=["'][^"']*\blead\b[^"']*["'][^>]*>[\s\S]*?<\/p>/i,`<p class="lead">${xmlEscape(seoIntro)}</p>`)
    :headingHtml;
  const portfolioHtml=canonicalPath==='/portfolio'
    ?introHtml.replace(/<main\b[^>]*>/i,match=>`${match}<ul>${PUBLIC_PROJECT_FALLBACK.map(project=>`<li><a href="/project/${encodeURIComponent(project.slug)}">${xmlEscape(project.title)}</a></li>`).join('')}</ul>`)
    :introHtml;
  let finalHtml=portfolioHtml.replace(/<h3\b([^>]*\bid=["']capt["'][^>]*)><\/h3>/gi,'<h3$1>Selected EagleBytes project</h3>');
  if(servicePage&&!/<main\b[^>]*id=["']app["']/i.test(finalHtml)){
    const faqItems=Array.isArray(servicePage.faqs)?servicePage.faqs.map(faq=>`<h3>${xmlEscape(faq.question)}</h3><p>${xmlEscape(faq.answer)}</p>`).join(''):'';
    const deliverables=Array.isArray(servicePage.deliverables)?`<h2>What a scoped project may include</h2><ul>${servicePage.deliverables.map(item=>`<li>${xmlEscape(item)}</li>`).join('')}</ul>`:'';
    const serviceMarkup=`<main id="app" class="pg"><article><h1>${xmlEscape(servicePage.name)}</h1><p>${xmlEscape(servicePage.intro)}</p><h2>When this service fits</h2><p>${xmlEscape(servicePage.fit||'')}</p>${deliverables}<h2>Technology and scope</h2><p>${xmlEscape(servicePage.technology||'')}</p><h2>Frequently asked questions</h2>${faqItems}<p><a href="/portfolio">Browse EagleBytes portfolio</a> · <a href="/services">Explore all services</a></p></article></main>`;
    if(/<h1\b/i.test(finalHtml)){
     finalHtml=finalHtml.replace(/<main\b([^>]*)>/i,`<main id="app" class="pg"$1>`);
    }else{
     finalHtml=finalHtml.replace(/<body\b[^>]*>/i,match=>`${match}${serviceMarkup}`);
    }
  }
  return finalHtml;
}
function deferDemoVideoSources(html,slug){
  if(!slug)return html;
  let changed=false;
  html=html.replace(/<video\b[^>]*>[\s\S]*?<\/video\s*>/gi,video=>{
    const opening=video.match(/^<video\b[^>]*>/i);
    if(!opening)return video;
    let tag=opening[0],sourceUrl='';
    tag=tag.replace(/(\s)src=(["'])(.*?)\2/i,(all,space,quote,value)=>{sourceUrl=value;changed=true;return`${space}data-eb-src=${quote}${value}${quote}`});
    const autoplay=/\sautoplay(?:\s|=|>)/i.test(tag);
    if(autoplay){tag=tag.replace(/\s+autoplay(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?/i,'');tag=tag.replace(/>$/,' data-eb-autoplay="true">');changed=true}
    if(/\spreload\s*=/i.test(tag))tag=tag.replace(/\s+preload\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/i,' preload="none"');
    else tag=tag.replace(/>$/,' preload="none">');
    let rest=video.slice(opening[0].length).replace(/(<source\b[^>]*>)/gi,source=>{
      return source.replace(/(\s)src=(["'])(.*?)\2/i,(all,space,quote,value)=>{sourceUrl=sourceUrl||value;changed=true;return`${space}data-eb-src=${quote}${value}${quote}`})
    });
    if(!/\sposter\s*=/i.test(tag)){
      let poster='/media/video-poster-placeholder.svg';
      try{const source=new URL(sourceUrl,`https://www.eaglebytes.in/demo/${slug}/`),prefix='/demo/';if(source.pathname.startsWith(prefix))poster=demoPosters[source.pathname.slice(prefix.length)]||poster}catch{}
      tag=tag.replace(/>$/,' poster="'+poster+'">');
    }
    return tag+rest;
  });
  return changed?html.replace(/<\/head\s*>/i,DEMO_MEDIA_BOOTSTRAP+'</head>'):html;
}
function respondHtml(req,res,html,pathname,{cache='no-cache',metadata,demoSlug}={}){
  if(demoSlug)html=deferDemoVideoSources(html,demoSlug);
  html=seoInject(html,pathname,metadata);
  if(!demoSlug){
    const head=html.search(/<\/head\s*>/i);
    const serviceLinks=JSON.stringify([...SERVICE_PAGES.values()].map(({slug,name})=>({slug,name}))).replace(/</g,'\\u003c');
    const gtmHead=`<script>window.GTM_ID=${JSON.stringify(GTM_ID)};window.SERVICE_DETAIL_PAGES=${serviceLinks};window.dataLayer=window.dataLayer||[];window.gtag=window.gtag||function(){window.dataLayer.push(arguments)};window.gtag("consent","default",{analytics_storage:"denied",ad_storage:"denied",ad_user_data:"denied",ad_personalization:"denied"});window.gtag("js",new Date());window.loadTagManager=function(){if(window.__gtmStarted||!window.GTM_ID)return;window.__gtmStarted=true;window.dataLayer.push({"gtm.start":Date.now(),event:"gtm.js"});var s=document.createElement("script");s.async=true;s.src="https://www.googletagmanager.com/gtm.js?id="+encodeURIComponent(window.GTM_ID);document.head.appendChild(s)};</script><script defer src="/analytics.js"></script>`;
    html=head>=0?html.slice(0,head)+gtmHead+html.slice(head):gtmHead+html;
  }
  const guard='<script src="/interaction-guard.js" defer></script>';
  const body=html.search(/<\/body\s*>/i),end=html.search(/<\/html\s*>/i);
  const at=body>=0?body:end>=0?end:html.length;
  const output=Buffer.concat([Buffer.from(html.slice(0,at)),Buffer.from(guard),Buffer.from(html.slice(at))]);
  const bodyEtag=`W/"${crypto.createHash('sha256').update(output).digest('base64url')}"`;
  const headers={'Content-Type':MT['.html'],'Cache-Control':cache,'X-Content-Type-Options':'nosniff','ETag':bodyEtag,'Vary':'Accept-Encoding'};
  if(isNotModified(req,bodyEtag,NaN)){res.writeHead(304,headers);return res.end()}
  const compress=acceptsGzip(req)&&output.length>=1024;
  const responseBody=compress?zlib.gzipSync(output):output;
  if(compress){headers['Content-Encoding']='gzip';headers.Vary='Accept-Encoding'}
  headers['Content-Length']=responseBody.length;
  res.writeHead(200,headers);
  if(req.method==='HEAD')return res.end();
  res.end(responseBody)
}
function notFound(req,res){
  const html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found – EagleBytes</title><link rel="stylesheet" href="/site.css"></head><body><main class="wrap"><h1>Page not found.</h1><p>The page may have moved or the address may be wrong.</p><a class="btn" href="/">Back to EagleBytes home</a></main></body></html>';
  const output=Buffer.from(seoInject(html,'/404'));
  res.writeHead(404,{'Content-Type':MT['.html'],'Cache-Control':'no-store','X-Robots-Tag':'noindex,nofollow,noarchive','X-Content-Type-Options':'nosniff','Content-Length':output.length});
  if(req.method==='HEAD')return res.end();res.end(output)
}
function isNotModified(req,etag,mtime){
  const requestTag=req.headers['if-none-match'];
  if(requestTag)return requestTag.split(/\s*,\s*/).some(tag=>tag==='*'||tag===etag||tag.replace(/^W\//,'')===etag.replace(/^W\//,''));
  const since=req.headers['if-modified-since'];return!!since&&Math.floor(mtime/1000)<=Math.floor(Date.parse(since)/1000)
}
function cachePolicy(fp,cache){
  if(cache==='no-store')return cache;
  const name=path.basename(fp);
  if(cache.includes('immutable')||fp.includes(path.sep+'_next'+path.sep+'static'+path.sep)||/[-.][a-f0-9]{12}\.[^.]+$/i.test(name))return'public, max-age=31536000, immutable';
  if(/\.(?:avif|gif|jpe?g|mp3|mp4|mov|png|svg|webm|webp|woff2?)$/i.test(name))return'public, max-age=86400, stale-while-revalidate=604800';
  return cache
}
function acceptsGzip(req){return(req.headers['accept-encoding']||'').split(',').some(entry=>{const parts=entry.trim().split(';'),encoding=parts.shift().trim().toLowerCase(),quality=parts.map(v=>v.trim()).find(v=>v.startsWith('q='));return encoding==='gzip'&&(!quality||Number(quality.slice(2))>0)})}
function file(req,res,fp,cache,metadata,status=200){fs.stat(fp,(e,st)=>{if(e||!st.isFile()){if(status!==404)return notFound(req,res);res.writeHead(404);return res.end('Not found')}
  const effectiveCache=cachePolicy(fp,cache),etag=`W/"${st.size.toString(16)}-${Math.trunc(st.mtimeMs).toString(16)}"`,lastModified=st.mtime.toUTCString();
  if(path.extname(fp)==='.html'){return fs.readFile(fp,(readErr,content)=>{if(readErr){res.writeHead(500);return res.end('Server error')}
    const guard=Buffer.from('<script src="/interaction-guard.js" defer></script>');
    let html=content.toString('utf8');
    if(fp.includes(path.sep+'demo'+path.sep)){
      const demoRoot=path.join(PUB,'demo')+path.sep;
      html=deferDemoVideoSources(html,path.relative(demoRoot,fp).split(path.sep)[0])
    }
    html=seoInject(html,new URL(req.url,'http://x').pathname,metadata);
    if(!fp.includes(path.sep+'demo'+path.sep)){
      const head=html.search(/<\/head\s*>/i);
      const serviceLinks=JSON.stringify([...SERVICE_PAGES.values()].map(({slug,name})=>({slug,name}))).replace(/</g,'\\u003c');
      const gtmHead=`<script>window.GTM_ID=${JSON.stringify(GTM_ID)};window.SERVICE_DETAIL_PAGES=${serviceLinks};window.dataLayer=window.dataLayer||[];window.gtag=window.gtag||function(){window.dataLayer.push(arguments)};window.gtag("consent","default",{analytics_storage:"denied",ad_storage:"denied",ad_user_data:"denied",ad_personalization:"denied"});window.gtag("js",new Date());window.loadTagManager=function(){if(window.__gtmStarted||!window.GTM_ID)return;window.__gtmStarted=true;window.dataLayer.push({"gtm.start":Date.now(),event:"gtm.js"});var s=document.createElement("script");s.async=true;s.src="https://www.googletagmanager.com/gtm.js?id="+encodeURIComponent(window.GTM_ID);document.head.appendChild(s)};</script>`;
      const analyticsLoader='<script defer src="/analytics.js"></script>';
      html=(head>=0?html.slice(0,head)+gtmHead+analyticsLoader+html.slice(head):gtmHead+analyticsLoader+html);
    }
    const body=html.search(/<\/body\s*>/i),end=html.search(/<\/html\s*>/i);
    const at=body>=0?body:end>=0?end:html.length,output=Buffer.concat([Buffer.from(html.slice(0,at)),guard,Buffer.from(html.slice(at))]);
    const bodyEtag=`W/"${crypto.createHash('sha256').update(output).digest('base64url')}"`;
    const headers={'Content-Type':MT['.html'],'Cache-Control':effectiveCache,'X-Content-Type-Options':'nosniff','ETag':bodyEtag,...(metadata?.dynamic?{}:{'Last-Modified':lastModified}),'Vary':'Accept-Encoding'};
    if(isNotModified(req,bodyEtag,metadata?.dynamic?NaN:st.mtimeMs)){res.writeHead(304,headers);return res.end()}
    const compress=acceptsGzip(req)&&output.length>=1024;
    const responseBody=compress?zlib.gzipSync(output):output;
    if(compress){headers['Content-Encoding']='gzip';headers.Vary='Accept-Encoding'}
    headers['Content-Length']=responseBody.length;
    res.writeHead(status,headers);if(req.method==='HEAD')return res.end();res.end(responseBody)})}
  const ext=path.extname(fp),compressible=/\.(?:css|js|json|svg|txt|xml)$/i.test(ext),rangeHeader=req.headers.range;
  const h={'Content-Type':MT[ext]||'application/octet-stream','Accept-Ranges':'bytes','Cache-Control':effectiveCache,'X-Content-Type-Options':'nosniff','ETag':etag,'Last-Modified':lastModified,...(compressible?{Vary:'Accept-Encoding'}:{})};
  if(isNotModified(req,etag,st.mtimeMs)){res.writeHead(304,h);return res.end()}
  let s=0,en=st.size-1,code=200;
  const m=/bytes=(\d*)-(\d*)/.exec(rangeHeader||'');
  if(m&&(m[1]||m[2])){if(m[1]){s=+m[1];if(m[2])en=Math.min(+m[2],en)}else s=Math.max(0,st.size-+m[2]);if(s>en){res.writeHead(416,{'Content-Range':'bytes */'+st.size});return res.end()}code=206;h['Content-Range']=`bytes ${s}-${en}/${st.size}`}
  const useGzip=compressible&&!rangeHeader&&acceptsGzip(req);
  if(useGzip)h['Content-Encoding']='gzip';else h['Content-Length']=en-s+1;
  res.writeHead(code,h);if(req.method==='HEAD')return res.end();
  const stream=fs.createReadStream(fp,{start:s,end:en});if(useGzip)stream.pipe(zlib.createGzip()).pipe(res);else stream.pipe(res)})}
async function initializeDatabase(){
databaseInitializationComplete=false;
databaseInitializationPending=true;
databaseInitializationFailed=false;
try{
  await initDb();
  if(E.ADMIN_EMAIL&&E.ADMIN_PASSWORD&&!await q('select 1 from users where email=?',E.ADMIN_EMAIL.toLowerCase())){await run("insert into users(email,name,hash,role,created_at) values(?,?,?,'admin',?)",E.ADMIN_EMAIL.toLowerCase(),'Admin',hashPw(E.ADMIN_PASSWORD),now());console.log('Admin created: '+E.ADMIN_EMAIL)}
  if(E.SEED_DEMO!=='false'&&E.VERCEL!=='1'&&!await q('select 1 from projects limit 1')){
    const S=[['Northline Pay','Fintech','Payroll dashboard and onboarding','A calmer way to run payroll for small teams. Dashboard, onboarding flow and payslip generation.','CRM'],['Amber & Oak','Retail','Headless store with fast checkout','A fast storefront with a one-page checkout and live stock levels.','Order'],['Verdant Clinic','Wellness','Booking site for a care clinic','Online booking, reminders and a patient portal for a multi-doctor clinic.','Booking'],['Orbit Fit','Product','Marketing site for a training app','Launch site with animated product tour and waitlist.','Web'],['Redwing Studios','Brand','Identity and launch site','Brand identity, design system and a launch website.','Web'],['Skyward Stays','Travel','Search and booking experience','Search and booking for a boutique stay marketplace.','Booking']];
    for(const[t,c,sm,d,k]of S)await save(0,{title:t,category:c,summary:sm,description:d+'\n\nThis is a demo project. Replace it from the admin dashboard.',live_url:'https://example.com',source_code:`// ${t}: sample source (${k})\nexport function start(config) {\n  console.log('Starting ${t}', config);\n}\n`,prompt:`You are a senior engineer. Build "${t}": ${d} Use clear folders, validate all input and write tests.`,published:1,featured:1});
    console.log('Seeded 6 demo projects (set SEED_DEMO=false to disable)')}
  databaseInitializationComplete=true;
  databaseInitializationPending=false;
  databaseInitializationFailed=false;
  return true;
}catch(error){
  databaseInitializationComplete=false;
  databaseInitializationPending=false;
  databaseInitializationFailed=true;
  if(!pool)throw error;
  const quotaExceeded=error.code==='53000'&&/quota/i.test(error.message||'');
  console.error(`${quotaExceeded?'Neon database quota exceeded':'Database initialization failed'}; continuing with static routes. Database-backed requests may fail until the database is available.`,error.message);
  return false;
}
}
async function handleRequest(req,res){try{
  res.setHeader('Content-Security-Policy',CSP);res.setHeader('X-Frame-Options','DENY');res.setHeader('Referrer-Policy','same-origin');
  const p=new URL(req.url,'http://x'),pn=decodeURIComponent(p.pathname);
  const requestHost=(req.headers['x-forwarded-host']||req.headers.host||'').split(',')[0].trim().toLowerCase();
  const hostname=requestHost.replace(/:\d+$/,'');
  if(SEO_DIAGNOSTIC_PATHS.has(pn))res.once('finish',()=>logSeoRequest(req,res,pn,hostname));
  const forwardedProto=(req.headers['x-forwarded-proto']||'').split(',')[0].trim().toLowerCase();
  if(hostname==='eaglebytes.in'||hostname==='www.eaglebytes.in'&&forwardedProto==='http'){
    res.writeHead(308,{Location:`https://www.eaglebytes.in${p.pathname}${p.search}`,'Cache-Control':'public, max-age=86400'});return res.end()}
  if(pn==='/'+'contact'){res.writeHead(308,{Location:'/#start','Cache-Control':'public, max-age=86400'});return res.end()}
  if(pn==='/robots.txt'){
    res.writeHead(200,{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'public, max-age=300, must-revalidate','X-Content-Type-Options':'nosniff'});return res.end(ROBOTS_TXT)}
  if(pn==='/llms.txt'){
    res.writeHead(200,{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'public, max-age=3600, must-revalidate','X-Content-Type-Options':'nosniff'});return res.end(LLMS_TXT)}
  if(pn==='/sitemap.xml'){
    const urls=PUBLIC_STATIC_PAGES.map(page=>({path:page.path,lastmod:page.lastmod,changefreq:page.changefreq,priority:page.priority}));
    for(const[slug]of DEMO_PAGES)urls.push({path:`/demo/${slug}`,changefreq:'monthly',priority:'0.6'});
    if(pool&&!databaseInitializationComplete){
      for(const projectPath of lastKnownPublishedProjectPaths)urls.push({path:projectPath,changefreq:'weekly',priority:'0.7'});
    }else try{
      const rows=pool?(await pool.query('select slug,title,summary,description from projects where published=1')).rows:db.prepare('select slug,title,summary,description from projects where published=1').all();
      lastKnownPublishedProjectPaths=validatedPublishedProjectPaths(rows).sort();
      for(const projectPath of lastKnownPublishedProjectPaths)urls.push({path:projectPath,changefreq:'weekly',priority:'0.7'});
    }catch(error){
      console.error('Failed to include published projects in sitemap:',error.message);
      for(const projectPath of lastKnownPublishedProjectPaths)urls.push({path:projectPath,changefreq:'weekly',priority:'0.7'})
    }
    const uniqueUrls=[...new Map(urls.map(url=>[url.path,url])).values()];
    const body=`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${uniqueUrls.map(u=>`  <url><loc>${xmlEscape(u.path==='/'?SITE_URL:SITE_URL+u.path)}</loc>${u.lastmod?`<lastmod>${u.lastmod}</lastmod>`:''}${u.changefreq?`<changefreq>${u.changefreq}</changefreq>`:''}${u.priority?`<priority>${u.priority}</priority>`:''}</url>`).join('\n')}\n</urlset>\n`;
    res.writeHead(200,{'Content-Type':'application/xml; charset=utf-8','Cache-Control':'public, max-age=3600','X-Content-Type-Options':'nosniff'});return res.end(body)}
  if(indexNowKey&&pn===`/${indexNowKey}.txt`){res.writeHead(200,{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'public, max-age=86400','X-Content-Type-Options':'nosniff'});return res.end(indexNowKey)}
  if(pn==='/__site-config.js'){res.writeHead(200,{'Content-Type':'text/javascript; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});return res.end(`window.GTM_ID=${JSON.stringify(GTM_ID)};`)}
  if(pool&&!databaseInitializationComplete&&req.method==='GET'&&pn==='/api/projects'){
    return sendPublicProjectFallback(res,p.searchParams.get('q')||'')
  }
  if(pool&&!databaseInitializationComplete&&databaseInitializationPending&&pn.startsWith('/api/admin/')){
    res.writeHead(503,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','Retry-After':'5','X-Robots-Tag':'noindex,nofollow,noarchive'});
    return res.end(JSON.stringify({error:'Database initialization in progress'}))
  }
  if(pool&&!databaseInitializationComplete&&databaseInitializationFailed&&pn.startsWith('/api/admin/')){
    const hasSession=(req.headers.cookie||'').split(/;\s*/).some(cookie=>cookie.startsWith('t='));
    if(!hasSession){
      res.writeHead(401,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Robots-Tag':'noindex,nofollow,noarchive'});
      return res.end(JSON.stringify({error:'Unauthorized'}))
    }
    res.writeHead(503,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','Retry-After':'5','X-Robots-Tag':'noindex,nofollow,noarchive'});
    return res.end(JSON.stringify({error:'Database unavailable'}))
  }
  if(pool&&!databaseInitializationComplete&&pn!=='/api/contact'&&!pn.startsWith('/api/admin/')&&(pn.startsWith('/api/')||/^\/project\/[\w-]+$/.test(pn))){
    const headers={'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','Retry-After':'5'};
    if(pn.startsWith('/api/'))headers['X-Robots-Tag']='noindex,nofollow,noarchive';
    res.writeHead(503,headers);return res.end(JSON.stringify({error:'Database initialization in progress'}))
  }
  if(pn.startsWith('/api/'))res.setHeader('X-Robots-Tag','noindex,nofollow,noarchive');
  if(!pn.startsWith('/api/')){
    if(req.method!=='GET'&&req.method!=='HEAD'){res.writeHead(405);return res.end()}
    if(/\.html$/i.test(pn)){const clean=pn.replace(/index\.html$/i,'').replace(/\.html$/i,'')||'/';res.writeHead(308,{Location:clean+p.search});return res.end()}
    if(pn!=='/'&&pn.endsWith('/')&&!pn.startsWith('/demo/')&&!pn.startsWith('/uploads/')){res.writeHead(308,{Location:pn.replace(/\/+$/,'')+p.search,'Cache-Control':'public, max-age=86400'});return res.end()}
    if(pn.startsWith('/uploads/')){const n=pn.slice(9);if(!/^[a-f0-9]{24}\.\w+$/.test(n))return notFound(req,res);
      if(storage){res.writeHead(302,{Location:`${MEDIA_PUBLIC_URL}/${encodeURIComponent(n)}`,'Cache-Control':'public, max-age=31536000, immutable'});return res.end()}
      return file(req,res,path.join(UP,n),'public, max-age=31536000, immutable')}
    const demoRoute=/^\/demo\/([\w-]+)\/?$/.exec(pn);
    if(demoRoute){
      const demo=DEMO_PAGES.get(demoRoute[1]);
      if(!demo)return notFound(req,res);
      res.setHeader('Content-Security-Policy',DEMO_CSP);res.setHeader('Access-Control-Allow-Origin','*');
      return respondHtml(req,res,renderDemoPage(demo),pn,{cache:'no-cache',demoSlug:demo.slug})
    }
    const isDemoAsset=pn.startsWith('/demo/');
    if(isDemoAsset){res.setHeader('Content-Security-Policy',DEMO_CSP);res.setHeader('Access-Control-Allow-Origin','*')}
    const PAGES={'/':'home','/about':'about','/services':'services','/solutions':'solutions','/privacy-policy':'privacy-policy','/terms-of-service':'terms-of-service','/portfolio':'portfolio','/pricing':'pricing','/login':'login','/register':'register','/account':'account','/admin':'admin'};
    if(PRIVATE_PAGE_PATHS.has(pn)){res.setHeader('X-Robots-Tag','noindex,nofollow,noarchive');res.setHeader('Cache-Control','no-store')}
    const serviceMatch=/^\/services\/([a-z0-9-]+)$/.exec(pn);
    const projectMatch=/^\/project\/([\w-]+)$/.exec(pn);let metadata;
    if(serviceMatch){
      const service=SERVICE_PAGES.get(serviceMatch[1]);
      if(!service)return notFound(req,res);
      metadata={title:service.title,description:service.description,breadcrumbName:service.name,service};
    }
    if(projectMatch){
      const project=await q('select title,category,summary,description from projects where slug=? and published=1',projectMatch[1]);
      if(!project)return notFound(req,res);
      const description=projectDescription(project);
      metadata={
        title:`${project.title} – EagleBytes`,
        description,
        category:project.category,
        breadcrumbName:project.title,
        dynamic:true,
        noIndex:!indexableProject(project)
      }
    }
    if(serviceMatch){
      const page=SERVICE_PAGES.get(serviceMatch[1]);
      const html=SERVICE_PAGE_RENDERER.render(page);
      return respondHtml(req,res,html,pn,{cache:'no-cache',metadata})
    }
    if(projectMatch)return respondHtml(req,res,renderSitePage(SITE_PAGE_DATA.project),pn,{cache:'no-store',metadata});
    const pageKey=PAGES[pn];
    if(!pageKey){
      const fp=path.resolve(PUB,`.${pn}`);
      if(!fp.startsWith(PUB+path.sep))return notFound(req,res);
      return file(req,res,fp,'public, max-age=86400, stale-while-revalidate=604800')
    }
    const page=SITE_PAGE_DATA[pageKey];
    if(!page)return notFound(req,res);
    return respondHtml(req,res,renderSitePage(page),pn,{cache:PRIVATE_PAGE_PATHS.has(pn)?'no-store':'no-cache'})}
  if(req.method!=='GET'&&req.headers.origin){
    const forwardedHost=(req.headers['x-forwarded-host']||'').split(',')[0].trim().toLowerCase();
    const remoteAddress=req.socket.remoteAddress||'';
    const trustedLocalProxy=E.BIND_HOST==='127.0.0.1'&&['127.0.0.1','::1','::ffff:127.0.0.1'].includes(remoteAddress);
    const originHost=new URL(req.headers.origin).host.toLowerCase();
    const effectiveHost=trustedLocalProxy&&forwardedHost?forwardedHost:(req.headers.host||'').toLowerCase();
    if(originHost!==effectiveHost)throw bad('Bad origin',403)
  }
  if(E.VERCEL==='1'&&SECRET.length<24&&(/^\/api\/(?:login|signup|logout|me|admin)/.test(pn))){
    res.writeHead(503,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','Retry-After':'5','X-Robots-Tag':'noindex,nofollow,noarchive'});
    return res.end(JSON.stringify({error:'Authentication configuration unavailable'}))
  }
  const c={req,res,q:p.searchParams,user:await who(req)};
  for(const r of routes){if(r.m!==req.method)continue;const m=r.re.exec(pn);if(m){c.p=m.groups||{};return await r.fn(c)}}
  send(res,404,{error:'Not found'})
}catch(e){if(!res.headersSent)send(res,e.status||500,{error:e.status?e.message:'Server error'});else res.end();if(!e.status)console.error(e)}}
let vercelInitialization;
async function vercelHandler(req,res){
  if(E.VERCEL==='1'&&pool){
    if(!vercelInitialization){
      vercelInitialization=initializeDatabase();
      const ready=await vercelInitialization;
      if(!ready)vercelInitialization=undefined;
    }else{
      await vercelInitialization
    }
  }
  return handleRequest(req,res)
}
async function start(){
if(!pool)await initializeDatabase();
const server=http.createServer(handleRequest);
const onListen=()=>{
  console.log('EagleBytes app on http://localhost:'+PORT);
  if(pool)void initializeDatabase()
};
if(E.BIND_HOST)server.listen(PORT,E.BIND_HOST,onListen);
else server.listen(PORT,onListen)
}
if(require.main===module)start().catch(e=>{console.error('Failed to initialize app:',e);process.exit(1)});
module.exports={vercelHandler}
