const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const ctx={esc:s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;'),date:s=>s,label:s=>s};vm.createContext(ctx);vm.runInContext(fs.readFileSync('intelligence/static/enrichment.js','utf8'),ctx);
assert.ok(ctx.attentionEvidence({attention:{status:'unavailable',reason:'Incomplete window'}}).includes('Incomplete window'));
assert.ok(!ctx.attentionEvidence({attention:{status:'unavailable'}}).includes('0 pageviews'));
const a={status:'collected',article:'Synthetic <script>',start:'2026-11-01',end:'2026-11-14',previous:0,recent:10,change_percent:null,series:[{date:'2026-11-01',views:0}],url:'https://example.com',api_url:'https://example.com/api',retrieved_at:'today',limitation:'Not show views'};
const html=ctx.attentionEvidence({attention:a});assert.ok(html.includes('Percentage change unavailable'));assert.ok(html.includes('Not show views'));assert.ok(!html.includes('<script>'));assert.ok(html.includes('Daily measurements'));
assert.ok(ctx.sceneEvidence([],true).includes('No supported scene insight'));
const scene={basis:'Second-hand scene report',moment:'Returns key',mechanism:'Trust hypothesis',bumpp_application:'Original social test',alternative:'Prior character attachment',disconfirming_test:'Equal interest weakens hypothesis',citation:{source_label:'Review',quote:'Exact text <script>',url:'https://example.com/scene',passage_id:'s2-p001',retrieved_at:'today'}};
const sh=ctx.sceneEvidence([scene],true);for(const t of ['Second-hand','Returns key','Trust hypothesis','Original social test','Prior character attachment','Equal interest','s2-p001'])assert.ok(sh.includes(t));assert.ok(!sh.includes('<script>'));
assert.ok(fs.readFileSync('intelligence/static/index.html','utf8').includes('src="/enrichment.js"'));
console.log('Deeper evidence UI distinguishes missing data, dated counts, source basis, hypotheses and exact passages');

scene.test_design={comparison_a:'With a costly choice',comparison_b:'Without the cost',viewer_outcome:'Desire to continue',supports:'A higher than B',weakens:'A equal to or below B'};
const tested=ctx.sceneEvidence([scene],true);
for(const label of ['Condition A:', 'Condition B:', 'Measure:', 'Supports the hypothesis:', 'Weakens the hypothesis:', 'not yet run'])assert.ok(tested.includes(label));
assert.ok(tested.includes('A higher than B'));assert.ok(tested.includes('A equal to or below B'));
