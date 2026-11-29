const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const ctx={label:s=>s,Date};vm.createContext(ctx);vm.runInContext(fs.readFileSync('intelligence/static/improvements.js','utf8'),ctx);
const before={headline:'A choice',action:'WATCH',rationale:'Need evidence',confidence:'Low',observed:'Synopsis only',meaning:'Unverified mechanism',gaps:'Missing scene',next_step:'Inspect scene'};
const after={...before,meaning:'An observed choice; audience response still unverified',agent:{citations:[{text:'A choice occurs',quote:'Synthetic passage',url:'https://example.com',retrieved_at:'2026-11-28'}]}};
const changes=ctx.briefChanges(before,after);
assert.equal(changes.filter(c=>c.changed).length,2);
assert.equal(changes.find(c=>c.key==='story').before,'Unverified mechanism');
assert.match(changes.find(c=>c.key==='claims').after,/Synthetic passage/);
assert.equal(ctx.briefChanges(before,before).filter(c=>c.changed).length,0);
console.log('Brief comparisons preserve original wording, cited passages and unchanged sections');

const compact={...before,blocks:{suitability:{verdict:'unverified',summary:'Inspect rating',citations:[]},trend_evidence:{search_interest:{status:'not_collected'}}}};
const updated=JSON.parse(JSON.stringify(compact));
updated.blocks.suitability.citations=[{quote:'Synthetic rating',url:'https://example.com/rating',retrieved_at:'2026-11-28'}];
updated.blocks.trend_evidence.search_interest.reason='No dated series';
assert.deepEqual(Array.from(ctx.briefChanges(compact,updated).filter(c=>c.changed),c=>c.key),['suitability','trend']);

const questions=[{key:'q1',metric_key:'overall_pass'},{key:'q2',metric_key:null}];
const review={gate_failed:false,answers:{q1:{value:'yes',tags:[]},q2:{value:'no',tags:['missing evidence','missing evidence']}}};
let summary=ctx.qualitySubmissionSummary(review,questions);
assert.equal(summary.result,'Ready','Readiness follows the mapped overall question, not every No answer');
assert.equal(summary.no,1);
assert.deepEqual(Array.from(summary.tags),['missing evidence']);
assert.equal(ctx.qualitySubmissionSummary({...review,gate_failed:true},questions).result,'Stopped at gate');
assert.equal(ctx.qualitySubmissionSummary(review,[]).result,'Not rated','Unmapped scorecards must not invent a pass result');
assert.equal(ctx.qualityTopTags([{answers:{q2:{value:'yes',tags:['ignore stale tag']}}},{answers:{q2:{value:'skipped',tags:[]}}},{answers:{q2:{value:'no',tags:['missing evidence']}}}],'q2'),'missing evidence (1)');
ctx.scMetricLabels={overall_pass:'Ready for discussion'};
const noData={counts:{briefs:0,submissions:0,titles:0},metrics:{overall_pass:{yes:0,denominator:0}},agreement:{equal:0,denominator:0,pairs:0,both_na:0}};
assert.match(ctx.qualityMetricCards(noData),/No eligible answers/);
assert.doesNotMatch(ctx.qualityMetricCards(noData),/>0%/,'No reviews must not display as a measured zero percent');
assert.match(ctx.qualityMetricCards({...noData,metrics:{overall_pass:{yes:0,denominator:2}}}),/>0%</,'Actual zero of two is a measured zero percent');
console.log('Quality overview preserves mapped readiness, gate outcomes, No reasons and empty denominators');

assert.equal(ctx.qualityKappaStatus({status:'available',kappa:0,denominator:20}), '0.00');
assert.equal(ctx.qualityKappaStatus({status:'available',kappa:-.5,denominator:20}), '-0.50');
assert.match(ctx.qualityKappaStatus({status:'constant_answers',kappa:null,denominator:20}),/Not shown/);
assert.match(ctx.qualityKappaStatus({status:'more_pairs_needed',kappa:null,denominator:19,minimum:20}),/19 of 20/);
console.log('Reviewer consistency distinguishes measured zero, negative kappa and unavailable cohorts');
