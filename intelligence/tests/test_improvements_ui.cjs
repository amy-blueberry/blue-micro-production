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
