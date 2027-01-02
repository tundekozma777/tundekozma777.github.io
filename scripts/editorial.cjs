'use strict';
// Static pages share the directory’s brand, category rules and validated outgoing URLs.
// Summaries are keyed by listing ID, never by title.
module.exports=function build({domain,brand,base,data,jobs,read,write,esc:e,url,bySlug,classify,directApplyUrl,jobImage,root}){
 const notes=JSON.parse(read('data/role-notes.json'));
 const guides=read('data/guides.txt').trim().split(/\n%%\n/).map(entry=>{
  const [line,...blocks]=entry.split('\n'),[cover,slug,tag,title,intro,refs]=line.split('|');
  return {cover,slug,tag,title,intro,refs:refs.split(','),blocks:blocks.filter(Boolean),path:'/blog/'+slug+'/',img:'/assets/guides/'+cover+'.webp'};
 });
 const paths=[], categories=j=>bySlug[classify(j)], date=s=>new Date(s+'T12:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'});
 const header=base.match(/<div class="site-menu">.*?<\/nav><\/div>/)[0];
 const footer=base.slice(base.indexOf('<footer>'),base.indexOf('<script src="/assets/category-map')).replace(/href="#/g,'href="/#');
 const mark='<a href="/" class="wordmark" aria-label="'+e(brand)+' home">Your<span>Next</span>Role</a>';
 const css=base.match(/<style>([\s\S]*?)<\/style>/)[1];
 write('assets/directory.css',css.trim()+'\n');
 function page(path,title,description,html,kind,art){
  if(paths.includes(path))throw Error('Repeated path '+path);
  paths.push(path);
  const titleTag=title+' | '+brand, link=domain+path,img=domain+(art||'/assets/your-next-role-social.jpg');
  const schema={'@context':'https://schema.org','@type':kind,url:link,name:title,description,inLanguage:'en',isPartOf:{'@type':'WebSite',url:domain+'/',name:brand}};
  if(kind==='BlogPosting')Object.assign(schema,{headline:title,image:img,author:{'@type':'Organization',name:brand,url:domain+'/#about'},datePublished:'2027-01-02'});
  write(path.slice(1)+'index.html',`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${e(titleTag)}</title><meta name="description" content="${e(description)}">
<link rel="canonical" href="${e(link)}"><meta property="og:url" content="${e(link)}">
<meta property="og:type" content="${art?'article':'website'}"><meta property="og:title" content="${e(titleTag)}">
<meta property="og:description" content="${e(description)}"><meta property="og:image" content="${e(img)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="${e(img)}">
<link rel="stylesheet" href="/assets/directory.css"><link rel="stylesheet" href="/assets/reading.css">
<script type="application/ld+json">${JSON.stringify(schema).replace(/</g,'\\u003c')}</script></head>
<body class="inside"><header>${mark}</header>${header}<main class="container editorial">${html}</main>${footer}
</body></html>\n`);
 }
 const cards=arr=>'<div class="stories">'+arr.map(g=>`<a class="story" href="${g.path}"><img src="${g.img}" alt="" loading="lazy" width="600" height="400"><div><span class="topic">${e(g.tag)}</span><h3>${e(g.title)}</h3><p>${e(g.intro)}</p></div></a>`).join('')+'</div>';
 const latest='<section class="magazine" aria-labelledby="latest-articles"><div class="section-top"><h2 id="latest-articles">Latest career articles</h2><a href="/blog/">All articles</a></div>'+cards(guides.slice(0,3))+'</section>';
 const roleLinks=(set,heading)=>set.length?`<section class="also"><h2>${e(heading)}</h2>${set.map(j=>`<a class="also-job" href="${j.detail_path}"><img src="${jobImage(j)}" width="54" height="54" alt="" loading="lazy"><span>${e(j.title)}<small>${e(j.location)}</small></span><strong>${e(j.pay)}</strong></a>`).join('')}</section>`:'';
 const crumb=(target,name)=>`<nav class="crumb" aria-label="Breadcrumb"><a href="/">Home</a><span>/</span><a href="${target}">${e(name)}</a></nav>`;
 const [lead,...rest]=guides;
 page('/blog/','Career Blog: remote work and AI applications','Practical guides to comparing task rates, checking country eligibility and preparing a portfolio or interview for remote work.',`<h1>Career Blog</h1><a class="lead-story" href="${lead.path}"><img fetchpriority="high" src="${lead.img}" width="600" height="400" alt=""><div><span class="topic">${e(lead.tag)}</span><h2>${e(lead.title)}</h2><p>${e(lead.intro)}</p><span class="button">Read article</span></div></a><h2>More career guides</h2>${cards(rest)}`,'CollectionPage');
 for(const g of guides){
  const blocks=g.blocks.map(t=>t.startsWith('## ')?'<h2>'+e(t.slice(3))+'</h2>':t.startsWith('> ')?'<blockquote>'+e(t.slice(2))+'</blockquote>':'<p>'+e(t)+'</p>').join('\n');
  const picks=g.refs.map(id=>jobs.find(j=>j.id===id)).filter(Boolean);
  const readTime=Math.ceil(g.blocks.join(' ').split(/\s+/).length/210);
  page(g.path,g.title,g.intro,`${crumb('/blog/','Career Blog')}
  <article class="story-page"><div class="topic">${e(g.tag)}</div><h1>${e(g.title)}</h1>
  <div class="byline">${brand}  · <time datetime="2027-01-02">2 January 2027</time> · ${readTime} min read</div>
  <img class="cover" width="750" height="500" fetchpriority="high" src="${g.img}" alt="">
  <div class="prose">${blocks}</div></article>
  <div class="narrow">${roleLinks(picks,'Explore related jobs')}<a class="text-link" href="/blog/">All career articles</a></div>`,'BlogPosting',g.img);
 }
 for(const j of jobs){
  const n=notes[j.id],group=categories(j),link=directApplyUrl(j);
  const sameTitle=jobs.filter(a=>a.title===j.title),extra=sameTitle.length>1;
  
  const article=guides.find(g=>g.refs.includes(j.id))||guides[group.slug==='legal-jobs'?2:/design|ux|art|presentation/i.test(j.title)?5:/per task|equivalent/.test(j.pay)?0:/US only|United States/.test(j.location)?4:3];
  const similar=jobs.filter(a=>a.id!==j.id&&classify(a)===classify(j)).sort((a,b)=>Number(b.title===j.title)-Number(a.title===j.title)).slice(0,3);
  const note=n.note?'<p class="pay-warning">'+e(n.note)+'</p>':'';
  const thumbnail=jobImage(j);
  const title=extra?j.title.split(' (')[0].split(' – ')[0]+' · '+j.pay.split(' (')[0]+' · '+(j.posted_at||j.id.slice(0,8)):j.title;
  page(j.detail_path,title+' – Job details',n.summary.split(/(?<=[.!?]) /)[0]+' '+(j.location||''),`
  ${crumb(url(group),group.label)}
  <article class="job-sheet">
   <div class="role-title"><img width="112" height="112" src="${thumbnail}" alt=""><div><span class="topic">${e(group.label)}</span><h1>${e(j.title)}</h1><p>${e(j.location)}</p></div></div>
   <div class="facts"><div><b>Listed pay</b><strong>${e(j.pay||'Check on platform')}</strong></div><div><b>Listed</b>${e(j.posted_at?date(j.posted_at):'Date unavailable')}</div></div>${note}
   ${extra?'<p class="separate">Separate posting · Reference '+e(j.id.slice(0,8))+'</p>':''}
   <div class="copy-grid"><div class="prose"><h2>What you’ll do</h2><p>${e(n.summary)}</p>
   <h2>Experience and eligibility</h2><p>${e(n.fit)}</p>
   <h2>Before you apply</h2><p>${e(n.tip)}</p></div>
   <aside class="guide-aside"><a href="${article.path}"><img width="600" height="400" alt="" src="${article.img}" loading="lazy"><span class="topic">From the Career Blog</span><h3>${e(article.title)}</h3></a></aside></div>
   <div class="apply-panel"><div><h2>Apply for this role</h2><p>Check that micro1 is still accepting applications and confirm the terms on the original listing. This is a referral link. I may receive a bonus if you’re hired.</p></div><a class="button" rel="sponsored noopener noreferrer" target="_blank" aria-label="Apply now for ${e(j.title)} on micro1 (opens in a new tab)" href="${e(link)}">Apply Now ↗</a></div>
   <p class="byline">${j.application_checked_at?'Application page last checked: '+e(date(j.application_checked_at))+'. ':''}Independent summary based on the micro1 posting available when listed. Application tips are editorial suggestions, not additional requirements. <a href="/#about">About this site</a></p>
  </article>${roleLinks(similar,'Similar opportunities')}<a class="text-link" href="/#latest">All job listings</a>`,'WebPage');
 }
 const spotlight=guides.find(g=>g.slug==='remote-jobs-country-restrictions');
 const blogCard=`<aside class="home-blog container" aria-label="Career Blog"><div class="blog-highlight">
  <img src="${spotlight.img}" width="600" height="400" alt="">
  <div><a class="topic" href="/blog/">Career Blog</a><h2><a href="${spotlight.path}">${e(spotlight.title)}</a></h2></div>
  <a class="all-guides" href="/blog/">All articles <span aria-hidden="true">→</span></a>
 </div></aside>`;
 return {paths,latest,blogCard};
};
