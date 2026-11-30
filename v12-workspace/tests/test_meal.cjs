'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/meal.js'),'utf8');
const ctx=vm.createContext({document:{getElementById:()=>null},Date,console});
vm.runInContext(source,ctx,{filename:'meal.js'});
const call=(f,...args)=>vm.runInContext(f+'('+args.map(a=>JSON.stringify(a)).join(',')+')',ctx);
function member(id,parent_id,joined_on){return {id,account:id,parent_id,joined_on,balance_cents:10000,profit_cents:2000,remark:''}}
const nodes=[member('P',null,'2026-09-01'),
 member('A','P','2026-10-01'),member('B','P','2026-11-10'),member('C','P','2026-11-20'),
 member('D','P','2026-11-25'),member('E','P','2026-11-30')];
function analyze(day){return call('v12MealAnalyze',nodes,day)}
let v=analyze('2026-11-05');assert.equal(v.map.get('P').status,'none');
v=analyze('2026-11-10');assert.equal(v.map.get('P').count,2);assert.equal(v.map.get('P').expires,'2026-12-10');assert.equal(v.todayList.length,1);
v=analyze('2026-11-15');assert.equal(v.map.get('P').remaining,25);assert.equal(v.todayList.length,0);
v=analyze('2026-11-20');assert.equal(v.map.get('P').count,3);assert.equal(v.map.get('P').expires,'2026-12-20');
v=analyze('2026-11-25');assert.equal(v.map.get('P').count,4);assert.equal(v.map.get('P').expires,'2026-12-25');
v=analyze('2026-11-30');assert.equal(v.map.get('P').status,'permanent');assert.equal(v.todayList.length,1);
assert.equal(v.map.get('B').status,'none');assert.equal(v.permanentCount,1);
v=analyze('2027-02-01');assert.equal(v.map.get('P').status,'permanent');
assert.equal(call('v12MealAddMonth','2026-01-31'),'2026-02-28');
const expired=[member('G',null,'2025-11-01'),member('H','G','2026-01-01'),member('I','G','2026-02-01')];
const e=call('v12MealAnalyze',expired,'2026-03-05');assert.equal(e.map.get('G').status,'expired');assert.equal(e.map.get('G').remaining,0);
console.log('All parent-only meal qualification tests passed');
