'use strict';
(() => {
  const REFERRAL_URL = 'https://refer.micro1.ai/referral/jobs?referralCode=32f58213-550e-4fb6-969f-ede20a0aa82d&utm_source=referral&utm_medium=share&utm_campaign=job_referral';
  const el = (id) => document.getElementById(id);
  const list = el('jobs'), count = el('result-count'), search = el('search'), field = el('field'), more = el('more');
  el('year').textContent = String(new Date().getFullYear());
  const catalog=window.TKCategories, category=document.body.dataset.category||'';
  const group=j=>catalog?.classify(j)||j.field||'Other';
  const label=j=>catalog?.bySlug[group(j)]?.label||j.field||'Specialist opportunity';
  let all = [], selected = [], shown = 18, ready = false;

  function asDate(value) {
    if (!value) return null;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
  }
  function displayDate(value) {
    const date = asDate(value);
    return date ? date.toLocaleDateString('en-GB', { year:'numeric', month:'short', day:'numeric', timeZone:'UTC' }) : '';
  }
  function text(tag, value, className) {
    const node = document.createElement(tag); node.textContent = value;
    if (className) node.className = className;
    return node;
  }
  function card(job) {
    const article = document.createElement('article'); article.className = 'job';
    const top = document.createElement('div');
    top.append(text('span', label(job), 'job-type'));
    top.append(text('h3', job.title || 'Untitled role'));
    const header = document.createElement('div'); header.className = 'job-header';
    const src = catalog?.jobImage?.(job);
    if (src) {
      const portrait = document.createElement('img');
      portrait.className = 'job-portrait';
      portrait.alt = ''; portrait.width = portrait.height = 76;
      portrait.loading = 'lazy'; portrait.decoding = 'async'; portrait.src = src;
      header.append(portrait);
    }
    header.append(top);
    article.append(header);
    const footer = document.createElement('div'); footer.className='job-footer';
    const info = document.createElement('div');
    info.append(text('div', job.pay || 'Check pay on platform', job.pay ? 'job-pay' : 'job-pay none'));
    if (job.posted_at) info.append(text('div', 'Listed ' + displayDate(job.posted_at), 'job-date'));
    if (job.location) info.append(text('div', job.location, 'job-date'));
    footer.append(info);
    const direct = catalog?.directApplyUrl?.(job);
    const a = document.createElement('a'); a.href=direct||REFERRAL_URL; a.target='_blank'; a.rel='noopener noreferrer sponsored';
    a.className='button small-button'; a.textContent=direct?'Apply Now ↗':'Browse opportunities ↗';
    a.setAttribute('aria-label', direct ? 'Apply for ' + job.title + ' on the external platform' : 'Browse all opportunities on external platform; search for ' + job.title);
    const action = document.createElement('div'); action.className='job-action';
    action.append(a);
    if (!direct) action.append(text('span', 'Search for this job title on the next page.', 'job-search-tip'));
    footer.append(action); article.append(footer); return article;
  }
  function render() {
    const term = search.value.toLowerCase().trim(), chosen = field.value;
    selected = all.filter(job => (!chosen || group(job) === chosen) && (!term || [job.title,job.field,label(job),job.pay,job.location].join(' ').toLowerCase().includes(term)));
    list.replaceChildren();
    const subset=selected.slice(0,shown);
    if (!subset.length) {
      const message = document.createElement('div'); message.className='message';
      message.append(text('h3', 'No matching opportunities at the moment'));
      message.append(text('p', 'Try a different search, or browse all current roles directly using the referral link above.'));
      list.append(message);
    } else subset.forEach(job => list.append(card(job)));
    count.textContent = selected.length + (selected.length === 1 ? ' opportunity' : ' opportunities') + ' in this view';
    more.hidden = shown >= selected.length;
  }
  more.addEventListener('click', () => { shown += 18; render(); });
  [search,field].forEach(input=>input.addEventListener('input',()=>{if(ready){shown=18;render();}}));
  fetch('/data/jobs.json?v=' + Date.now(), { cache:'no-store' }).then(response=>{if(!response.ok) throw new Error('HTTP '+response.status);return response.json();}).then(data=>{
    if (!Array.isArray(data.jobs)) throw new Error('Unexpected job list');
    all = data.jobs.filter(j=>j && typeof j.title==='string' && j.title.trim() && j.title.length<220 && (!category || catalog?.matches(j,category)));
    all.sort((a,b)=>(b.added_at || b.posted_at || '').localeCompare(a.added_at || a.posted_at || ''));
    // Match the static homepage's featured listing, without bypassing filters.
    const featuredId = document.querySelector('.featured-job')?.dataset.jobId;
    if (featuredId) {
      const index = all.findIndex(j => j.id === featuredId);
      if (index > 0) all.unshift(...all.splice(index, 1));
    }
    const fields=[...new Set(all.map(group).filter(Boolean))].sort((a,b)=>(catalog?.bySlug[a]?.label||a).localeCompare(catalog?.bySlug[b]?.label||b));
    fields.forEach(name=>{const option=document.createElement('option');option.value=name;option.textContent=catalog?.bySlug[name]?.label||name;field.append(option);});
    if(category && category!=='high-paying-jobs') field.hidden=true;
    ready=true;
    const when=asDate(data.checked_at), age=when ? (Date.now()-when.getTime())/86400000 : Infinity;
    el('last-checked').textContent = when ? ((age>3 ? 'Last available check: ' : 'Source checked: ') + displayDate(data.checked_at)) : 'Date not available';
    if(age>3) el('last-checked').style.background = '#fff3df';
    const sc=el('source-credit');
    const sourceUrl=(data.source && data.source.url) || '';
    let sourceLabel='Public listings';
    let sourceHref='';
    if(/^https:\/\/trainergigs\.com(?:\/|$)/.test(sourceUrl)){
      sourceLabel='TrainerGigs'; sourceHref=sourceUrl;
    } else if(/^https:\/\/datalicensingnews\.com\//.test(sourceUrl)){
      sourceLabel='Data Licensing News'; sourceHref=sourceUrl;
    }
    sc.replaceChildren(); sc.append('Job data: ');
    if(sourceHref){
      const a=document.createElement('a'); a.href=sourceHref; a.textContent=sourceLabel; a.target='_blank'; a.rel='noopener noreferrer'; sc.append(a);
    } else {
      sc.append(sourceLabel);
    }
    if(data.source && data.source.license === 'CC BY 4.0'){
      const license = document.createElement('a');
      license.href='https://creativecommons.org/licenses/by/4.0/';
      license.textContent='CC BY 4.0'; license.target='_blank'; license.rel='noopener noreferrer';
      sc.append(' · ',license,' · Selected and formatted from public data');
      if(data.source.counted_at) sc.append(' · Source date: '+displayDate(data.source.counted_at));
    }
    if(all.some(j=>j.manual)) sc.append(' · Also includes individually supplied listings');
    sc.append(' · Last updated: ' + (when ? displayDate(data.checked_at) : 'date unavailable'));
    render();
  }).catch(()=>{
    el('last-checked').textContent='Live listings temporarily unavailable';
    search.disabled=true;field.disabled=true;more.hidden=true;
    if(list.querySelector('.job')) {count.textContent='Live refresh unavailable; showing the last published list. Confirm availability on the external platform.';return;}
    if(list.querySelector('.message')) return;
    list.append(text('p','Live listings are temporarily unavailable. Browse the external directory for current opportunities.','message'));
  });
})();
