/* Generate crawlable category pages and sitemap from the current title/pay-only feed.
 * Run after scripts/update_jobs.py, or independently when categories change.
 * No individual job pages or JobPosting schema; collection metadata only; owner-supplied links can target individual roles.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..');
const {categories,bySlug,classify,matches,directApplyUrl,jobImage}=require('../assets/category-map.js');
const read=p=>fs.readFileSync(path.join(root,p),'utf8');
const write=(p,s)=>{const dest=path.join(root,p);fs.mkdirSync(path.dirname(dest),{recursive:true});if(!fs.existsSync(dest)||fs.readFileSync(dest,'utf8')!==s)fs.writeFileSync(dest,s);};
const domain='https://www.tundekozma.com';
const brand='YourNextRole';
const homeTitle='Remote Jobs & AI Training Opportunities | '+brand;
const homeDescription='YourNextRole is an independent job directory. Browse recently listed AI training, software, healthcare and other opportunities with published pay and links to apply.';
const url=c=>'/categories/'+c.slug+'/';
const esc=s=>String(s??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const base=read('index.html');
const data=JSON.parse(read('data/jobs.json'));
if(!Array.isArray(data.jobs))throw new Error('Missing current job list');
const jobs=data.jobs.filter(j=>j&&typeof j.title==='string'&&j.title.trim()&&j.title.length<220).sort((a,b)=>(b.posted_at||'').localeCompare(a.posted_at||'')||a.title.localeCompare(b.title));
if(!jobs.length)throw new Error('Empty feed; refusing to replace published pages');
const referral=base.match(/id="hero-referral-link" href="([^"]+)"/)?.[1];
const config=JSON.parse(read('data/referral-overrides.json')).featured_job;
if(!referral)throw new Error('Referral link not found in homepage');
function region(s,marker,html){
  const start='<!-- '+marker+'_START -->',end='<!-- '+marker+'_END -->';
  const a=s.indexOf(start),b=s.indexOf(end);
  if(a<0||b<a)throw new Error('Missing '+marker+' markers');
  return s.slice(0,a+start.length)+html+s.slice(b);
}
// The site contains a directory, not the full original job advertisements.
function searchMetadata(html,c){
  const href=domain+(c?url(c):'/');
  const title=c?c.heading+' | '+brand:homeTitle;
  const desc=c?c.description:homeDescription;
  const website={'@context':'https://schema.org','@type':'WebSite','@id':domain+'/#website',name:brand,url:domain+'/',description:homeDescription,inLanguage:'en'};
  const schema=c?{'@context':'https://schema.org','@type':'CollectionPage','@id':href+'#page',name:title,url:href,description:desc,inLanguage:'en',isPartOf:{'@id':website['@id'],name:brand,url:website.url,'@type':'WebSite'}}:website;
  const json=JSON.stringify(schema).replace(/</g,'\\u003c');
  html=region(html,'SEARCH_SCHEMA','<script type="application/ld+json">'+json+'</script>');
  return html.replace(/<title>[^<]*<\/title>/,'<title>'+esc(title)+'</title>')
    .replace(/<meta name="description" content="[^"]*">/, '<meta name="description" content="'+esc(desc)+'">')
    .replace(/<meta property="og:url" content="[^"]*">/, '<meta property="og:url" content="'+esc(href)+'">')
    .replace(/<meta property="og:title" content="[^"]*">/, '<meta property="og:title" content="'+esc(title)+'">')
    .replace(/<meta property="og:description" content="[^"]*">/, '<meta property="og:description" content="'+esc(desc)+'">')
    .replace(/<meta name="twitter:title" content="[^"]*">/, '<meta name="twitter:title" content="'+esc(title)+'">')
    .replace(/<meta name="twitter:description" content="[^"]*">/, '<meta name="twitter:description" content="'+esc(desc)+'">')
    .replace(/<link rel="canonical" href="[^"]*">/, '<link rel="canonical" href="'+esc(href)+'">');
}
function featuredCard(){
  const fallback = '<div class="hero-decor" aria-hidden="true"><div class="decor-top"><span class="decor-icon">✦</span>Opportunities worth exploring</div><div class="decor-row"><b>Technology & AI</b><small>Work on next-generation products</small></div><div class="decor-row"><b>Healthcare & Research</b><small>Bring domain expertise to new projects</small></div><div class="decor-row"><b>Writing & Languages</b><small>Use your communication skills</small></div></div>';
  if(!config?.id)return fallback;
  const j=jobs.find(j=>j.id===config.id), link=directApplyUrl(j);
  if(!j||!link)return fallback;
  // A partial checkout must not silently erase the active featured card.
  if(!/^\/assets\/[a-z0-9-]+\.webp$/.test(config.image||'') || !fs.existsSync(path.join(root,config.image.slice(1)))) {
    throw new Error('Configured featured job image missing or invalid; refusing to replace published pages');
  }
  const details=[config.work_arrangement,config.commitment].filter(x=>typeof x==='string'&&x.trim()).map(esc).join(' · ');
  return '<a class="featured-job" data-job-id="'+esc(j.id)+'" href="'+esc(link)+'" target="_blank" rel="noopener noreferrer sponsored" aria-label="Apply for featured job: '+esc(j.title)+' on the external platform"><span class="featured-label">Featured job</span><img class="featured-image" src="'+esc(config.image)+'" alt="'+esc(j.title)+' — '+esc(j.pay||'Check pay on platform')+'" width="1200" height="800" fetchpriority="high"><span class="featured-info"><span><span class="featured-pay">'+esc(j.pay||'Check pay on platform')+'</span><span class="featured-details">'+details+'</span></span><span class="button featured-cta">Apply Now ↗</span></span></a>';
}
function jobCard(j){
  const location=j.location?'<div class="job-date">'+esc(j.location)+'</div>':'';
  const title=esc(j.title), group=esc(bySlug[classify(j)]?.label||j.field||'Specialist opportunity');
  const direct=directApplyUrl(j), target=direct?esc(direct):referral;
  const aria=direct?'Apply for '+title+' on the external platform':'Browse all opportunities on external platform; search for '+title;
  const actionText=direct?'Apply Now ↗':'Browse opportunities ↗';
  const tip=direct?'':'<span class="job-search-tip">Search for this job title on the next page.</span>';
  const portrait='<img class="job-portrait" src="'+esc(jobImage(j))+'" alt="" width="76" height="76" loading="lazy" decoding="async">';
  return '<article class="job"><div class="job-header">'+portrait+'<div><span class="job-type">'+group+'</span><h3>'+title+'</h3></div></div><div class="job-footer"><div><div class="job-pay'+(j.pay?'':' none')+'">'+esc(j.pay||'Check pay on platform')+'</div>'+(j.posted_at?'<div class="job-date">Listed '+esc(j.posted_at)+'</div>':'')+location+'</div><div class="job-action"><a href="'+target+'" target="_blank" rel="noopener noreferrer sponsored" class="button small-button" aria-label="'+aria+'">'+actionText+'</a>'+tip+'</div></div></article>';
}
function links(active){
  return '<a href="/#latest"'+(!active?' aria-current="page"':'')+'>All opportunities</a>'+categories.map(c=>'<a href="'+url(c)+'"'+(active===c.slug?' aria-current="page"':'')+'>'+esc(c.label)+'</a>').join('');
}
function source(){
  let s='Job data: <a href="https://trainergigs.com/" target="_blank" rel="noopener noreferrer">TrainerGigs</a>';
  if(data.source?.license==='CC BY 4.0')s+=' · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a> · Selected and formatted from public data';
  if(data.source?.counted_at)s+=' · Source date: '+esc(data.source.counted_at);
  if(jobs.some(j=>j.manual))s+=' · Also includes individually supplied listings';
  return s+' · Last updated: '+esc(data.checked_at||'date unavailable');
}
function listPage(html,c){
  const selected=jobs.filter(j=>matches(j,c?.slug));
  if(!c && config?.id) {
    const index=selected.findIndex(j=>j.id===config.id);
    if(index>0) selected.unshift(...selected.splice(index,1));
  }
  html=region(html,'CATEGORY_LINKS',links(c?.slug));
  html=region(html,'JOBS',selected.length?selected.slice(0,18).map(jobCard).join('\n'):'<div class="message"><h3>No matching opportunities at the moment</h3><p>Browse another category or return to all opportunities.</p></div>');
  html=region(html,'SOURCE',source());
  html=html.replace(/(<p class="results" id="result-count"[^>]*>)[\s\S]*?(<\/p>)/,(_,a,b)=>a+selected.length+' '+(selected.length===1?'opportunity':'opportunities')+' in this view'+(selected.length>18?' · Showing the first 18; enable JavaScript to filter or show more.':'')+b);
  return html;
}
const home=searchMetadata(listPage(region(base,'FEATURED',featuredCard())));
write('index.html',home);
for(const c of categories){
  let html=home.replace('<body>','<body data-category="'+c.slug+'">')
    .replace(/<section class="hero">[\s\S]*?<\/section>\s*<main id="latest"/,
      '<section class="hero category-hero"><div class="container hero-grid"><a href="/" class="breadcrumb">All opportunities</a><h1>'+esc(c.heading)+'</h1><p>'+esc(c.description)+'</p><p>'+esc(c.guide)+'</p><p class="hero-note">This directory lists recently published roles; confirm remote, hybrid or on-site status, location eligibility and current availability on the external platform. We may receive a referral bonus.</p><div class="hero-actions"><a class="button" href="#latest">Browse listings</a><a class="button ghost" href="/#latest">All opportunities</a></div></div></section>\n  <main id="latest"')
    .replace('<h2>Recently listed opportunities</h2>','<h2>Recently listed '+esc(c.label.toLowerCase())+' opportunities</h2>');
  if(c.slug!=='high-paying-jobs')html=html.replace('<select id="field" aria-label="Filter jobs by field">','<select id="field" aria-label="Filter jobs by field" hidden>');
  html=searchMetadata(listPage(html,c),c);
  if(!html.includes('class="hero category-hero"'))throw new Error('Category hero generation failed');
  write('categories/'+c.slug+'/index.html',html);
}
const canonical=['/',...categories.map(url)];
write('sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+canonical.map(u=>'  <url><loc>'+domain+u+'</loc></url>').join('\n')+'\n</urlset>\n');
console.log('Generated '+categories.length+' category pages and a sitemap with '+canonical.length+' canonical URLs; '+jobs.length+' recently listed roles classified.');
