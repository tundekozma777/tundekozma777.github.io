/* Shared categorization rules for build-time HTML and live browser filtering. */
(function(root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.TKCategories = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function() {
  'use strict';
  const categories = [
    {slug:'ai-training-jobs', label:'AI Training & Data', heading:'AI Training & Data Jobs', description:'Browse recently listed AI trainer, data annotation, model evaluation and machine learning roles. Compare published pay and check location and application requirements.', guide:'AI training work can involve evaluating model responses, reviewing visual or written material, or collecting and labeling data. Generalist projects may focus on accuracy and consistency, while specialist projects may require substantial domain expertise. Read each assignment’s eligibility, equipment and location requirements before applying.'},
    {slug:'software-engineering-jobs', label:'Software Engineering', heading:'Software Engineering Jobs', description:'Find recently listed software engineering, programming, cybersecurity and technical AI roles. Browse published pay and check job-specific eligibility.', guide:'Software roles can draw on backend, frontend and full-stack development, programming languages, testing or cybersecurity expertise. When comparing opportunities, check the required technical stack, experience level and whether the project pays for approved hours or completed tasks. Some listings are limited to particular regions or working arrangements.'},
    {slug:'engineering-jobs', label:'Engineering & Robotics', heading:'Engineering & Robotics Jobs', description:'Browse recently listed engineering, CAD, BIM, geospatial, electronics and robotics jobs with published pay where available.', guide:'Engineering projects may draw on mechanical design, CAD and BIM, geospatial analysis, electronics, manufacturing or robotics experience. Some projects require access to specialist design software, equipment or professional credentials, and some are hybrid or on-site. Verify those requirements before committing to a project.'},
    {slug:'healthcare-jobs', label:'Healthcare & Medicine', heading:'Healthcare & Medical Jobs', description:'Explore recently listed physician, nursing, clinical documentation and healthcare jobs. Check published pay, licensing and country requirements.', guide:'Medical and healthcare projects may use clinical knowledge in documentation review, clinical evaluation or specialist research. Requirements can differ by jurisdiction, professional license, specialty and recent clinical practice. A listing is not a substitute for checking the official eligibility criteria, particularly for licensed clinical professionals.'},
    {slug:'language-audio-jobs', label:'Languages & Audio', heading:'Language, Audio & Transcription Jobs', description:'Discover language review, translation, transcription, speech and audio jobs. Check published pay and language or location requirements.', guide:'Language and audio projects can include speech recording, language review, translation, transcription and creative audio work. Some assignments ask for native language proficiency, a particular accent, a local residence or recording equipment. Check whether compensation is hourly or task-based and what quality standards apply.'},
    {slug:'business-finance-jobs', label:'Business & Finance', heading:'Business, Finance & Analytics Jobs', description:'Browse recently listed business analyst, forecasting, finance, consulting and operations jobs with published pay where available.', guide:'Business projects may involve reporting, spreadsheets, forecasting, operations, finance or subject-matter review. Professionals may be asked to apply experience from a specific industry or business function. Review the expected deliverables and relevant tool requirements; advertised compensation and actual workload may differ between projects.'},
    {slug:'legal-jobs', label:'Law & Legal', heading:'Law & Legal Jobs', description:'Find recently listed legal research, attorney and legal subject-matter expert roles. Confirm pay, professional qualifications and jurisdiction.', guide:'Legal projects may require experience in a particular jurisdiction, practice area or legal research setting. Confirm whether the assignment requires an active professional license, formal qualifications or specific research tools. The opportunity directory is informational and does not provide legal services.'},
    {slug:'education-research-jobs', label:'Education & Research', heading:'Education, Science & Research Jobs', description:'Explore recently listed mathematics, science, teaching and research jobs. Compare published pay and check academic requirements.', guide:'Education and research projects can draw on teaching experience, academic subject knowledge or specialized scientific training. Review the required degree, research specialty, language and expected deliverables. Some projects seek professional educators or doctoral-level subject experts, while others use broader domain experience.'},
    {slug:'creative-jobs', label:'Arts & Creative', heading:'Arts, Design & Creative Jobs', description:'Browse recently listed design, creative, photography and other artistic jobs with published pay where available.', guide:'Creative projects may involve photography, visual design or other artistic skills. Some assignments specify camera equipment, a portfolio, particular file formats or country eligibility. Check those details and any rights or usage requirements on the external platform before applying.'},
    {slug:'other-specialist-jobs', label:'Other Specialists', heading:'Specialist Jobs', description:'Explore recently listed specialist jobs across varied professional fields. Check published pay and application requirements on the original role.', guide:'Specialist projects span a range of professional backgrounds and may have highly specific experience, geography or work-arrangement requirements. Use the role title to locate the original opportunity and review its full requirements. Compensation is displayed only when it is available in the source data.'},
    {slug:'high-paying-jobs', label:'$50+/hr Listed Pay', heading:'Jobs with Listed Pay from $50/hour', description:'Compare recently listed jobs with published pay starting at $50 per hour or hour-equivalent. Task-based compensation is marked where known.', guide:'This view selects jobs whose published hourly rate, or lower end of the published range, is at least $50. Rates are not guaranteed and may depend on eligibility, approved work or project terms. Task-based compensation is marked where the source provides that detail, and is not guaranteed hourly income.'}
  ];
  const bySlug = Object.fromEntries(categories.map(c=>[c.slug,c]));
  const fieldMap = {
    'generalist':'ai-training-jobs', 'ai & data':'ai-training-jobs', 'data science':'ai-training-jobs',
    'applied engineering':'engineering-jobs','engineering':'engineering-jobs','robotics':'engineering-jobs',
    'medicine':'healthcare-jobs','healthcare':'healthcare-jobs','software engineering':'software-engineering-jobs','cybersecurity':'software-engineering-jobs',
    'language & audio':'language-audio-jobs','languages':'language-audio-jobs',
    'finance':'business-finance-jobs','business & operations':'business-finance-jobs',
    'law':'legal-jobs','education':'education-research-jobs','science & research':'education-research-jobs','arts & design':'creative-jobs'
  };
  function classify(j) {
    const title=String(j.title||'').toLowerCase(), field=String(j.field||'').trim().toLowerCase();
    if (/\b(legal expert|lawyer|attorney|paralegal|legal counsel)\b/.test(title)) return 'legal-jobs';
    if (/\b(language reviewer|translator|transcription|transcriber|linguist)\b/.test(title)) return 'language-audio-jobs';
    if (/\b(software engineering specialist|media programmer|software developer|backend engineer|frontend engineer)\b/.test(title)) return 'software-engineering-jobs';
    if (/\b(business analyst|business professional|technical recruiter|talent acquisition|procurement specialist|auction strategist)\b/.test(title)) return 'business-finance-jobs';
    if (/\b(medical communications|clinical publications)\b/.test(title)) return 'healthcare-jobs';
    if (/\b(video data collector)\b/.test(title)) return 'ai-training-jobs';
    if (field==='other'||!fieldMap[field]) {
      if (/\b(astronomy|astrophysics|physicist|scientist|researcher|mathematics)\b/.test(title)) return 'education-research-jobs';
      if (/\b(architect|coatings inspector|electronics|geospatial|mechanical engineer)\b/.test(title)) return 'engineering-jobs';
      if (/\b(nurse|physician|clinician|medical coder|healthcare|enfermer[oa])\b/.test(title)) return 'healthcare-jobs';
      if (/\b(ai trainer|data annotator|data annotation|ai evaluator|data collector)\b/.test(title)) return 'ai-training-jobs';
    }
    return fieldMap[field]||'other-specialist-jobs';
  }
  function highPay(j) {
    const s=String(j.pay||'').trim();
    if (/^up to\b/i.test(s)||!/\/hr\b/i.test(s)) return false;
    const m=s.match(/\$([\d,]+(?:\.\d+)?)/);
    return !!m && Number(m[1].replace(/,/g,''))>=50;
  }
  function matches(j,slug) {
    return !slug || (slug==='high-paying-jobs'?highPay(j):classify(j)===slug);
  }
  // Only accept the owner-supplied referral URL format, never arbitrary feed links.
  function directApplyUrl(j) {
    const value = j?.apply_url;
    return typeof value === 'string' && /^https:\/\/jobs\.micro1\.ai\/post\/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\?referralCode=32f58213-550e-4fb6-969f-ede20a0aa82d&utm_source=referral&utm_medium=share&utm_campaign=job_referral$/.test(value) ? value : '';
  }

  // Both the static pages and the live list use the same local, decorative artwork.
  // Match specific occupations before falling back to the listing's broader field.
  const categoryArt = {
    'software-engineering-jobs':['software','developer','platform'],
    'engineering-jobs':['cad','research-engineer','machining','robot'],
    'legal-jobs':['law','contracts','counsel','justice','attorney','legal-advisor','paralegal'],
    'healthcare-jobs':['doctor','physician','clinic','hospital'],
    'language-audio-jobs':['literature','communications','studio'],
    'business-finance-jobs':['business','markets','analysis'],
    'education-research-jobs':['teacher','theorem','lab','statistics'],
    'creative-jobs':['design','camera','musician'],
    'ai-training-jobs':['ai','software','developer'],
    'other-specialist-jobs':['business','analysis','teacher','operations']
  };
  const roleArt = [
    [/platform engineering/i, ['platform']],
    [/engineering phd/i, ['research-engineer']],
    [/transactional attorney/i, ['contracts']],
    [/general counsel/i, ['counsel','legal-advisor','justice']],
    [/\b(lawyer|legal expert|attorney|counsel|paralegal)\b/i, categoryArt['legal-jobs']],
    [/video data collector \(france/i, ['video-france']],
    [/video data collector|video recording|grava(?:dor|ção)|videographer/i, ['film','phone','action-camera','studio']],
    [/photograph/i, ['camera']],
    [/singer|vocalist/i, ['singer']],
    [/musician|band member|musical|guitarist/i, ['musician','singer']],
    [/math programmer|mathlib|math.*statis/i, ['statistics']],
    [/computational mathematician/i, ['theorem']],
    [/mathemati|math\b|lean 4|statistic|problem setter/i, ['theorem','statistics']],
    [/military|defen[cs]e|intelligence analyst|ordnance|ammunition|afsim|radar/i, ['analysis','intelligence','communications','radar','operations']],
    [/aviation|aerospace|aircraft|pilot/i, ['aviation']],
    [/robot|humanoid/i, ['robot','research-engineer']],
    [/\bcad\b|freecad|mechanical design|solidworks/i, ['cad','machining']],
    [/machin|mill-turn|\bcam\b|manufacturing|\bcnc\b/i, ['machining']],
    [/architect(?!ure)|coating|construction|elevator/i, ['construction']],
    [/electronics|sensors|circuits/i, ['chip']],
    [/medical cod|inpatient cod|outpatient cod|cdi specialist|medical writ|clinical publication|clinical document|regulatory affairs|medical communication/i, ['records']],
    [/psycholog|therapist|mental health|social work/i, ['psychology']],
    [/materials science|natural sciences|life sciences|pathologist|chemist|laboratory|pharmaco/i, ['lab']],
    [/ui\/ux|graphic design|animator|illustrator/i, ['design']],
    [/editor|literature|translation|language reviewer/i, ['literature','teacher']],
    [/teacher|educat|professor|tutor/i, ['teacher','literature']],
    [/ml engineer/i, ['ai']],
    [/data scientist|ai trainer|machine learning|\bml\b|data manager|ai evaluator/i, ['ai','statistics','software']],
    [/finance|accounting|trader|financial|taxpayer|audit|fp&a/i, ['markets','business']],
    [/software|developer|programmer|cybersecurity|cryptanalysis|\bswe\b|backend|frontend/i, ['developer','software','chip']]
  ];
  function jobImage(job) {
    const title = String(job.title || '');
    const choices = roleArt.find(([pattern]) => pattern.test(title))?.[1]
      || categoryArt[classify(job)] || categoryArt['other-specialist-jobs'];
    // Keep each illustration stable across sorting, pagination and feed refreshes.
    let hash = 0;
    for (const ch of String(job.id || title)) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
    return '/assets/roles/' + choices[hash % choices.length] + '.webp';
  }
  return {categories,bySlug,classify,matches,highPay,directApplyUrl,jobImage};
});
