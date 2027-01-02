'use strict';
const fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..');
const {categories,bySlug,classify,matches,directApplyUrl,jobImage,assignPortraits}=require('../assets/category-map.js');
const read=p=>fs.readFileSync(path.join(root,p),'utf8');
const write=(p,s)=>{const dest=path.join(root,p);fs.mkdirSync(path.dirname(dest),{recursive:true});if(!fs.existsSync(dest)||fs.readFileSync(dest,'utf8')!==s)fs.writeFileSync(dest,s);};
const domain='https://www.tundekozma.com';
const brand='YourNextRole';
const homeTitle='Remote Jobs & AI Training Opportunities | '+brand;
const homeDescription='Compare remote jobs by location, pay and qualifications. Read independent role summaries and practical career articles before you apply.';
const url=c=>'/categories/'+c.slug+'/';
const esc=s=>String(s??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const base=read('index.html');
const notes=JSON.parse(read('data/role-notes.json'));
const rolePath=j=>'/jobs/'+notes[j.id].slug+'/';
const data=JSON.parse(read('data/jobs.json'));
if(!Array.isArray(data.jobs))throw new Error('Missing current job list');
const jobs=data.jobs.filter(j=>j&&typeof j.title==='string'&&j.title.trim()&&j.title.length<220&&directApplyUrl(j)).sort((a,b)=>(b.posted_at||'').localeCompare(a.posted_at||'')||a.title.localeCompare(b.title));
if(!jobs.length)throw new Error('Empty feed; refusing to replace published pages');
// Allocate before creating category subsets. Never publish duplicate or missing art.
const assigned = assignPortraits(jobs);
const images = new Set();
for (const job of jobs) {
  const src=jobImage(job);
  if (!src || images.has(src) || !fs.existsSync(path.join(root,src.slice(1)))) {
    throw new Error('Add a new, unused local WebP portrait for '+job.title+' before publishing.');
  }
  images.add(src);
}
for(const j of jobs){
 const note=notes[j.id];
 if(!note || !/^[a-z0-9-]+$/.test(note.slug) || !note.summary || !note.fit || !note.tip) throw Error('A reviewed entry is required in data/role-notes.json for '+j.title);
 j.detail_path=rolePath(j);
 j.location=note.setting||j.location;
}
const config=JSON.parse(read('data/referral-overrides.json')).featured_job;
function region(s,marker,html){
  const start='<!-- '+marker+'_START -->',end='<!-- '+marker+'_END -->';
  const a=s.indexOf(start),b=s.indexOf(end);
  if(a<0||b<a)throw new Error('Missing '+marker+' markers');
  return s.slice(0,a+start.length)+html+s.slice(b);
}
// Directory metadata; each posting has an independent editorial summary.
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
  const featuredMeta=[config.work_arrangement,config.commitment].filter(x=>typeof x==='string'&&x.trim()).map(esc).join(' · ');
  return '<a class="featured-job" data-job-id="'+esc(j.id)+'" href="'+esc(rolePath(j))+'" aria-label="View featured job: '+esc(j.title)+'"><span class="featured-label">Featured job</span><img class="featured-image" src="'+esc(config.image)+'" alt="'+esc(j.title)+' — '+esc(j.pay||'Check pay on platform')+'" width="1200" height="800" fetchpriority="high"><span class="featured-info"><span><span class="featured-pay">'+esc(j.pay||'Check pay on platform')+'</span><span class="featured-details">'+featuredMeta+'</span></span><span class="button featured-cta">View Job Details</span></span></a>';
}
function jobCard(j){
  const location=j.location?'<div class="job-date">'+esc(j.location)+'</div>':'';
  const title=esc(j.title), group=esc(bySlug[classify(j)]?.label||j.field||'Specialist opportunity');
  const target=esc(rolePath(j));
  const aria='View job details for '+title+'';
  const actionText='View Job Details';
  const portrait='<img class="job-portrait" src="'+esc(jobImage(j))+'" alt="" width="76" height="76" loading="lazy" decoding="async">';
  return '<article class="job"><div class="job-header">'+portrait+'<div><span class="job-type">'+group+'</span><h3>'+title+'</h3></div></div><div class="job-footer"><div><div class="job-pay'+(j.pay?'':' none')+'">'+esc(j.pay||'Check pay on platform')+'</div>'+(j.posted_at?'<div class="job-date">Listed '+esc(j.posted_at)+'</div>':'')+location+'</div><div class="job-action"><a href="'+target+'" class="button small-button" aria-label="'+aria+'">'+actionText+'</a></div></div></article>';
}
function links(active){
  return '<a href="/#latest"'+(!active?' aria-current="page"':'')+'>All opportunities</a>'+categories.map(c=>'<a href="'+url(c)+'"'+(active===c.slug?' aria-current="page"':'')+'>'+esc(c.label)+'</a>').join('');
}
function source(){
  return '<a href="https://github.com/tundekozma777/tundekozma777.github.io/blob/main/.github/JOB_DATA_CREDITS.md" target="_blank" rel="noopener noreferrer">Job data credits</a> · Last updated: '+esc(data.checked_at||'date unavailable');
}
function listPage(html,c){
  const selected=jobs.filter(j=>matches(j,c?.slug));
  if(!c && config?.id) {
    const index=selected.findIndex(j=>j.id===config.id);
    if(index>0) selected.unshift(...selected.splice(index,1));
  }
  html=region(html,'CATEGORY_LINKS',links(c?.slug));
  html=region(html,'JOBS',selected.length?selected.map(jobCard).join('\n'):'<div class="message"><h3>No matching opportunities at the moment</h3><p>Browse another category or return to all opportunities.</p></div>');
  html=region(html,'SOURCE',source());
  html=html.replace(/(<p class="results" id="result-count"[^>]*>)[\s\S]*?(<\/p>)/,(_,a,b)=>a+selected.length+' '+(selected.length===1?'opportunity':'opportunities')+' in this view'+b);
  return html;
}
const pages=require('./editorial.cjs')({domain,brand,base,data,jobs,read,write,esc,url,bySlug,classify,directApplyUrl,jobImage,root});
const home=searchMetadata(listPage(region(region(region(base,'BLOG_CARD',pages.blogCard),'GUIDES',pages.latest),'FEATURED',featuredCard())));
write('data/jobs.json',JSON.stringify(data,null,2)+'\n');
write('index.html',home);
for(const c of categories){
  let html=home.replace(/  <!-- BLOG_CARD_START -->[\s\S]*?<!-- BLOG_CARD_END -->\n/,'').replace('<body>','<body data-category="'+c.slug+'">')
    .replace(/<section class="hero">[\s\S]*?<\/section>\s*<main id="latest"/,
      '<section class="hero category-hero"><div class="container hero-grid"><a href="/" class="breadcrumb">All opportunities</a><h1>'+esc(c.heading)+'</h1><p>'+esc(c.description)+'</p><p>'+esc(c.guide)+'</p><p class="hero-note">This directory lists recently published roles; confirm remote, hybrid or on-site status, location eligibility and current availability. We may receive a referral bonus.</p><div class="hero-actions"><a class="button" href="#latest">Browse listings</a><a class="button ghost" href="/#latest">All opportunities</a></div></div></section>\n  <main id="latest"')
    .replace('<h2>Recently listed opportunities</h2>','<h2>Recently listed '+esc(c.label.toLowerCase())+' opportunities</h2>');
  if(c.slug!=='high-paying-jobs')html=html.replace('<select id="field" aria-label="Filter jobs by field">','<select id="field" aria-label="Filter jobs by field" hidden>');
  html=searchMetadata(listPage(region(html,'GUIDES',''),c),c);
  if(!html.includes('class="hero category-hero"'))throw new Error('Category hero generation failed');
  write('categories/'+c.slug+'/index.html',html);
}
// Only remove generated, previously known pages when a listing leaves the curated feed.
const active=new Set(pages.paths);
for(const {slug} of Object.values(notes)){
 if(!/^[a-z0-9-]+$/.test(slug))continue;
 const old='/jobs/'+slug+'/';
 if(!active.has(old))fs.rmSync(path.join(root,old.slice(1),'index.html'),{force:true});
}
const canonical=['/',...categories.map(url),...pages.paths];
write('sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+canonical.map(u=>'  <url><loc>'+domain+u+'</loc></url>').join('\n')+'\n</urlset>\n');
console.log('Generated '+categories.length+' category pages and a sitemap with '+canonical.length+' canonical URLs; '+jobs.length+' recently listed roles classified.');
