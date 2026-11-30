const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const elements={'#title-content':{contains:()=>false},'#modal':{open:false},'#title-update':{hidden:true,innerHTML:''},'#title-refresh':{}};
const ctx={window:{addEventListener(){}},document:{activeElement:null},clearTimeout,setTimeout,
 state:{candidates:[{id:'c'}],findings:[{id:'f',candidate_id:'c',version:1}],evaluations:{groups:[{id:'g',candidate_id:'c',finding_id:'f',version_id:'v',required:2,completed:0,claimed:0,mine:0,assigned:0}]},research_agent:{runs:[]}},
 view:'titles',scDirty:false,scCorrection:null,$:s=>elements[s],scGroups:()=>ctx.state.evaluations.groups};
vm.createContext(ctx);vm.runInContext(fs.readFileSync('intelligence/static/workspace.js','utf8'),ctx);
vm.runInContext("titleSelected='c';",ctx);
const initial=ctx.titleFingerprint();
ctx.state.evaluations.groups[0].claimed=false;ctx.state.evaluations.groups[0].mine=false;
assert.equal(ctx.titleFingerprint(),initial,'Equivalent SQLite integer and context boolean flags must not trigger a refresh');
ctx.state.evaluations.groups[0]=Object.fromEntries(Object.entries(ctx.state.evaluations.groups[0]).reverse());
assert.equal(ctx.titleFingerprint(),initial,'API object key order must not trigger a refresh');
vm.runInContext('titleSignature=titleFingerprint();titleDrawContent=()=>{throw Error("Background refresh replaced the reading workspace")};titleDrawQueue=()=>{throw Error("Background refresh replaced the title selector")};',ctx);
ctx.titleRefreshVisible();assert.equal(elements['#title-update'].hidden,true);
ctx.state.evaluations.groups[0].completed=1;
ctx.titleRefreshVisible();assert.equal(elements['#title-update'].hidden,false);
const listener=elements['#title-refresh'].onclick;
ctx.titleRefreshVisible();assert.equal(elements['#title-refresh'].onclick,listener,'Repeated polls must preserve the update button and focus');
ctx.scDirty=true;ctx.titleRefreshVisible();assert.equal(elements['#title-refresh'].onclick,listener);
console.log('Workspace polling preserves reading, drafts, navigation and equivalent boolean states');
(async()=>{
 let redraws=0;ctx.scMessage=message=>{ctx.lastMessage=message;};
 ctx.scFlush=async()=>{throw Error('Draft could not be saved');};
 await listener();assert.equal(ctx.lastMessage,'Draft could not be saved');
 ctx.scFlush=async()=>{};ctx.titleDrawQueue=()=>{};ctx.titleDrawContent=async()=>{redraws++;};
 await listener();assert.equal(redraws,1,'Only an explicit update click should redraw after saving');
 console.log('Explicit updates save first and preserve the workspace on save failure');
})().catch(error=>{console.error(error);process.exitCode=1;});

for(const status of ['VERIFYING','REVISING'])assert.equal(ctx.titleStage({id:'c'},{id:'f'},null,{status}).key,'running');
