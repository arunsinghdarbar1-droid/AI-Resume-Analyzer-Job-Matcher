'use strict';
// All user text is inserted via textContent or value. Keep job descriptions out of URLs.
const customTitle = 'Your job description';
const stages = ['Interested', 'Applied', 'Interview', 'Offer', 'Closed', 'Saved', 'Interview scheduled', 'Interview completed', 'Offer received', 'Rejected', 'Withdrawn'];
let focusTitle = '', secondTitle = '', selectedEntry = '';
const roleByTitle = title => matches.find(r => r.title === title);
const activeEntry = a => !['Closed','Offer','Offer received','Rejected','Withdrawn'].includes(a.stage);
function localDay() {
  const d = new Date();
  return [d.getFullYear(), String(d.getMonth()+1).padStart(2,'0'), String(d.getDate()).padStart(2,'0')].join('-');
}
function stats(root, data) {
  root.replaceChildren();
  for (const [label, value, note] of data) {
    const card = add(root, 'div', '', 'stat');
    add(card, 'div', label, 'overline');
    add(card, 'strong', String(value));
    add(card, 'small', note);
  }
}
function displayStats() {
  const best = matches.find(r => r.title !== customTitle);
  stats($('stats'), [
    ['Best sample match', best.score+'%', best.title],
    ['Detected skills', skills(claimText(source())).length, 'In your profile'],
    ['Saved roles', bookmarks.length, guest ? 'Demo session' : 'In this browser'],
    ['Follow-ups', applications.filter(a => activeEntry(a) && a.due && a.due<=localDay()).length, 'Due today or overdue']
  ]);
}
function options(select, values, pick) {
  select.replaceChildren();
  for (const title of values) select.add(new Option(title, title));
  select.value = pick;
}
function openLab() {
  matches = rank(source(), $('custom').value);
  const titles = matches.map(r => r.title);
  if (!titles.includes(focusTitle)) focusTitle = titles[0];
  if (!titles.includes(secondTitle) || secondTitle===focusTitle) secondTitle = titles.find(t=>t!==focusTitle);
  options($('focusRole'), titles, focusTitle);
  options($('otherRole'), titles, secondTitle);
  refreshLab();
}
$('focusRole').onchange = () => {
  if ($('focusRole').value===secondTitle) secondTitle=focusTitle;
  focusTitle=$('focusRole').value;
  refreshLab();
};
$('otherRole').onchange = () => {
  if ($('otherRole').value===focusTitle) focusTitle=secondTitle;
  secondTitle=$('otherRole').value;
  refreshLab();
};
$('swap').onclick = () => {
  [focusTitle,secondTitle]=[secondTitle,focusTitle];
  refreshLab();
};
$('backEdit').onclick=()=>navigate('profile');
$('startTrack').onclick=()=>startEntry(roleByTitle(focusTitle));

function showRole(root, r) {
  root.replaceChildren();
  const total = r.matched.length + r.missing.length;
  add(root,'div',r.score+'%','value');
  const meter = add(root,'div','','meter');
  add(meter,'i','').style.width = r.score+'%';
  add(root,'small',(total ? r.matched.length+' / '+total+' skills' : 'Text only')+' · '+r.similarity+'% similarity');
  add(root,'h3','Matched');
  if (!r.matched.length) add(root,'small','No matches detected');
  for (const t of r.matched) add(root,'span',t,'chip');
  add(root,'h3','Not found');
  if (!r.missing.length) add(root,'small',total?'All listed skills mentioned':'No known skills in this listing');
  for (const t of r.missing) add(root,'span',t,'chip missing');
}
function refreshLab() {
  $('focusRole').value=focusTitle;
  $('otherRole').value=secondTitle;
  const a=roleByTitle(focusTitle), b=roleByTitle(secondTitle);
  showRole($('focusData'),a);
  showRole($('otherData'),b);
  const both=a.missing.filter(t=>b.missing.includes(t));
  const difference=Math.abs(a.score-b.score);
  $('versus').textContent=(difference ? (a.score>b.score?a.title:b.title)+' leads by '+difference+' points. ' : 'These roles have equal scores. ')+
      (both.length?'Shared gaps: '+both.join(', ')+'.':'No shared gaps detected.');
  renderEvidence(a);
  renderCoach();
  renderSimulator(a);
  const gaps=new Map();
  for (const m of matches) {
    if (m.title!==customTitle) for(const t of m.missing) gaps.set(t, (gaps.get(t)||0)+1);
  }
  const root=$('commonGaps');
  root.replaceChildren();
  for(const [t,n] of [...gaps].sort((a,b)=>b[1]-a[1] || a[0].localeCompare(b[0])).slice(0,4)) {
    const row=add(root,'div','','between line-item');
    add(row,'b',t);
    add(row,'small',n+' of 12 roles');
  }
  if(!gaps.size) add(root,'p','Your profile mentions every skill in the sample set.');
  renderPlan(a);
}

// Prefer concrete uses of a term over a skills list. Only show lines on this device.
function findEvidence(term) {
  const fields = [['projects','Project'], ['experience','Experience'], ['certifications','Certification'],
                  ['education','Education'], ['summary','Summary'], ['headline','Headline'], ['skills','Skills list']];
  const rx = new RegExp(patterns[term],'i');
  const search = fields.some(([k])=>profile[k]) ? fields : [['raw','Resume']];
  for(const [k,label] of search) {
    const text = k==='raw'? raw : profile[k]||'';
    const lines=claimText(text).split(/\r?\n/);
    const idx=lines.findIndex(line=>rx.test(line.replace(/\s+/g,' ')));
    if (idx!==-1) {
      const line=lines[idx].trim();
      const offset=Math.max(0,line.search(rx)-70);
      return {label:label+' · line '+(idx+1), text:(offset?'…':'')+line.slice(offset,offset+190)+(line.length>offset+190?'…':'')};
    }
  }
  return {label:'Across fields',text:'Check the wording in your profile.'};
}
function renderEvidence(r) {
  const root=$('proof');
  root.replaceChildren();
  if(!r.matched.length) add(root,'p','No recognized matches. Check the job description and list relevant skills you have used.');
  for (const t of r.matched) {
    const row=add(root,'div','','line-item');
    const evidence=findEvidence(t);
    add(row,'span',t,'chip');
    add(row,'small',evidence.label);
    add(row,'blockquote',evidence.text);
  }
}
function coaching() {
  const text=[profile.projects,profile.experience].filter(Boolean).join('\n');
  const tips=[];
  if(!text.trim()) tips.push('Add one project or internship. Describe the problem, your contribution and the outcome.');
  else {
    const action=/\b(built|created|developed|designed|trained|analy[sz]ed|tested|implemented|evaluated|automated|improved|reduced|deployed|optimized|maintained)\b/i;
    if(!action.test(text)) tips.push('Start one project bullet with the action you took, such as “Built” or “Analyzed”.');
    if(!/\d[\d,.]*\s*(%|records|users|hours|seconds|samples|tests|rows|minutes|files|requests|ms\b)/i.test(text))
      tips.push('Include a verifiable measurement, such as records processed or tests passed. Never invent a number.');
    const unsupported=skills(claimText(profile.skills||'')).filter(t=>!skills(claimText(text)).includes(t));
    if(unsupported.length) tips.push('Skills without a project or work example: '+unsupported.slice(0,5).join(', ')+'. Mention how you used one if relevant.');
    if(!tips.length) tips.push('Your bullets include action and measurable detail. Check the baseline and make your own contribution clear.');
  }
  return tips;
}
function renderCoach() {
  const root=$('coach');
  root.replaceChildren();
  for(const tip of coaching()) add(root,'p',tip);
}
function renderSimulator(r) {
  const root=$('simulate'),chosen=new Set();
  root.replaceChildren();
  const update=()=>{
    const total=r.matched.length+r.missing.length;
    const textScore=similarity(counts(source()),counts(r.description));
    const projected=total?Math.round(70*(r.matched.length+chosen.size)/total+30*textScore):r.score;
    $('forecast').textContent=r.score+'% → '+projected+'%';
    $('predicted').style.width=projected+'%';
  };
  if(!r.missing.length) add(root,'p',r.matched.length?'All listed skills are present.':'No recognized skill requirements.');
  for(const t of r.missing) {
    const btn=add(root,'button','+ '+t,'gap-skill');
    btn.setAttribute('aria-pressed','false');
    btn.onclick=()=>{
      if(chosen.has(t)) chosen.delete(t); else chosen.add(t);
      btn.setAttribute('aria-pressed',String(chosen.has(t)));
      btn.textContent=(chosen.has(t)?'✓ ':'+ ')+t;
      update();
    };
  }
  update();
}
function plan(r) {
  const term=r.missing[0]||r.matched[0]||'the main requirement';
  return [
    'Review '+term+' and write down one practical use.',
    projectFor[r.title]||'Build a small example of the main responsibility in the job description.',
    'Add a test and a short explanation of the result.',
    'Practice explaining one trade-off in your approach to '+term+'.'
  ];
}
function renderPlan(r) {
  const root=$('tasks');
  root.replaceChildren();
  $('planTitle').textContent=r.title;
  const steps=plan(r);
  // Keep separate progress per role and invalidate steps if the focus skill changes.
  const progress=()=>{
    const done=root.querySelectorAll('input:checked').length;
    $('planProgress').textContent=done+' of '+steps.length+' complete'+(guest?' · Demo only':'');
  };
  steps.forEach((text,i)=>{
    const token=JSON.stringify([r.title,r.title===customTitle?r.description:'',i,text]);
    const label=add(root,'label','','check');
    const check=add(label,'input','');
    check.type='checkbox';
    check.checked=completed[token]===true;
    add(label,'span',text);
    check.onchange=async()=>{
      check.disabled=true;
      if(check.checked) completed[token]=true; else delete completed[token];
      progress();
      try { await save(); }
      catch {
        if(check.checked) delete completed[token]; else completed[token]=true;
        check.checked=!check.checked;
        progress(); notice('Could not save the step.');
      } finally { check.disabled=false; }
    };
  });
  progress();
}
$('exportLab').onclick=()=>{
  if(!confirm('Download an unencrypted text review with role scores, skills, evidence locations and a practice plan? The file remains on this device after you delete your profile.'))return;
  const rows=[roleByTitle(focusTitle),roleByTitle(secondTitle)];
  const report=['RoleLens · comparison review',localDay(),'Scores describe text overlap only.'];
  report.push($('versus').textContent);
  for(const r of rows){
    report.push('',r.title+' — '+r.score+'%','Mentioned: '+(r.matched.join(', ')||'None'),
      'Not detected: '+(r.missing.join(', ')||'None'),'Text similarity: '+r.similarity+'%');
    for(const skill of r.matched)report.push('  '+skill+' · '+findEvidence(skill).label);
  }
  report.push('','Profile suggestions',...coaching(),'','Practice plan',...plan(rows[0]));
  const url=URL.createObjectURL(new Blob([report.join('\n')],{type:'text/plain;charset=utf-8'}));
  const a=add(document.body,'a','');
  a.href=url; a.download='RoleLens-review-'+localDay()+'.txt';a.click();a.remove();
  notice('Download requested. Keep the review file private.');
  setTimeout(()=>URL.revokeObjectURL(url),2000);
};

// Applications live in the existing encrypted record. No job portal receives an application.
const entryFields=['company','position','stage','appliedOn','interviewOn','due','listingUrl','listingBody','notes'];
options($('stage'),stages,stages[0]);
options($('filterStage'),['All stages',...stages],'All stages');
$('findEntry').oninput=renderTracker;
$('filterStage').onchange=renderTracker;
function editEntry(entry={}, scroll=true) {
  selectedEntry=entry.id||'';
  $('entryError').textContent='';
  $('formTitle').textContent=selectedEntry?'Edit opening':'New opening';
  $('cancelEntry').textContent=selectedEntry?'Cancel':'Clear';
  for(const k of entryFields) $(k).value=entry[k]||'';
  $('stage').value=entry.stage||stages[0];
  if(scroll){
    $('trackerForm').scrollIntoView({block:'start'});
    $('company').focus({preventScroll:true});
  }
}
function startEntry(r) {
  navigate('track');
  editEntry({position:r.title===customTitle?profile.target:r.title,
             listingBody:r.title===customTitle?r.description:''});
}
$('newEntry').onclick=()=>editEntry();
$('cancelEntry').onclick=()=>editEntry({},false);
function validListing(url) {
  try{
    const parsed=new URL(url);
    return ['https:','http:'].includes(parsed.protocol)&&!parsed.username&&!parsed.password;
  }catch{return false}
}
let writingEntry=false;
async function commitEntries(next) {
  if(writingEntry)return false;
  writingEntry=true;
  const prev=applications;
  applications=next;
  try {await save();return true}
  catch{applications=prev;notice('Unable to save. Check browser storage.');return false}
  finally{writingEntry=false}
}
$('entryForm').onsubmit=async e=>{
  e.preventDefault();
  const row=Object.fromEntries(entryFields.map(k=>[k,$(k).value.trim()]));
  if(!row.position||!row.company){
    $('entryError').textContent='Enter both a company and a job title.';return;
  }
  if(row.listingUrl&&!validListing(row.listingUrl)){
    $('entryError').textContent='Use an http or https URL without login details.';return;
  }
  row.id=selectedEntry||crypto.randomUUID();
  row.updated=localDay();
  const prior=applications.find(a=>a.id===row.id);
  row.history=[...(prior?.history||[])];
  if(prior?.stage!==row.stage)row.history.push(row.updated+' · '+row.stage);
  $('storeEntry').disabled=true;
  const ok=await commitEntries([row,...applications.filter(a=>a.id!==row.id)]);
  $('storeEntry').disabled=false;
  if(!ok)return;
  $('findEntry').value='';$('filterStage').value='All stages';
  editEntry({},false);renderTracker();notice(guest?'Saved in this demo session.':'Opening saved.');
  $('trackStats').scrollIntoView({block:'start'});
};
function renderPipeline(){
  const bars=$('pipeBars');
  bars.replaceChildren();
  const total=applications.length;
  $('pipeNote').textContent=total?'Current stages across all saved openings. Choose a stage to filter the list.':'Save your first opening to see a breakdown by stage.';
  for(const stage of stages){
    const count=applications.filter(a=>a.stage===stage).length;
    if(!count)continue;
    const button=add(bars,'button','','pipeRow');
    button.type='button';
    button.setAttribute('aria-pressed',String($('filterStage').value===stage));
    add(button,'span',stage);
    const bar=add(button,'span','','pipeTrack');
    const fill=add(bar,'span','');
    fill.style.width=(100*count/total)+'%';
    add(button,'span',count+' / '+total);
    button.onclick=()=>{
      $('filterStage').value=$('filterStage').value===stage?'All stages':stage;
      $('findEntry').value='';
      renderTracker();
      $('filterStage').focus();
    };
  }
}
function renderTracker() {
  renderPipeline();
  const today=localDay();
  $('storeHint').textContent=guest?'Temporary demo. Your entries disappear on sign-out.':'Encrypted with your profile on this device.';
  stats($('trackStats'),[
    ['Openings',applications.length,'All stages'],
    ['Applied',applications.filter(a=>a.stage==='Applied').length,'Awaiting a response'],
    ['Interviews',applications.filter(a=>a.stage.startsWith('Interview')).length,'Currently interviewing'],
    ['Follow-ups',applications.filter(a=>a.due&&a.due<=today&&activeEntry(a)).length,'Due today or overdue']
  ]);
  const root=$('entries'),q=$('findEntry').value.trim().toLowerCase(),stage=$('filterStage').value;
  root.replaceChildren();
  const shown=applications.filter(a=>(stage==='All stages'||a.stage===stage)&&(a.company+' '+a.position).toLowerCase().includes(q));
  const priority=a=>activeEntry(a)?(a.due||'z'):'zz';
  shown.sort((a,b)=>priority(a).localeCompare(priority(b)));
  if(!shown.length) {
    const empty=add(root,'div','','empty');
    add(empty,'h3',applications.length?'No results':'Start with a real opening');
    add(empty,'p',applications.length?'Try another search or stage.':'Enter the company, position and next follow-up. Paste the listing to compare it with your resume.');
  }
  for(const a of shown) {
    const card=add(root,'div','','tracker-entry');
    const head=add(card,'div','','between');
    add(head,'h3',a.position);add(head,'span',a.stage,'chip');
    add(card,'p',a.company);
    if(a.due&&activeEntry(a)) {
      const status=a.due<today?'Overdue':a.due===today?'Due today':'Follow up';
      add(card,'span',status+' · '+a.due,'chip '+(a.due<today?'late':'due'));
    }
    if(a.appliedOn)add(card,'p','Applied · '+a.appliedOn);
    if(a.interviewOn)add(card,'p','Interview · '+a.interviewOn);
    if(a.history?.length){
      const log=add(card,'details','');
      add(log,'summary','Stage history');
      for(const event of a.history)add(log,'p',event);
    }
    if(a.notes)add(card,'p',a.notes);
    const buttons=add(card,'div','','flex');
    if(a.listingBody)add(buttons,'button','Analyze listing').onclick=()=>{
      $('custom').value=a.listingBody;focusTitle=customTitle;navigate('lab')
    };
    if(a.listingUrl&&validListing(a.listingUrl)){
      const link=add(buttons,'a','Open listing ↗','action');
      link.href=a.listingUrl;link.target='_blank';link.rel='noopener noreferrer';
    }
    add(buttons,'button','Edit').onclick=()=>editEntry(a);
    add(buttons,'button','Remove','danger').onclick=async()=>{
      if(!confirm('Remove this opening and its notes?'))return;
      if(await commitEntries(applications.filter(entry=>entry.id!==a.id))){
        if(selectedEntry===a.id)editEntry({},false);
        renderTracker();
      }
    };
  }
}

$('downloadStatus').onclick=()=>exportTracker(true);
$('downloadCSV').onclick=()=>exportTracker(false);
function exportTracker(reduced){
  if(!applications.length)return notice('Save an opening before exporting.');
  const prompt=reduced?'Export stages and dates for all applications? This unencrypted CSV may reveal your schedule.':
    'Export all applications, URLs, descriptions and private notes to an unencrypted CSV?';
  if(!confirm(prompt))return;
  const cell=value=>{
    let s=String(value??'');
    if(/^[\s\p{Cf}\p{Cc}]*[=+@-]/u.test(s))s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  };
  const keys=reduced?['stage','appliedOn','interviewOn','due']:[...entryFields,'history'];
  const rows=applications.map(a=>keys.map(k=>cell(a[k])).join(','));
  const link=document.createElement('a');
  link.download=reduced?'application-status.csv':'applications.csv';
  link.href=URL.createObjectURL(new Blob([[keys.join(','),...rows].join('\r\n')],{type:'text/csv;charset=utf-8'}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1500);
};
$('theme').onclick=()=>{
  const active=document.body.classList.toggle('night');
  $('theme').setAttribute('aria-pressed',String(active));
};
