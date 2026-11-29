const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const ctx={};vm.createContext(ctx);vm.runInContext(fs.readFileSync('intelligence/static/recall.js','utf8'),ctx);
assert.equal(ctx.recallRate({status:'FINAL',denominator:3,recall:2/3}),'67%');
assert.equal(ctx.recallRate({status:'FINAL',denominator:3,recall:0}),'0%');
for(const status of ['DRAFT','CHECKING','EXPIRED'])assert.equal(ctx.recallRate({status,denominator:3,recall:2/3}),'—');
for(const recall of [null,undefined,NaN])assert.equal(ctx.recallRate({status:'FINAL',denominator:3,recall}),'—');
assert.equal(ctx.recallRate({status:'FINAL',denominator:0,recall:0}),'—');
console.log('Recall displays confirmed final results; partial, empty and expired results remain unmeasured');
