const assert=require('node:assert/strict');
const fs=require('node:fs');
const {test}=require('node:test');
const {replay}=require('../docs/engine.js');
const fixture=fs.readFileSync('recovered.csv','utf8');
test('sample fires then resolves both rules; spent budget is still visible',()=>{
 const r=replay(fixture);
 assert.deepEqual(r.events.map(e=>[e.minute,e.rule,e.state]),[[22,'slow','firing'],[23,'fast','firing'],[32,'fast','resolved'],[38,'slow','resolved']]);
 assert.deepEqual(r.active,{});
 assert.equal(r.budget.errors,550);
 assert.equal(r.budget.allowed_errors,120);
});
test('truncated sample leaves both unresolved',()=>{
 assert.deepEqual(replay(fixture.trim().split('\n').slice(0,30).join('\n')).active,{fast:23,slow:22});
});
test('gaps and absent evidence do not auto-resolve',()=>{
 const r=replay('minute,requests,errors\n0,200,100\n40,0,0');
 assert.deepEqual(r.active,{fast:0,slow:0});
 assert.equal(replay('minute,requests,errors\n0,0,0').budget.consumed_fraction,null);
});
test('quotes and CRLF work; rows with invalid counts or order fail',()=>{
 assert.equal(replay('minute,requests,errors\r\n"0","200","0"\r\n').budget.requests,200);
 assert.throws(()=>replay('minute,requests,errors\n1,2,3'));
 assert.throws(()=>replay('minute,requests,errors\n1,2,1\n1,2,1'));
 assert.throws(()=>replay('minute,requests,errors\n1,2'));
});
