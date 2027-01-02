'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {categories,bySlug,classify,matches,highPay,directApplyUrl}=require('../assets/category-map.js');
const root=path.resolve(__dirname,'..');
const data=JSON.parse(fs.readFileSync(path.join(root,'data/jobs.json'),'utf8'));
const c=(title,field)=>classify({title,field});
assert.equal(c('Remote Business Analyst, Excel and Forecasting (US)','Other'),'business-finance-jobs');
assert.equal(c('Registered Nurse (US)','Medicine'),'healthcare-jobs');
assert.equal(c('Backend Engineer','Software Engineering'),'software-engineering-jobs');
assert.equal(c('GIS & Geospatial Specialist','Applied Engineering'),'engineering-jobs');
assert.equal(c('Generalist AI trainer','Generalist'),'ai-training-jobs');
assert.equal(c('Language Reviewer','Generalist'),'language-audio-jobs');
assert.equal(c('Legal Expert (Tax Law)','Finance'),'legal-jobs');
assert.equal(c('Unknown Specialist','Other'),'other-specialist-jobs');
assert(highPay({pay:'$50–$123/hr'}));assert(!highPay({pay:'Up to $150/hr'}));assert(!highPay({pay:'$25–$123/hr'}));assert(!highPay({pay:'$500/task'}));
for(const j of data.jobs)assert(bySlug[classify(j)]);
const sitemap=fs.readFileSync(path.join(root,'sitemap.xml'),'utf8');
assert.equal((sitemap.match(/<loc>/g)||[]).length,categories.length+1+data.jobs.length+fs.readdirSync(path.join(root,'blog'),{withFileTypes:true}).filter(x=>x.isDirectory()).length+1);
const home=fs.readFileSync(path.join(root,'index.html'),'utf8');
const siteSchema=JSON.parse(home.match(/<script type="application\/ld\+json">([^<]+)<\/script>/)[1]);
assert.equal(siteSchema['@type'],'WebSite');
assert.equal(siteSchema.name,'YourNextRole');
assert.equal(siteSchema.url,'https://www.tundekozma.com/');
assert(home.includes('aria-label="YourNextRole home"'));
assert(home.includes('id="job-alert-button"'));
for(const cat of categories){
  const href='/categories/'+cat.slug+'/';
  const html=fs.readFileSync(path.join(root,href.slice(1),'index.html'),'utf8');
  assert(home.includes('href="'+href+'"'));
  assert(sitemap.includes('https://www.tundekozma.com'+href+'</loc>'));
  assert(html.includes('rel="canonical" href="https://www.tundekozma.com'+href+'"'));
  assert(html.includes('data-category="'+cat.slug+'"'));
  assert(html.includes('assets/privacy.js'));
  const schema=JSON.parse(html.match(/<script type="application\/ld\+json">([^<]+)<\/script>/)[1]);
  assert.equal(schema['@type'],'CollectionPage');
  assert.equal(schema.url,'https://www.tundekozma.com'+href);
  assert.equal(schema.isPartOf.name,'YourNextRole');
  assert(html.includes('property="og:url" content="'+schema.url+'"'));
  assert(!html.includes('"@type":"JobPosting"'));
  assert(html.includes('YourNextRole'));
  assert.equal((html.match(/<article class="job">/g)||[]).length,data.jobs.filter(j=>matches(j,cat.slug)).length);
}
const overrides=JSON.parse(fs.readFileSync(path.join(root,'data/referral-overrides.json'),'utf8'));
const featured=data.jobs.find(j=>j.id===overrides.featured_job?.id);
if(featured&&directApplyUrl(featured)){
  assert(fs.existsSync(path.join(root,overrides.featured_job.image.slice(1))),'Configured featured job image must exist');
  const card=home.match(/<a class="featured-job"[\s\S]*?<\/a>/)?.[0];
  assert(card,'Home displays the selected feature');
  assert(card.includes('href="'+featured.detail_path+'"'));
  assert(card.includes('src="'+overrides.featured_job.image+'"'));
  assert(card.includes('Featured job')&&card.includes('View Job Details'));
  for(const cat of categories){
    const html=fs.readFileSync(path.join(root,'categories',cat.slug,'index.html'),'utf8');
    assert(!html.includes('<a class="featured-job"'),'Feature belongs on home page only');
  }
}

assert(!data.jobs.some(j=>overrides.excluded_ids.includes(j.id)));
assert.equal(directApplyUrl({apply_url:'javascript:alert(1)'}),'');
for (const j of data.jobs) assert.equal(directApplyUrl(j),overrides.apply_urls[j.id]||'');
const rendered=[home,...categories.map(c=>fs.readFileSync(path.join(root,'categories',c.slug,'index.html'),'utf8'))];
for (const html of rendered) {
  for (const card of html.matchAll(/<article class="job">[\s\S]*?<\/article>/g)) {
    const markup=card[0];
    assert(markup.includes('View Job Details'));
    assert(markup.includes('href="/jobs/'));
    assert(!markup.includes('target="_blank"'));
  }
}
const seen=new Set(), reader=p=>fs.readFileSync(path.join(root,p.slice(1),'index.html'),'utf8');
for(const j of data.jobs){
 assert(!seen.has(j.detail_path));seen.add(j.detail_path);
 assert(home.includes('href="'+j.detail_path+'"'));
 const html=reader(j.detail_path);
 const out=[...html.matchAll(/<a [^>]+>Apply Now ↗<\/a>/g)];
 assert.equal(out.length,1);assert(out[0][0].includes('sponsored'));
 assert(out[0][0].includes('href="'+directApplyUrl(j).replace(/&/g,'&amp;')+'"'));
 assert(html.includes('Before you apply')&&html.includes('What you’ll do'));
 assert(sitemap.includes(j.detail_path+'</loc>'));
}
assert(!/jobs\.micro1|refer\.micro1/.test(reader('/blog/')));
assert.equal(new Set(rendered.map(h=>h.match(/<title>([^<]+)<\/title>/)[1])).size,rendered.length);
console.log('Category, compensation, search metadata, HTML, sitemap and referral checks passed.');
