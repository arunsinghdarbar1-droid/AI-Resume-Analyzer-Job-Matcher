'use strict';
const serverMode=location.origin==='http://127.0.0.1:8765';
async function post(path,data={}){
 const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 if(!response.ok)throw Error();
 return response.json();
}
$('edition').textContent=serverMode?'Use saved details to prepare for an opening.':'Portable edition · Start.bat unlocks live boards, local AI, OCR and configured cloud accounts.';
for(const id of ['fetchJobs','ai','jobFilter','board','jobAge','jobType','remoteOnly'])$(id).disabled=!serverMode;
$('scanLabel').hidden=!serverMode;
$('scan').onchange=async()=>{
 const f=$('scan').files[0];
 if(!f||importing)return;
 $('scan').value='';
 if(f.size>3000000){$('alert').textContent='Choose a PDF under 3 MB.';return}
 importing=true;$('match').disabled=true;$('alert').textContent='Reading scanned pages locally…';
 try{fillProfile(await post('/ocr',{file:pack(new Uint8Array(await f.arrayBuffer()))}))}
 catch{$('alert').textContent='Check Tesseract English installation and use a clear PDF of 1–5 pages.'}
 finally{importing=false;$('match').disabled=false}
};
let round=0,live=[],liveBoard='';
const practiceRows=new Map();
function practiceSummary(){
 const items=[...practiceRows.values()].sort((a,b)=>a.number-b.number);
 $('practiceExport').disabled=!items.length;
 $('practiceSummary').textContent=items.length+' / 4 reviewed · '+items.filter(i=>i.checked).length+' mention verification';
 return items;
}
function clearPractice(){
 practiceRows.clear();round=0;question();practiceSummary();
}
$('practiceClear').onclick=()=>{clearPractice();$('answer').focus()};
$('practiceExport').onclick=()=>{
 const items=practiceSummary();
 if(!items.length)return;
 const lines=['RoleLens | Interview practice',items.length+' of 4 prompts reviewed',
  'Wording cues only. Check technical claims against a working example.'];
 for(const item of items)lines.push('',item.number+'. '+item.topic+' · '+item.words+' words',item.feedback);
 const link=document.createElement('a');
 link.download='RoleLens-practice.txt';
 link.href=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/plain;charset=utf-8'}));
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
const target=()=>roleByTitle($('aim').value);
function openStudio(){
 matches=rank(source(),$('custom').value);
 const names=matches.map(r=>r.title);
 options($('aim'),names,names.includes($('aim').value)?$('aim').value:names[0]);
 resetPractice();
 if(live.length)showJobs();
 $('backupCloud').disabled=guest||!cloud||cloud.account!==account;
}
function resetPractice(){
 auditVersion++;$("auditResult").replaceChildren();
 clearDraft();$('letter').value='';clearPractice();
}
$('aim').onchange=resetPractice;
function question(){
 const r=target(),skill=r.matched[0]||'your strongest skill';
 const prompts=['Describe a project where you used '+skill+'. What changed?',
 'How would you test the quality of your work for this role?',
 'Explain a trade-off involving '+(r.missing[0]||skill)+'.',
 'Tell me about a setback. What did you change and how did you measure success?'];
 $('prompt').textContent=(round+1)+' / 4 · '+prompts[round];
 $('answer').value='';$('feedback').textContent='';
}
$('nextQ').onclick=()=>{round=(round+1)%4;question()};
$('answer').oninput=()=>{
 $('feedback').textContent='';
 if(practiceRows.delete(round))practiceSummary();
};
$('review').onclick=()=>{
 const a=$('answer').value.trim(),tips=[];
 const words=a?a.split(/\s+/).length:0;
 if(words<3||a.length>5000){$('feedback').textContent='Enter at least three words and up to 5,000 characters.';return}
 if(words<20)tips.push('Add the situation and your responsibility.');
 if(!/\bI\s+\w+/i.test(a))tips.push('Describe your own action.');
 if(!/\b(?:result|improved|reduced|learned|passed|increased|saved|resolved)\b/i.test(a))tips.push('Explain the outcome with evidence.');
 const questionTip=[
  'What did you personally change, and how did you measure it?',
  'Which failure case did you test, and what was the expected output?',
  'Which alternative did you reject, and why?',
  'What would you do differently next time?'
 ][round];
 const checked=/\b(?:tested|checked|verified|validated|compared|measured)\b/i.test(a)&&
  !/\b(?:never|not|haven't|didn't)\s+(?:\w+\s+)?(?:test|check|verif|validat|compar|measur)\w*/i.test(a);
 if(!checked)tips.push('Describe how you verified your claim.');
 if(words>180)tips.push('Try a shorter version with one main decision.');
 $('feedback').textContent=(tips.join(' ')||'Structure cues found.')+' Follow-up: '+questionTip+' Verify technical details independently.';
 practiceRows.set(round,{number:round+1,topic:['Project','Quality checks','Trade-offs','Setback'][round],
  words,checked,feedback:$('feedback').textContent});
 practiceSummary();
};
function tipsFor(q,r){
 if(/interview/i.test(q))return $('prompt').textContent+' Use situation, task, action and result.';
 if(/resume|bullet/i.test(q))return coaching().join(' ');
 return plan(r).join(' ');
}
async function askCoach(ai){
 const q=$('ask').value.trim(),r=target(),version=draftVersion;
 if(!q)return notice('Enter a question.');
 const log=$('chatLog');
 add(log,'p',q);$('ask').value='';
 const reply=add(log,'p','Thinking…');
 $('ai').disabled=true;
 try{
  const context=[r.title,'Matched '+r.matched.join(', '),'Gaps '+r.missing.join(', ')].join('\n');
  let message=ai?await post('/coach',{prompt:context+'\n'+q}):tipsFor(q,r);
  if(version!==draftVersion||view!=='studio'){reply.remove();return}
  if(ai&&/resume|draft/i.test(q)&&!$('paper').hidden&&$('draft').value&&confirm('Send the editable draft to local Ollama for a rewrite?')){
   message=await post('/coach',{prompt:'Rewrite this resume concisely. Keep all facts unchanged. '+q+'\n'+$('draft').value});
  }
  if(version!==draftVersion||view!=='studio'){reply.remove();return}
  reply.textContent=message;
 }catch{reply.textContent='Ollama unavailable. Quick tips · '+tipsFor(q,r)}
 finally{$('ai').disabled=!serverMode;log.scrollTop=log.scrollHeight}
}
$('ai').onclick=()=>askCoach(true);
$('guide').onclick=()=>askCoach(false);
let originalDraft='',reviewedDraft=null,draftVersion=0;
function invalidateReview(){
 draftVersion++;
 reviewedDraft=null;
 $('draftVerified').checked=false;
 $('printDraft').disabled=true;
 $('draftReview').hidden=true;
 $('draftDetails').open=false;
 $('draftSummary').replaceChildren();
 $('draftDiff').replaceChildren();
}
function clearDraft(){
 invalidateReview();
 originalDraft=$('draft').value='';
 $('paper').hidden=true;
 $('chatLog').replaceChildren();$('ask').value='';
}
$('draft').oninput=invalidateReview;
function draftChanges(before,after){
 const lines=text=>text.split(/\r?\n/).map(line=>line.trim()).filter(Boolean);
 const difference=(a,b)=>{
  const counts=new Map();
  for(const item of b)counts.set(item,(counts.get(item)||0)+1);
  return a.filter(item=>{
   if(!counts.get(item))return true;
   counts.set(item,counts.get(item)-1);
   return false;
  });
 };
 const numbers=text=>text.match(/\d+(?:[.,]\d+)*%?/g)||[];
 const added=difference(lines(after),lines(before)),removed=difference(lines(before),lines(after));
 return {added,removed,terms:difference(skills(after),skills(before)),
         figures:difference(numbers(added.join(' ')),numbers(removed.join(' ')))};
}
$('checkDraft').onclick=()=>{
 invalidateReview();
 const text=$('draft').value;
 if(!text.trim()||text.length>60000)return notice('Use a draft of 1 to 60,000 characters.');
 const {added,removed,terms,figures}=draftChanges(originalDraft,text);
 const summary=$('draftSummary');
 add(summary,'p',added.length+' new or edited lines · '+removed.length+' removed or replaced lines. Compare with the generated draft and verify each claim.');
 if(terms.length)add(summary,'p','Check new skill mentions: '+terms.join(', '));
 if(figures.length)add(summary,'p','Check new numbers: '+figures.slice(0,12).join(', ')+(figures.length>12?' …':''));
 for(const [label,rows] of [['Before',removed],['After',added]]){
  add($('draftDiff'),'strong',label);
  add($('draftDiff'),'p',rows.join('\n')||'No changed lines.');
 }
 reviewedDraft=text;
 $('draftReview').hidden=false;
 summary.focus();
};
function approvedDraft(){
 return !$('paper').hidden&&$('draftVerified').checked&&reviewedDraft===$('draft').value;
}
$('draftVerified').onchange=()=>{$('printDraft').disabled=!approvedDraft()};
$('compose').onclick=()=>{
 if(!$('paper').hidden&&$('draft').value!==originalDraft&&!confirm('Replace your edits with a new draft from saved fields?'))return;
 invalidateReview();
 const r=target();
 const lines=[profile.name,profile.headline,[profile.city,profile.email,profile.phone].filter(Boolean).join(' · '),
 [profile.linkedin,profile.github,profile.portfolio].filter(Boolean).join(' | ')];
 if(r.title!==customTitle)lines.push('Target role · '+r.title);
 for(const k of ['summary','skills','experience','projects','education','certifications','languages']){
  if(profile[k])lines.push('\n'+k.toUpperCase(),profile[k]);
 }
 $('draft').value=lines.filter(Boolean).join('\n');originalDraft=$('draft').value;$('paper').hidden=false;
};
$('printDraft').onclick=()=>{
 if(!approvedDraft())return notice('Review and confirm the current draft first.');
 const w=window.open('','_blank');
 if(!w)return notice('Allow popups for print preview.');
 w.opener=null;w.document.title='Resume';
 const paper=add(w.document.body,'main',$('draft').value);
 paper.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;font:11pt/1.55 Arial;color:#17243b;margin:6%';
 add(w.document.head,'style','main::first-line{font-size:22pt;font-weight:bold}');
 w.print();
};
$('referral').onclick=()=>{
 const r=target(),company=$('employer').value.trim(),name=$('contact').value.trim();
 const role=r.title===customTitle?(profile.target||'the advertised role'):r.title;
 $('letter').value='Hi '+(name||'there')+',\n\nI’m interested in '+role+(company?' at '+company:'')+'. '+
 (r.matched.length?'My background includes '+r.matched.slice(0,3).join(', ')+'. ':'')+
 'Would you be comfortable reviewing my resume and considering a referral if the fit looks right?\n\nThanks,\n'+profile.name;
};
$('fetchJobs').onclick=async()=>{
 const board=$('board').value.trim();
 clearTimeout(filterTimer);
 liveBoard='';
 $('fetchJobs').disabled=true;$('jobStatus').textContent='Fetching postings…';$('liveRows').replaceChildren();live=[];
 try{
  live=await post('/jobs',{board});liveBoard=board;showJobs();
 }catch{$('jobStatus').textContent='Board unavailable. Check the slug or paste a posting under Jobs.'}
 finally{$('fetchJobs').disabled=false}
};
let filterTimer;
$('jobFilter').oninput=()=>{clearTimeout(filterTimer);filterTimer=setTimeout(showJobs,200)};
for(const id of ['jobType','jobAge','remoteOnly'])$(id).onchange=showJobs;
function showJobs(){
 const q=$('jobFilter').value.trim().toLowerCase(),root=$('liveRows');
 root.replaceChildren();
 if(!liveBoard)return;
 const type=$('jobType').value,days=Number($('jobAge').value);
 const today=Date.parse(new Date().toISOString().slice(0,10));
 const filtered=live.filter(j=>{
  if(!(j.title+' '+j.location+' '+j.text+' '+(j.departments||[]).join(' ')).toLowerCase().includes(q))return false;
  if(type==='intern'&&!/\bintern(?:ship)?s?\b/i.test(j.title))return false;
  if(type==='junior'&&!/\b(?:junior|entry[ -]level|freshers?|new grad(?:uate)?s?)\b/i.test(j.title))return false;
  if($('remoteOnly').checked){
   const mode=/\b(?:remote|wfh|work[ -]from[ -]home)\b/i;
   if(!mode.test(j.location)||/\b(?:no|not|non)(?: fully)?[ -]+(?:remote|wfh|work[ -]from[ -]home)\b|\b(?:remote|wfh|work[ -]from[ -]home)\s+(?:is )?(?:unavailable|not (?:available|allowed|offered|supported|possible))\b|\b(?:hybrid|on[ -]?site)\b/i.test(j.location))return false;
  }
  const age=(today-Date.parse(j.updated))/86400000;
  return !days||(age>=0&&age<days);
 });
 const rows=filtered.slice(0,50);
 const resume=source();
 const results=rows.map(j=>{
  const body=j.title+'\n'+j.text;
  return {j,body,r:rank(resume,body).find(r=>r.title===customTitle)};
 }).sort((a,b)=>b.r.score-a.r.score);
 $('jobStatus').textContent=liveBoard+' · '+live.length+' unique · '+filtered.length+' fit filters · '+Math.min(10,rows.length)+' shown from '+rows.length+' evaluated. Latest updates first before ranking. Dates indicate updates only.';
 for(const {j,body,r} of results.slice(0,10)){
  const card=add(root,'div','','line-item');
  add(card,'strong',j.title+' · '+r.score+'%');add(card,'p',(j.location||'Location unknown')+' · '+(j.updated?'Updated '+j.updated:'Update date unknown'));
  if(j.departments?.length)add(card,'p','Department · '+j.departments.join(', '));
  add(card,'small','Greenhouse · '+liveBoard+(j.retrieved?' · Retrieved '+j.retrieved+' UTC':''));
  const link=add(card,'a','View posting ↗');link.href=j.url;link.target='_blank';link.rel='noopener noreferrer';
  add(card,'button','Analyze').onclick=()=>{$('custom').value=body;focusTitle=customTitle;navigate('lab')};
  add(card,'button','Track').onclick=()=>{navigate('track');editEntry({company:liveBoard,position:j.title,listingUrl:j.url,listingBody:body})};
 }
}

// Optional Google identity via Supabase PKCE. The vault still needs its local password.
let cloud=null;
async function connectCloud(){
 const [base,publicKey]=await post('/config');
 if(!/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(base)||!publicKey.startsWith('sb_publishable_'))return;
 const status=$('cloudStatus');
 $('google').hidden=false;
 $('google').onclick=async()=>{
  const encodeURL=a=>pack(a).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
  const verifier=encodeURL(random(48));
  sessionStorage.setItem('rl-verifier',verifier);
  const challenge=encodeURL(new Uint8Array(await crypto.subtle.digest('SHA-256',encoder.encode(verifier))));
  location.assign(base+'/auth/v1/authorize?'+new URLSearchParams({provider:'google',redirect_to:location.origin+'/',code_challenge:challenge,code_challenge_method:'s256'}));
 };
 const code=new URLSearchParams(location.search).get('code');
 if(!code)return;
 history.replaceState(null,'','/');
 const verifier=sessionStorage.getItem('rl-verifier');sessionStorage.removeItem('rl-verifier');
 if(!verifier)throw Error();
 const headers={apikey:publicKey,'Content-Type':'application/json'};
 const res=await fetch(base+'/auth/v1/token?grant_type=pkce',{method:'POST',headers,body:JSON.stringify({auth_code:code,code_verifier:verifier})});
 if(!res.ok)throw Error();
 const {user,access_token}=await res.json();
 if(!user.email_confirmed_at||!user.email||!access_token)throw Error();
 headers.Authorization='Bearer '+access_token;
 const email=user.email.toLowerCase();
 const id='rolelens-v2-'+pack(new Uint8Array(await crypto.subtle.digest('SHA-256',encoder.encode(email))));
 const url=base+'/rest/v1/rolelens_vaults';
 cloud={account:id};
 $('user').value=email;
 $('syncInfo').textContent='Google connected. Backup replaces your previous encrypted cloud copy. Local deletion does not remove backups.';
 $('backupCloud').onclick=async()=>{
  if(guest||account!==id||!confirm('Replace cloud backup with this saved encrypted profile?'))return;
  try{
   await queue;
   checkVault(id);
   const vault=JSON.parse(vaultSnapshot);
   if(!vault?.data)throw Error();
   const response=await fetch(url,{method:'POST',headers:{...headers,Prefer:'resolution=merge-duplicates'},body:JSON.stringify({owner:user.id,vault})});
   if(!response.ok)throw Error();
   notice('Encrypted backup saved.');
  }catch{notice('Backup failed. Check setup or sign in with Google again.')}
 };
 if(!localStorage.getItem(id)){
  const response=await fetch(url+'?select=vault&owner=eq.'+encodeURIComponent(user.id),{headers});
  if(!response.ok)throw Error();
  const [row]=await response.json();
  if(row?.vault?.data&&confirm('Restore this Google account’s encrypted backup to this browser?')){
   await vaultLock(id,()=>{
    if(localStorage.getItem(id)===null)localStorage.setItem(id,JSON.stringify(row.vault));
   });
  }
 }
 const exists=!!localStorage.getItem(id);
 if(signup===exists)$('toggle').click();
 $('person').value=user.user_metadata?.full_name||'';
 status.textContent=exists?'Google verified. Enter your vault password.':'Google verified. Create a local vault password.';
};
if(serverMode)connectCloud().catch(()=>{$('cloudStatus').textContent='Cloud connection failed. Local sign-in is available.'});

let auditVersion=0;
$('auditResume').onclick=async()=>{
  const role=target(),out=$('auditResult'),version=++auditVersion;
  if(!role)return;
  out.textContent='Reviewing evidence…';
  const meter=(label,value)=>{
    const row=add(out,'div','','between');
    add(row,'strong',label);
    add(row,'span',value===null?'Unknown':value+'%');
    if(value!==null){
      const bar=add(out,'progress','');
      bar.max=100;bar.value=value;bar.setAttribute('aria-label',label);
    }
  };
  try{
    const formatted=[profile.email,profile.phone,...['summary','skills','experience','projects','education','certifications']
      .filter(key=>profile[key]).map(key=>key+'\n'+profile[key])].filter(Boolean).join('\n');
    const data=serverMode?await post('/review',{resume:raw.trim()||formatted||source(),job:role.description}):null;
    if(version!==auditVersion)return;
    out.replaceChildren();
    if(data){
      meter('Weighted skills',data.coverage);
      meter('Structure checks',data.structure);
      add(out,'p',(raw.trim()?'Original import':'Combined profile text')+' · Required mentions count twice. Eight equal structure checks. Verify inferred headings.');
      add(out,'p','Matched · '+(data.matched.map(t=>t+' (line '+data.evidence[t].line+')').join(', ')||'None'));
      add(out,'p','Required or unmarked gaps · '+(data.required_gaps.join(', ')||'None detected'));
      add(out,'p','Optional gaps · '+(data.preferred_gaps.join(', ')||'None detected'));
      if(data.alternatives_need_review)add(out,'p','Check alternatives manually before treating a gap as required.');
      for(const note of data.advice)add(out,'p',note);
    }else{
      const total=role.matched.length+role.missing.length;
      meter('Portable skill overlap',total?Math.round(100*role.matched.length/total):null);
      add(out,'p','Unweighted profile check. Review missing terms · '+(role.missing.join(', ')||'None detected'));
    }
  }catch{out.textContent='Check resume text (15–60,000 characters) and restart the local server if needed.'}
};
