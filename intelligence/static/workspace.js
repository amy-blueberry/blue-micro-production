'use strict';
// One title identity links discovery, immutable brief versions and their evaluations.
let titleSelected=null,titleFilter='all',titleSearch='',titleVersion=null,titlePoll=null,titleSignature='',titleBusy=false;
function titleRows(){return state.candidates.filter(c=>c.latest.origin==='catalog_title'||(state.findings||[]).some(f=>f.candidate_id===c.id));}
function titleJob(cid){return (state.research_agent?.runs||[]).flatMap(r=>r.jobs.map(j=>({...j,created_at:r.created_at}))).filter(j=>j.candidate_id===cid).sort((a,b)=>String(b.created_at).localeCompare(String(a.created_at)))[0];}
function titleStage(c,f=latestFinding(c.id),g=scGroups().find(g=>g.finding_id===f?.id),job=titleJob(c.id)){
 if(job&&['QUEUED','FETCHING','GATHERING','DRAFTING','VERIFYING','REVISING'].includes(job.status))return {key:'running',label:'Research in progress',next:'The agent is gathering evidence or drafting. Updates will appear here when they are ready to load.'};
 if(researchPaused(c.id)&&!f)return {key:'paused',label:'Paid research paused',next:'Review the spending decision to allow internal reference research. Discovery records remain available.'};
 if(job?.status==='FAILED'&&(!f||job.created_at>=f.created_at))return {key:'failed',label:'Research needs attention',next:'The latest research attempt failed. Any earlier brief and saved reviews are still available.',error:job.error};
 if(!f)return {key:'research',label:'Ready for research',next:'Choose Research deeper to gather attention and scene evidence, then review the cited brief. A quick title-page brief is also available.'};
 if(f.withdrawal)return {key:'research',label:'Earlier draft withdrawn',next:'This draft was withdrawn before review. Run research again to create a corrected version. Its history and comments are preserved.'};
 if(!g)return {key:'review',label:'Preparing review',next:'The scorecard is being prepared. Refresh the title to check again.'};
 if(g.completed>=g.required)return {key:'complete',label:'Reviews complete',next:'Read the team’s labels. If changes are needed, give revision direction and create the next version.'};
 if(g.mine)return {key:'waiting',label:'Waiting for second review',next:'Your review is saved. Another teammate must submit before labels can be compared or used for revision.'};
 if(g.claimed)return {key:'draft',label:'Your review in progress',next:'Continue your scorecard. Your answers save automatically; submit when the review is complete.'};
 if(g.assigned>=g.required)return {key:'waiting',label:'Team review in progress',next:'The review places are already taken. You can read the brief while the assigned teammates finish.'};
 return {key:'review',label:g.completed?'Second review needed':'Ready for review',next:'Start your review. Check each answer against the evidence; explain any No with a comment and a reason tag.'};
}
async function openTitle(cid,fid=null){
 try{await scFlush();}catch(e){scMessage(e.message,true);return;}
 titleSelected=cid;titleVersion=fid;scSelected=fid;view='titles';render();
}
function titleFingerprint(){
 const c=state.candidates.find(x=>x.id===titleSelected),job=titleJob(c?.id);
 // SQLite summaries use 0/1; the review context uses booleans. Compare the
 // meaning of a status, not its wire representation or object key order.
 return JSON.stringify({candidate:c?.id,
  findings:(state.findings||[]).filter(f=>f.candidate_id===c?.id).map(f=>f.id).sort(),
  groups:scGroups().filter(g=>g.candidate_id===c?.id).map(g=>({id:g.id,finding:g.finding_id,version:g.version_id,required:Number(g.required),completed:Number(g.completed),claimed:!!g.claimed,mine:!!g.mine,assigned:Number(g.assigned)})).sort((a,b)=>a.id.localeCompare(b.id)),
  spending:(state.research_eligibility||[]).find(r=>r.candidate_id===c?.id)||null,
  job:job?{created_at:job.created_at,status:job.status,error:job.error||null,finding_id:job.finding_id||null}:null});
}
function renderTitleWorkspace(){
 const rows=titleRows();if(!titleSelected){const link=new URLSearchParams(location.hash.slice(1));const cid=link.get('title');if(rows.some(c=>c.id===cid)){titleSelected=cid;titleVersion=link.get('brief');}}if(scSelected&&!titleSelected){const f=state.findings.find(f=>f.id===scSelected);titleSelected=f?.candidate_id;titleVersion=f?.id;}
 if(!rows.some(c=>c.id===titleSelected))titleSelected=rows.find(c=>titleStage(c).key==='draft')?.id||rows.find(c=>titleStage(c).key==='review')?.id||rows[0]?.id;
 $('#workspace').classList.add('title-workspace-grid');
 $('#workspace').innerHTML=`<details class="title-picker panel" ${window.matchMedia('(min-width:1280px)').matches?'open':''}><summary>Titles · ${rows.length} available</summary><div class="tools"><label>Find a title<input id="title-search" type="search" placeholder="Search title or publisher" value="${esc(titleSearch)}"></label><label>Work to do<select id="title-filter"><option value="all">All titles</option><option value="research">Needs research</option><option value="review">Ready for review</option><option value="draft">My unfinished reviews</option><option value="waiting">Waiting for the team</option><option value="complete">Reviews complete</option><option value="failed">Research errors</option><option value="running">Research in progress</option><option value="paused">Paid research paused</option></select></label><button id="title-batch">Research a small batch</button>${state.research_agent?.allowance?`<small class="muted">${state.research_agent.allowance.model_remaining} research requests remaining today</small>`:''}</div><div id="title-queue"></div></details><section id="title-content" aria-label="Selected title"></section>`;
 $('#title-filter').value=titleFilter;
 $('#title-search').oninput=e=>{titleSearch=e.target.value;titleDrawQueue();};
 $('#title-filter').onchange=e=>{titleFilter=e.target.value;titleDrawQueue();};
 $('#title-batch').onclick=researchBatchForm;
 titleDrawQueue();titleDrawContent();titleSchedule();
}
function titleDrawQueue(){
 const host=$('#title-queue');if(!host)return;const scroll=host.scrollTop;
 const rows=titleRows().filter(c=>(titleFilter==='all'||(titleFilter==='paused'?researchPaused(c.id):titleStage(c).key===titleFilter))&&`${c.latest.title} ${c.latest.channel_name}`.toLowerCase().includes(titleSearch.toLowerCase()));
 host.innerHTML=`<p class="title-queue-count">${rows.length} matching titles</p><div role="list" aria-label="Titles to research and review">${rows.map(c=>{const f=latestFinding(c.id),g=scGroups().find(g=>g.finding_id===f?.id),stage=titleStage(c,f,g);return `<div role="listitem"><button type="button" class="title-queue-item ${c.id===titleSelected?'selected':''}" data-title-id="${esc(c.id)}" ${c.id===titleSelected?'aria-current="true"':''}><span class="title-queue-name">${esc(c.latest.title)}</span><span>${esc(c.latest.feed_ids?.join(' · ')||'')} ${f?'· v'+f.version:''}</span><span class="title-queue-status">${esc(stage.label)}</span>${researchPaused(c.id)&&stage.key!=='paused'?'<span class="chip">Paid research paused</span>':''}${g?`<span>${g.completed}/${g.required} reviews submitted</span>`:''}</button></div>`;}).join('')||'<p class="muted">No matching titles. Change the filter or add sources in Discovery inbox.</p>'}</div>`;
 host.querySelectorAll('[data-title-id]').forEach(b=>b.onclick=()=>openTitle(b.dataset.titleId));host.scrollTop=scroll;
}
if(typeof window.matchMedia==='function')window.matchMedia('(min-width:1280px)').addEventListener('change',e=>{const picker=$('.title-picker');if(picker)picker.open=e.matches;});

async function titleDrawContent(){
 const epoch=++scEpoch,c=state.candidates.find(x=>x.id===titleSelected);scContext=null;scDraft=null;
 if(!c){$('#title-content').innerHTML='<div class="panel empty"><h2>Start with a title</h2><p>Add sources and collect title leads from Sources. A researched title will have a brief and a review scorecard here.</p><button id="title-discover" class="primary">Open source captures</button></div>';$('#title-discover').onclick=()=>{view='inbox';render();};return;}
 const history=state.findings.filter(f=>f.candidate_id===c.id).sort((a,b)=>b.version-a.version),f=history.find(f=>f.id===titleVersion)||history[0],stage=titleStage(c,f),old=!!f&&f.id!==history[0]?.id;
 $('#title-content').dataset.hasBrief=!!f;
 const pendingReviews=history.some(x=>{const g=scGroups().find(g=>g.finding_id===x.id);return g&&g.completed<g.required;});
 scSelected=f?.id||null;const link=new URLSearchParams({title:c.id});if(titleVersion&&f)link.set('brief',f.id);window.history.replaceState(null,'','#'+link.toString());titleSignature=titleFingerprint();
 $('#title-content').innerHTML=`<div class="title-heading"><div><span class="chip">${esc(stage.label)}</span>${researchPaused(c.id)?'<span class="chip pending">Paid research paused</span>':''}<h2>${esc(c.latest.title)}</h2><p class="muted">${esc(c.latest.channel_name)} · ${esc(c.latest.feed_ids?.join(' · '))}</p></div>${history.length?`<label>Brief version<select id="title-version">${history.map((x,i)=>`<option value="${esc(x.id)}" ${x.id===f.id?'selected':''}>v${x.version}${i===0?' · Latest':''} · ${date(x.created_at)}</option>`).join('')}</select></label>`:''}</div><ol hidden class="title-steps" aria-label="Title workflow"><li class="${f?'done':'current'}">1. Research</li><li class="${stage.key==='complete'?'done':f?'current':''}">2. Review the brief</li><li class="${stage.key==='complete'?'current':''}">3. Decide what changes</li></ol><div class="callout title-guidance${old||stage.error?' title-alert':''}"><div id="title-next"><b>Next: </b>${esc(stage.next)}${stage.error?`<p class="errors">${esc(stage.error)}</p>`:''}${old?'<p>You are viewing an earlier version. New revisions must start from the latest brief.</p>':''}</div>${f?'<div hidden class="actions"><button id="title-jump-review">Go to scorecard</button><button id="title-jump-brief">Read brief</button></div>':''}</div><div id="title-update" role="status" hidden></div>${researchSpendingPanel(c)}<div class="actions deeper-action"><button id="title-deeper" class="primary" ${old||pendingReviews||stage.key==='running'||researchPaused(c.id)?'disabled':''}>Research deeper</button><span class="muted">${pendingReviews?'Finish the current scorecards before creating a new brief.':'Dated attention + scene evidence · creates a new brief'}</span></div><div id="sc-review-workspace">${f?'<p role="status">Loading brief and scorecard…</p>':`<div class="panel detail"><h3>What research will produce</h3><p>A cited brief covering suitability, recommendation, claims, trend evidence, story angle and evidence gaps. Research deeper adds dated article attention and supported scene insights. Quick research reads only the title page.</p><a href="${esc(c.latest.url)}" target="_blank" rel="noreferrer">Open original title ↗</a><div class="actions"><button id="title-research" ${stage.key==='running'||researchPaused(c.id)?'disabled':''}>${stage.key==='failed'?'Retry title-page research':'Quick title-page brief'}</button><button id="title-connect">Research connection</button></div></div>`}</div><details class="section"><summary>Discovery and earlier records</summary><p>Discovered ${date(c.latest.observed_at)} · ${esc(c.latest.inspection||'Title listing')}</p>${(c.latest.listings||[]).map(o=>`<p>${esc(o.section)}: ${esc(o.excerpt)}</p>`).join('')}${(c.notes||[]).map(n=>`<p>${esc(n.author)}: ${esc(n.text)}</p>`).join('')}${(c.decisions||[]).map(d=>`<p>Earlier decision: ${esc(d.route)} · ${esc(d.author)} · ${date(d.created_at)}<br>${esc(d.rationale)}</p>`).join('')}${history.map(x=>`<p>Brief v${x.version} · ${esc(x.author)} · ${date(x.created_at)}</p>`).join('')}${(state.research_agent?.reviews||[]).filter(r=>history.some(f=>f.id===r.finding_id)).map(r=>`<p>Earlier editorial decision: ${esc(r.status)} · ${esc(r.note||'')}. Separate from scorecard completion.</p>`).join('')}</details>`;
 if(f){
  const tools=document.createElement('details');tools.className='title-research-tools';
  tools.innerHTML='<summary>Research & history</summary><div class="title-tools-body"></div>';
  const host=tools.querySelector('div');for(const el of [$('.research-spending'),$('.deeper-action'),$('#title-content>details.section')])if(el)host.append(el);
  $('.title-heading').append(tools);
 }
 if($('#title-deeper'))$('#title-deeper').onclick=()=>researchDeeperForm([c.id]);
 if($('#title-spending'))$('#title-spending').onclick=()=>researchSpendingForm(c.id);
 if($('#title-version'))$('#title-version').onchange=e=>openTitle(c.id,e.target.value);
 if(!f){$('#title-research').onclick=()=>startResearch([c.id]);$('#title-connect').onclick=researchConnectionForm;return;}
 if(f.withdrawal){$('#sc-review-workspace').innerHTML=compactBrief(f);return;}
 try{const ctx=await api('/api/evaluations/context?finding_id='+encodeURIComponent(f.id));if(epoch!==scEpoch||view!=='titles')return;scContext=ctx;scCorrection=null;scDraft=structuredClone(ctx.submission?.answers||ctx.draft||{answers:{},decision:null});scDraft.answers??={};scDirty=false;scDrawReview();$('#title-jump-review').onclick=()=>{scGuideGo('review');};$('#title-jump-brief').onclick=()=>{scGuideGo('read');};if(old&&$('#sc-revise')){$('#sc-revise').disabled=true;$('#sc-revise').title='Select the latest brief version to revise.';}}catch(e){if(epoch===scEpoch&&view==='titles')$('#sc-review-workspace').textContent=e.message;}
}
function titleRefreshVisible(){
 if(view!=='titles')return;
 if(!$('#title-content')){render();return;}
 const el=$('#title-update');if(!el)return;
 if(titleFingerprint()===titleSignature){el.hidden=true;return;}
 // Reading does not necessarily focus an input. Never replace the title,
 // expanded evidence, native dropdown, transcript or draft from a timer.
 if(!el.hidden)return;
 el.hidden=false;
 el.innerHTML='An update is available for this title. Your current view is unchanged. <button id="title-refresh">Load updates</button>';
 $('#title-refresh').onclick=async()=>{
  if($('#modal').open){scMessage('Finish or close the open dialog before loading updates.');return;}
  try{await scFlush();titleDrawQueue();await titleDrawContent();}catch(e){scMessage(e.message,true);}
 };
}
function titleSchedule(){clearTimeout(titlePoll);titlePoll=setTimeout(async()=>{if(view!=='titles')return;try{if(!titleBusy){titleBusy=true;await refresh();}}catch(e){toast('Could not refresh team progress. Your draft remains here. '+e.message,true);}finally{titleBusy=false;if(view==='titles')titleSchedule();}},10000);}

// Fallback help is tied to the exact original wording; edited questions use their
// published helper text. This never changes a published scorecard definition.
const titleQuestionHelp={
 'Is the suitability label supported by the evidence?':'Compare the suitability statement with a source rating or quoted content descriptor. A title or genre alone does not establish suitability.',
 'Can the story work without mature themes?':'Consider whether the underlying conflict still works if mature content is removed. Example: a conflict about trust may survive; a premise that depends on explicit content may not. A No ends this scorecard and selects Drop.',
 'Is the source first-hand?':'Check who published the evidence. An official title page is first-hand for its synopsis; a third-party summary is not.',
 'Can this source type establish a trend?':'Look for measured change over time or a dated comparison. An official catalog page can describe a show without establishing that it is trending.',
 'Is every factual claim supported by its cited passage?':'Open each supporting passage. Check that it supports the entire claim, including numbers, dates and causal wording.',
 'Does the brief contain dated trend evidence?':'Look for an observation date, a metric and a comparison period. If none was collected, answer No and explain that trend data is missing; this records the evidence gap rather than inventing momentum.',
 'Does the recommendation follow from the evidence?':'Check whether the proposed action is justified by what was inspected. A promising synopsis can support further research; it cannot by itself prove audience demand.',
 'Does the confidence match the evidence?':'Compare the confidence with the scope of inspection and the stated gaps. Specific uncertainty is more useful than confident claims based on a synopsis.',
 'Is the theme relevant to Roblox players and gamers?':'Look for a specific connection to the intended audience or social world. Treat creative relevance as your editorial judgment, not proof of demand.',
 'Could this work in a format Bumpp can make today?':'Check cast, locations, visual demands and episode structure against current production capabilities. Explain any practical constraint.',
 'Is the story angle specific enough to brief a writer?':'Look for a character, a desire, an obstacle and a consequential choice. “Secrets drive engagement” is too vague; name the relationship and the choice.',
 'Are the stated gaps the real decision blockers?':'Ask whether filling these gaps could change the recommendation. Use N/A only when this question genuinely does not apply, not when evidence is missing.',
 'Is this brief ready for a greenlight discussion as written?':'Could the team discuss a concrete story opportunity, its evidence and its risks without asking the researcher to rewrite the brief? Yes allows discussion; it does not start production.'
};
function titleHelp(q){return q.helper||titleQuestionHelp[q.text]||'Use the evidence in the brief to answer this question. Explain a No with a specific correction and a reason tag.';}
function titleEvidenceFor(q,f){
 const b=f.blocks,s=q.section?.toLowerCase(),citations=f.agent?.citations||[];
 const passages=xs=>xs.length?xs.map(c=>`<p>${esc(c.text||'Source passage')}</p><blockquote>${esc(c.quote)}</blockquote><a href="${esc(c.url)}" target="_blank" rel="noreferrer">Source · ${date(c.retrieved_at)} ↗</a>`).join(''):'<p>No linked passages are available in this brief. Use the original source to check the claim.</p>';
 let content;
 if(s==='suitability')content=`<p>${esc(b?.suitability?.summary||'Suitability unverified.')}</p>${passages(b?.suitability?.citations||[])}`;
 else if(s==='source'||s==='claims')content=`<p><b>Inspection:</b> ${esc(f.coverage)}</p>${passages(citations)}${typeof attentionEvidence==='function'?attentionEvidence(f.agent?.enrichment):'<p>Trend measurements unavailable.</p>'}`;
 else if(s==='recommendation')content=`<p>${esc(b?.recommendation?.reason||f.rationale)}</p><p>${esc(f.confidence)} confidence · ${esc(f.coverage)}</p>`;
 else if(s==='story')content=b?.story_angle?Object.entries(b.story_angle).map(([k,v])=>`<p><b>${esc(label(k))}:</b> ${esc(v)}</p>`).join(''):`<p>${esc(f.meaning)}</p>`;
 else if(s==='gaps')content=`<p>${esc(f.gaps)}</p><p><b>Proposed next step:</b> ${esc(f.next_step)}</p>`;
 else content=`<p>${esc(f.rationale)}</p><p><b>Evidence gaps:</b> ${esc(f.gaps)}</p><p>Read all six brief sections before making this judgment.</p>`;
 return `<details class="sc-evidence"><summary>Evidence for this question</summary>${content}</details>`;
}
function scVoiceAssignments(rows){
 const pending=rows.filter(r=>!r.target).length,omitted=rows.filter(r=>r.target==='omit').length,assigned=rows.length-pending-omitted;
 return {pending,omitted,assigned,canInsert:pending===0&&assigned>0};
}

function titleSyncReviewState(){
 if(!scContext||!$('#title-next'))return;
 const g=scGroups().find(g=>g.finding_id===scContext.group.finding_id);if(!g)return;
 g.claimed=scContext.claimed;g.assigned=scContext.assignments.length;g.completed=scContext.completed;if(!scCorrection)g.mine=!!scContext.submission;
 const c=state.candidates.find(c=>c.id===titleSelected),f=state.findings.find(f=>f.id===scSelected);if(!c||!f)return;
 const stage=titleStage(c,f,g),old=latestFinding(c.id)?.id!==f.id;
 $('#title-next').innerHTML=`<b>Next: </b>${esc(stage.next)}${stage.error?`<p class="errors">${esc(stage.error)}</p>`:''}${old?'<p>You are viewing an earlier version. Select the latest version before revising.</p>':''}`;
 const chip=$('.title-heading .chip');if(chip)chip.textContent=stage.label;
 if(old&&$('#sc-revise')){$('#sc-revise').disabled=true;$('#sc-revise').title='Select the latest brief version to revise.';}
 titleDrawQueue();titleSignature=titleFingerprint();
}

window.addEventListener('hashchange',async()=>{
 if(!state)return;
 const restore=()=>{const p=new URLSearchParams();if(titleSelected)p.set('title',titleSelected);if(titleVersion)p.set('brief',titleVersion);window.history.replaceState(null,'','#'+p.toString());};
 const link=new URLSearchParams(location.hash.slice(1)),cid=link.get('title');
 if(!titleRows().some(c=>c.id===cid))return;
 if(scBuilderBusy){restore();toast('Wait for the scorecard save to finish.');return;}
 if(scBuilderDirty&&!confirm('Discard unsaved scorecard changes? Choose Cancel to save your draft first.')){restore();return;}
 try{await scFlush();scBuilderDirty=false;await openTitle(cid,link.get('brief'));}catch(e){restore();toast(e.message,true);}
});

// Guided review changes presentation only; saved labels and validation stay canonical.
let scGuide={finding:null,stage:'read',question:null,brief:0},scReviewMode=window.matchMedia?.('(min-width:1280px)').matches?'all':'guided';
try{const saved=localStorage.getItem('bumpp-review-mode');if(['all','guided'].includes(saved))scReviewMode=saved;}catch(e){}
function scQuestionPending(q,answers=scCanonical().answers){
 const a=answers[q.key];return !a?.value||(a.value==='no'&&(!a.comment?.trim()||!a.tags?.length));
}
function scFirstPending(){const qs=scContext.scorecard.definition.questions;return (qs.find(q=>scQuestionPending(q))||qs[0])?.key;}
function scGuideGo(stage,key){
 scGuide.stage=stage;if(key)scGuide.question=key;
 scGuidePaint();
 const anchor=stage==='review'?(scReviewMode==='all'?document.querySelector('[data-question="'+scGuide.question+'"]'):$('#sc-question-nav')):stage==='finish'?$('#sc-finish-summary'):$('#sc-brief-nav');
 anchor?.scrollIntoView({block:'start'});anchor?.focus({preventScroll:true});
}
function scGuideMount(){
 const ctx=scContext,qs=ctx.scorecard.definition.questions;
 if(scGuide.finding!==ctx.group.finding_id){scGuide={finding:ctx.group.finding_id,stage:ctx.submission||ctx.complete?'finish':ctx.claimed?'review':'read',question:scFirstPending(),brief:0};}
 if(ctx.submission&&!scCorrection)scGuide.stage='finish';
 if(!qs.some(q=>q.key===scGuide.question))scGuide.question=qs[0]?.key;
 const root=$('#sc-review-workspace');root.classList.add('sc-guided','sc-unified');
 root.insertAdjacentHTML('afterbegin',`<div class="sc-review-toolbar"><div class="sc-guide-steps" aria-label="Review steps">${[['read','1 · Read brief'],['review','2 · Review questions'],['finish','3 · Check and submit']].map(([key,text])=>`<button type="button" data-guide-stage="${key}">${text}</button>`).join('')}</div><div class="sc-mode-switch" role="group" aria-label="Review layout"><button type="button" data-review-mode="guided">Guided review</button><button type="button" data-review-mode="all">All questions</button></div></div><div id="sc-guide-action" class="sc-guide-action"></div>`);
 root.querySelectorAll('[data-guide-stage]').forEach(b=>b.onclick=()=>scGuideGo(b.dataset.guideStage));
 root.querySelectorAll('[data-review-mode]').forEach(b=>b.onclick=()=>{scReviewMode=b.dataset.reviewMode;try{localStorage.setItem('bumpp-review-mode',scReviewMode);}catch(e){}scGuidePaint();});
 // Keep the claim action out of administrative details, immediately after the stepper.
 const claim=$('#sc-claim');if(claim){claim.textContent='Start review';$('#sc-guide-action').append(claim);}
 const submit=$('#sc-submit');submit.setAttribute('form','sc-form');$('#sc-guide-action').append(submit);
 $('.sc-brief').insertAdjacentHTML('afterbegin',`<div id="sc-brief-nav" class="sc-brief-nav" tabindex="-1"><label>Brief section<select id="sc-brief-section">${['Suitability','Recommendation','Claims and evidence','Trend evidence','Story angle','Evidence gaps','Original brief and notes'].map((t,i)=>`<option value="${i}">${i+1} · ${t}</option>`).join('')}</select></label><div class="actions"><button type="button" id="sc-brief-prev">Previous section</button><button type="button" id="sc-brief-next">Next section</button></div></div>`);
 $('#sc-brief-section').onchange=e=>{scGuide.brief=Number(e.target.value);const sections=[...$('.sc-brief').children].filter(el=>el.classList.contains('section'));const target=sections[scGuide.brief];if(target?.tagName==='DETAILS')target.open=true;target?.scrollIntoView({block:'start'});};
 $('#sc-brief-prev').onclick=()=>{scGuide.brief--;scGuidePaint();};
 $('#sc-brief-next').onclick=()=>{if(scGuide.brief<5){scGuide.brief++;scGuidePaint();}else scGuideGo('review',scFirstPending());};
 $('.sc-questionnaire').insertAdjacentHTML('beforebegin',`<div id="sc-question-nav" class="sc-question-nav" tabindex="-1"><label>Jump to a question<select id="sc-question-select"></select></label><div class="actions"><button type="button" id="sc-guide-prev">Previous</button><button type="button" id="sc-guide-next" class="primary">Next question</button><button type="button" id="sc-guide-brief">Read full brief</button></div></div><div id="sc-finish-summary" tabindex="-1"></div>`);
 $('#sc-question-select').onchange=e=>scGuideGo('review',e.target.value);
 $('#sc-guide-prev').onclick=()=>{const active=scGuideQuestions(),i=active.findIndex(q=>q.key===scGuide.question);if(i>0)scGuideGo('review',active[i-1].key);else scGuideGo('read');};
 $('#sc-guide-next').onclick=()=>{const active=scGuideQuestions(),i=active.findIndex(q=>q.key===scGuide.question);if(i<active.length-1)scGuideGo('review',active[i+1].key);else scGuideGo('finish');};
 $('#sc-guide-brief').onclick=()=>scGuideGo('read');
 scGuidePaint();
 const status=$('#sc-status'),progress=$('#sc-progress');const saveState=document.createElement('div');saveState.className='sc-save-state';saveState.append(progress,status);$('#sc-guide-action').append(saveState);
 if(!status.textContent)status.textContent=scDirty?'Saving your changes…':ctx.submission?'Submitted and saved.':Object.keys(ctx.draft?.answers||{}).length?'Saved draft restored.':ctx.claimed?'Your answers save automatically.':'Answers save automatically after you start.';
 if(typeof titleMountLearning==='function')titleMountLearning(state.findings.find(f=>f.id===ctx.group.finding_id));
}
function scGuideQuestions(){const answers=scCanonical().answers;return scContext.scorecard.definition.questions.filter(q=>answers[q.key]?.value!=='skipped');}
function scGuidePaint(){
 if(!$('#sc-question-nav')||!scContext)return;
 const ctx=scContext,qs=ctx.scorecard.definition.questions,answers=scCanonical().answers,active=scGuideQuestions(),stage=scGuide.stage;
 if(!active.some(q=>q.key===scGuide.question))scGuide.question=active[active.length-1]?.key;
 const root=$('#sc-review-workspace');root.dataset.stage=stage;root.dataset.reviewMode=scReviewMode;
 root.querySelectorAll('[data-review-mode]').forEach(b=>{b.setAttribute('aria-pressed',b.dataset.reviewMode===scReviewMode);b.classList.toggle('selected',b.dataset.reviewMode===scReviewMode);});
 root.querySelector('[data-guide-stage=finish]').textContent=ctx.submission||(ctx.complete&&!scCorrection)?'3 · Results and next steps':'3 · Check and submit';
 root.querySelectorAll('[data-guide-stage]').forEach(b=>{b.classList.toggle('selected',b.dataset.guideStage===stage);if(b.dataset.guideStage===stage)b.setAttribute('aria-current','step');else b.removeAttribute('aria-current');});
 $('.sc-brief').hidden=false;$('.sc-review').hidden=false;
 $('.sc-questionnaire').open=true;
 $('#sc-question-nav').hidden=stage==='finish'||scReviewMode==='all';$('#sc-finish-summary').hidden=stage!=='finish';
 const select=$('#sc-question-select');
 // Do not replace a native selector while the user is choosing an item.
 if(document.activeElement!==select)select.innerHTML=active.map((q,i)=>`<option value="${esc(q.key)}" ${q.key===scGuide.question?'selected':''}>${i+1} of ${active.length} · ${esc(label(q.section))} — ${scQuestionPending(q,answers)?'Needs answer / detail':'Done'}</option>`).join('');
 root.querySelectorAll('[data-question]').forEach(el=>{const visible=stage!=='finish'&&(scReviewMode==='all'||el.dataset.question===scGuide.question);el.hidden=!visible;});
 $('#sc-guide-next').textContent=active[active.length-1]?.key===scGuide.question?(ctx.submission?'See results':'Check and submit'):'Next question';
 $('.sc-decision-step').hidden=(stage!=='finish'&&scReviewMode!=='all')||(ctx.complete&&!ctx.submission&&!scCorrection);
 $('#sc-progress').hidden=ctx.complete&&!ctx.submission&&!scCorrection;$('.sc-submit-bar').hidden=(stage!=='finish'&&scReviewMode!=='all')||!!ctx.submission||!ctx.claimed;
 $('#sc-voice-all').parentElement.hidden=stage==='finish'||!!ctx.submission||!ctx.claimed;
 $('.sc-instructions').hidden=stage!=='review';
 const completion=$('.sc-completion');if(completion)completion.hidden=stage!=='finish'||!!scCorrection;
 const correct=$('#sc-correct');if(correct)correct.hidden=stage!=='finish';
 const info=$('.sc-review-info');if(info)info.hidden=false;
 const correction=$('#sc-correction-reason');if(correction)correction.parentElement.hidden=stage!=='finish';
 const cancel=$('#sc-cancel-correction');if(cancel)cancel.hidden=stage!=='finish';
 const action=$('#sc-guide-action');
 let hint=action.querySelector('p');if(!hint){hint=document.createElement('p');action.prepend(hint);}
 hint.textContent=ctx.submission?(ctx.complete?'Your review is submitted. Compare completed reviews below, or open step 2 to read your answers.':'Your review is submitted. A teammate must finish the second review before you can compare labels.'):
 ctx.complete&&!scCorrection?'Team reviews are complete. Compare the labels below to decide whether this brief needs a revision.':
 !ctx.claimed?(ctx.assignments.length>=ctx.group.required?'All review places are taken. You can read the brief and questions while the team finishes.':'Read the brief, then start your review. Your answers will save automatically.'):
 stage==='read'?'Read each brief section. Continue to your questions whenever you’re ready.':stage==='review'?'Check the evidence, choose an answer, then go to the next question. A No needs a comment and a reason.':'Check your answers and choose a recommendation. Submitting finishes your review.';
 let continueButton=$('#sc-guide-continue');if(!continueButton){continueButton=document.createElement('button');continueButton.id='sc-guide-continue';continueButton.className='primary';continueButton.textContent='Continue review';continueButton.onclick=()=>scGuideGo('review',scFirstPending());action.append(continueButton);}
 const pendingQuestions=active.filter(q=>scQuestionPending(q,answers));
 continueButton.hidden=!ctx.claimed||!!ctx.submission||scReviewMode==='all'||(stage==='finish'&&!pendingQuestions.length);
 continueButton.textContent=stage==='finish'?'Finish missing answers':stage==='read'?'Continue review':scReviewMode==='all'?'Check answers':pendingQuestions.length?'Continue':'Check answers';
 continueButton.onclick=()=>{if(stage==='finish'||stage==='read'){scGuideGo('review',scFirstPending());return;}if(scReviewMode==='all'){scGuideGo('finish');return;}const q=active.find(q=>q.key===scGuide.question);if(q&&scQuestionPending(q,answers)){scMessage('Answer this question first. A No needs a comment and a reason tag.',true);return;}const i=active.findIndex(q=>q.key===scGuide.question);if(i<active.length-1)scGuideGo('review',active[i+1].key);else scGuideGo('finish');};
 $('#sc-submit').hidden=(stage!=='finish'&&scReviewMode!=='all')||!!ctx.submission||!ctx.claimed;
 let blockers=action.querySelector('.sc-action-blockers');if(!blockers){blockers=document.createElement('small');blockers.className='sc-action-blockers';action.append(blockers);}
 blockers.textContent=scBlockers().join(' · ')||'Ready to submit';blockers.hidden=!ctx.claimed||!!ctx.submission||(stage!=='finish'&&scReviewMode!=='all');
 $('#sc-submit').disabled=!!ctx.submission||!ctx.claimed||scBlockers().length>0;
 $('#sc-guide-next').hidden=true;
 const sections=[...$('.sc-brief').children].filter(el=>el.classList.contains('section'));
 scGuide.brief=Math.max(0,Math.min(sections.length-1,scGuide.brief));
 sections.forEach(el=>{el.hidden=false;});
 $('#sc-brief-section').value=String(scGuide.brief);$('#sc-brief-prev').hidden=true;$('#sc-brief-next').hidden=true;$('#sc-brief-prev').disabled=scGuide.brief===0;$('#sc-brief-next').textContent=scGuide.brief<5?'Next section':'Go to review questions';
 let nextTitleButton=$('#sc-guide-next-title');const nextTitle=titleRows().find(c=>c.id!==titleSelected&&['review','draft'].includes(titleStage(c).key));
 if(!nextTitleButton){nextTitleButton=document.createElement('button');nextTitleButton.id='sc-guide-next-title';nextTitleButton.textContent='Next title to review';action.append(nextTitleButton);}
 nextTitleButton.hidden=stage!=='finish'||!(ctx.submission||ctx.complete)||!!scCorrection||!nextTitle;nextTitleButton.onclick=()=>openTitle(nextTitle.id);
 const pending=qs.filter(q=>scQuestionPending(q,answers));
 // Rebuild only on navigation/render, not while typing a comment or correction.
 const summary=$('#sc-finish-summary');
 if(ctx.complete&&!ctx.submission&&!scCorrection){summary.innerHTML='<h3>Team reviews complete</h3><p>Compare the submitted reviews below. These labels can guide the next brief.</p>';return;}
 const signature=JSON.stringify([ctx.submission?.id,ctx.complete,pending.map(q=>q.key),scGuide.stage,scCanonical().gate_failed]);
 if(summary.dataset.signature!==signature){summary.dataset.signature=signature;summary.innerHTML=`<h3>${ctx.submission?'Review submitted':pending.length?'Finish these answers':'Answers complete'}</h3><p>${ctx.submission?'Your labels are saved. You can inspect your answers in step 2.':pending.length?'Choose a question below to add the missing answer, comment or reason.':'Choose your recommendation below, then submit. You can return to any question before submitting.'}</p>${scCanonical().gate_failed?'<p>The suitability gate was answered No. Later questions are skipped and the recommendation is Drop.</p>':''}<details class="sc-answer-check" ${pending.length&&!ctx.submission?'open':''}><summary>${pending.length&&!ctx.submission?'Questions needing attention':'Review all answers'} · ${pending.length&&!ctx.submission?pending.length:qs.length}</summary><div class="sc-answer-summary">${(pending.length&&!ctx.submission?pending:qs).map((q,i)=>`<button type="button" data-check-question="${esc(q.key)}" ${answers[q.key]?.value==='skipped'?'disabled':''}>${qs.indexOf(q)+1} · ${esc(q.text)} <strong>${answers[q.key]?.value==='skipped'?'Skipped':scQuestionPending(q,answers)?'Needs attention':esc(label(answers[q.key].value))}</strong></button>`).join('')}</div></details>`;summary.querySelectorAll('[data-check-question]').forEach(b=>b.onclick=()=>scGuideGo('review',b.dataset.checkQuestion));}
}

function researchPaused(cid){return (state.research_eligibility||[]).some(r=>r.candidate_id===cid&&r.status==='HOLD');}
function researchSpendingPanel(c){
 if(c.dataset!=='live'||c.latest.origin!=='catalog_title')return '';
 return `<div class="callout research-spending"><div><b>${researchPaused(c.id)?'Paid research paused':'Research spending'}</b><p>${researchPaused(c.id)?'New research, revisions and comparison calls are paused for this title. You can still read and review its brief.':'Set whether this title should receive more paid research.'}</p></div><button id="title-spending">${researchPaused(c.id)?'Review pause / allow research':'Review spending decision'}</button></div>`;
}
async function researchSpendingForm(cid){
 try{await scFlush();const r=await api('/api/research/eligibility?candidate_id='+encodeURIComponent(cid)),d=r.decision;
 openModal(`<h2>Research spending · ${esc(r.title)}</h2><p>This controls new paid title-page research, brief revisions and comparison calls. General source discovery remains separate. Allowing research does not approve audience-facing use.</p>${r.reviews?.reviewed?`<p>Latest brief v${r.reviews.brief_version}: ${r.reviews.gate_failures} of ${r.reviews.reviewed} completed reviews failed a review gate. Read the review reasons before deciding; gate failure does not apply a spending rule automatically.</p>`:''}${r.blocked?`<p class="notice">${esc(r.blocked)}</p>`:''}${d?`<p><b>Current decision:</b> ${d.status==='HOLD'?'Paid research paused':'Internal reference research allowed'} · ${date(d.updated_at)} · ${esc(d.actor)}</p><p>${esc(d.reason)}</p>`:'<p>No spending decision recorded. Existing research and budget rules apply; suitability remains unverified.</p>'}<form id="research-spending-form" class="form"><fieldset ${r.blocked?'disabled':''}><legend>Spending decision</legend><label>Decision<select name="status"><option value="">Choose…</option><option value="HOLD" ${d?.status==='HOLD'?'selected':''}>Pause paid research</option><option value="REFERENCE" ${d?.status==='REFERENCE'?'selected':''}>Allow internal reference research</option></select></label><label>Reason and intended research use<textarea name="reason" required maxlength="1000" placeholder="Explain why more research should pause, or what internal question warrants further research."></textarea></label><p class="muted">This decision is reversible and tied to retained discovery evidence. Its record expires with that evidence. Saving never starts a research request.</p><p id="research-spending-error" class="errors" role="alert"></p><button class="primary">Save spending decision</button></fieldset></form><details class="section"><summary>Decision history · ${r.history.length}</summary>${r.history.map(h=>`<p><b>${h.status==='HOLD'?'Paused':'Allowed for internal research'}</b> · ${esc(h.actor)} · ${date(h.created_at)}<br>${esc(h.reason)}${h.review_context.brief_version?`<br>Based on brief v${h.review_context.brief_version} · ${h.review_context.gate_failures}/${h.review_context.reviewed} review gates failed`:''}</p>`).join('')||'<p>No previous decisions.</p>'}</details>`);
 $('#research-spending-form').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button');b.disabled=true;try{await api('/api/research/eligibility',{...Object.fromEntries(new FormData(e.target)),candidate_id:cid,observation_id:r.observation_id,finding_id:r.reviews?.finding_id,revision:d?.revision||0});$('#modal').close();await refresh();if(view==='titles'){titleDrawQueue();await titleDrawContent();}toast('Spending decision saved. No research request started.');}catch(err){$('#research-spending-error').textContent=err.message;b.disabled=false;}};
 }catch(e){toast(e.message,true);}
}
