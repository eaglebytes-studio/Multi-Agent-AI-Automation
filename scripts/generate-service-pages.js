'use strict';
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'..');
const data=JSON.parse(fs.readFileSync(path.join(root,'service-pages.json'),'utf8'));

function escapeHtml(value){
  return String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
}
function validate(){
  if(data.version!==1||!Array.isArray(data.pages)||!data.pages.length)throw new Error('Unsupported or empty service-page data');
  const slugs=new Set(),titles=new Set(),descriptions=new Set();
  for(const page of data.pages){
    if(!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(page.slug))throw new Error(`Invalid service slug: ${page.slug}`);
    if(slugs.has(page.slug)||titles.has(page.title)||descriptions.has(page.description))throw new Error(`Duplicate service page metadata: ${page.slug}`);
    slugs.add(page.slug);titles.add(page.title);descriptions.add(page.description);
    for(const key of ['name','title','description','intro','fit','technology'])if(typeof page[key]!=='string'||!page[key].trim())throw new Error(`Missing ${key} for ${page.slug}`);
    for(const key of ['challenges','deliverables','process','faqs'])if(!Array.isArray(page[key])||page[key].length<2)throw new Error(`Incomplete ${key} for ${page.slug}`);
    for(const key of ['challenges','deliverables','process'])if(page[key].some(item=>typeof item!=='string'||!item.trim()))throw new Error(`Invalid ${key} item for ${page.slug}`);
    if(page.faqs.some(faq=>!faq||typeof faq.question!=='string'||!faq.question.trim()||typeof faq.answer!=='string'||!faq.answer.trim()))throw new Error(`Invalid FAQ for ${page.slug}`);
  }
}
function list(title,items){return `<section class="service-detail-section"><h2>${escapeHtml(title)}</h2><ul>${items.map(item=>`<li>${escapeHtml(item)}</li>`).join('')}</ul></section>`}
function render(page){
  const enquiry=`/?enquiry=${encodeURIComponent(`I would like to discuss ${page.name}. My requirements are: `)}#start`;
  const faqs=page.faqs.map(faq=>`<details><summary>${escapeHtml(faq.question)}</summary><p>${escapeHtml(faq.answer)}</p></details>`).join('');
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${escapeHtml(page.title)}</title><meta name="description" content="${escapeHtml(page.description)}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/site.css">
</head><body data-page="service-detail"><nav id="nav" aria-label="Main"></nav><div id="drop"></div>
<main class="pg"><article class="wrap service-detail">
<nav class="service-breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><a href="/services">Services</a><span aria-hidden="true">/</span><span aria-current="page">${escapeHtml(page.name)}</span></nav>
<header class="service-detail-head"><p class="eyebrow">EagleBytes services · Kolkata, India</p><h1>${escapeHtml(page.name)}</h1><p class="lead">${escapeHtml(page.intro)}</p><a class="btn" href="${enquiry}">Discuss your requirements ↗</a></header>
<section class="service-detail-section"><h2>When this service fits</h2><p>${escapeHtml(page.fit)}</p></section>
${list('Problems we help clarify',page.challenges)}
${list('What a scoped project may include',page.deliverables)}
${list('How we work',page.process)}
<section class="service-detail-section"><h2>Technology and scope</h2><p>${escapeHtml(page.technology)}</p></section>
<section class="service-detail-section"><h2>Relevant work</h2><p>Browse the <a href="/portfolio">current EagleBytes portfolio</a> for available design and build examples. No industry-specific result or client case study is claimed on this page.</p></section>
<section class="service-detail-section faq"><h2>Frequently asked questions</h2>${faqs}</section>
<section class="pcta"><a class="btn" href="${enquiry}">Request a written quote ↗</a><a class="link" href="/services">All services →</a></section>
</article></main><footer id="foot"></footer><script defer src="/lib.js"></script><script defer src="/site.js"></script></body></html>`;
}
function main(){
  validate();
  console.log(`Validated ${data.pages.length} service landing pages for Next.js and Node.js rendering.`);
}
if(require.main===module)main();
module.exports={render,validate};
