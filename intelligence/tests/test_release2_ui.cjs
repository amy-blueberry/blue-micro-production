const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const ctx={label:s=>s,date:s=>s,esc:s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')};
vm.createContext(ctx);vm.runInContext(fs.readFileSync('intelligence/static/release2.js','utf8'),ctx);
const evidence={url:'https://example.com',observed_at:'2026-11-28',passages:[{text:'Synthetic original passage'}]};
const result={headline:'<script>bad()</script>',action:'WATCH',rationale:'Inspect further',meaning:'Hypothesis',observations:[{text:'Observed choice',quote:'Synthetic original passage'}],gaps:'Missing scenes',next_step:'Inspect a scene',brief_blocks:{suitability:{verdict:'unverified',summary:'Missing rating',citations:[]},recommendation:{decision:'PROMISING',reason:'Research first'},story_angle:{mechanism:'Choice',bumpp_application:'Original scenario',alternative:'Alternative explanation',unverified:'Audience appeal not measured'}},creative_notes:{production:'Check feasibility'}};
const html=ctx.experimentBrief(result,evidence);
for(const section of ['1 · Suitability','2 · Recommendation','3 · Claims and evidence','4 · Trend evidence','5 · Story angle','6 · Evidence gaps'])assert.ok(html.includes(section));
for(const text of ['Alternative explanation','Audience appeal not measured','Synthetic original passage','Check feasibility'])assert.ok(html.includes(text));
assert.ok(!html.includes('<script>'));assert.ok(html.includes('&lt;script&gt;'));
console.log('Comparison reviewers see all six brief sections, source passages and creative notes with escaped content');

const plans=[{id:'due',owner:'me',status:'OPEN',due:true},{id:'future',owner:'other',status:'OPEN',due:false},{id:'done',owner:'me',status:'DONE',due:false}];
assert.deepEqual(Array.from(ctx.followupRows(plans,'due',false,'me'),r=>r.id),['due']);
assert.deepEqual(Array.from(ctx.followupRows(plans,'open',true,'me'),r=>r.id),['due']);
assert.deepEqual(Array.from(ctx.followupRows(plans,'closed',false,'me'),r=>r.id),['done']);
assert.equal(ctx.followupRows(plans,'all',false,'me').length,3);
console.log('Follow-up queue filters distinguish due, upcoming, closed and personal plans');
