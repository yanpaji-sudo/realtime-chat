'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const full=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8');
const stop=full.indexOf("\n'use strict';\nconst el=id=>");
assert.ok(stop>0,'meal code is expected inside allowed app.js route');
const source=full.slice(0,stop);
const ctx=vm.createContext({document:{getElementById:()=>null},Date,console});
vm.runInContext(source,ctx,{filename:'app.js meal section'});
const call=(fn,...args)=>vm.runInContext(fn+'('+args.map(v=>JSON.stringify(v)).join(',')+')',ctx);
const member=(id,parent_id,joined_on,level)=>({id,account:id,parent_id,joined_on,level:level===undefined?(parent_id?2:1):level,balance_cents:10000,profit_cents:2000,remark:'',group_account:'01'});
const G=member('01',null,'2026-01-01',1),P=member('P','01','2026-09-01');
const A=member('A','P','2026-10-01'),B=member('B','P','2026-11-10'),C=member('C','P','2026-11-20'),D=member('D','P','2026-11-25'),E=member('E','P','2026-11-30');
const nodes=[G,P,A,B,C,D,E];
const analyze=(rows,day)=>call('v12MealAnalyze',rows,day);
let v=analyze(nodes,'2026-11-05');
assert.equal(v.map.get('P').status,'none');
v=analyze(nodes,'2026-11-10');assert.equal(v.map.get('P').count,2);
assert.equal(v.map.get('P').expires,'2026-12-10');assert.equal(v.todayList.length,1);
assert.equal(v.map.get('P').gapAlert,true); // Oct 01 to Nov 10 exceeds one calendar month
assert.ok(!v.list.some(x=>x.member.id==='01'),'first-tier group head excluded from roster');
v=analyze(nodes,'2026-11-15');assert.equal(v.map.get('P').remaining,25);assert.equal(v.todayList.length,0);
v=analyze(nodes,'2026-11-20');assert.equal(v.map.get('P').count,3);assert.equal(v.map.get('P').gapAlert,false);
v=analyze(nodes,'2026-11-25');assert.equal(v.map.get('P').count,4);assert.equal(v.map.get('P').expires,'2026-12-25');
v=analyze(nodes,'2026-11-30');assert.equal(v.map.get('P').status,'permanent');assert.equal(v.todayList.length,1);
assert.equal(v.map.get('P').last7Start,'2026-11-24');assert.equal(v.map.get('P').last7Base,3);assert.equal(v.map.get('P').last7New,2);assert.equal(v.map.get('P').last7Alert,false);
assert.equal(v.map.get('B').status,'none');assert.equal(v.permanentCount,1);
v=analyze(nodes,'2027-02-01');assert.equal(v.map.get('P').status,'permanent');
assert.equal(call('v12MealAddMonth','2026-01-31'),'2026-02-28');
assert.equal(call('v12MealAddMonth','2028-01-31'),'2028-02-29');
const expired=[G,member('Q','01','2025-11-01'),member('H','Q','2026-01-01'),member('I','Q','2026-02-01')];
const x=analyze(expired,'2026-03-05');assert.equal(x.map.get('Q').status,'expired');assert.equal(x.map.get('Q').remaining,0);
assert.ok(x.list.some(i=>i.member.id==='Q'),'member with two direct downlines remains visible after expiration');
assert.equal(x.map.get('Q').gapAlert,false,'exact one natural month is not a red warning');
// Rolling seven full calendar days including today; includes descendants at all depths.
const w=[G,member('W','01','2025-01-01')];
for(let i=0;i<200;i++)w.push(member('old'+i,'W','2026-01-01',3));
for(let i=0;i<21;i++)w.push(member('new'+i,'old0','2026-11-30',4));
const a=analyze(w,'2026-11-30').map.get('W');
assert.equal(a.permanent,true);assert.equal(a.last7Start,'2026-11-24');assert.equal(a.last7Base,200);assert.equal(a.last7New,21);
assert.equal(a.last7GrowthPct,10.5);assert.equal(a.last7Alert,false,'10.5 percent must not trigger warning');
const low=analyze(w.slice(0,-2),'2026-11-30').map.get('W');
assert.equal(low.last7New,19);assert.equal(low.last7Alert,true,'below 10.5 percent triggers warning');

const onTuesday=analyze(w,'2026-12-01').map.get('W');
assert.equal(onTuesday.last7Start,'2026-11-25','Tuesday must not reset to start of week');
assert.equal(onTuesday.last7Base,200);
assert.equal(onTuesday.last7New,21);
assert.equal(onTuesday.last7Alert,false);
const onSunday=analyze(w,'2026-12-06').map.get('W');
assert.equal(onSunday.last7Start,'2026-11-30','Sunday window includes preceding Monday');
assert.equal(onSunday.last7New,21);
const nextMonday=analyze(w,'2026-12-07').map.get('W');
assert.equal(nextMonday.last7Start,'2026-12-01');
assert.equal(nextMonday.last7New,0,'members from exactly seven days ago leave rolling window');
assert.equal(nextMonday.last7Base,221,'former new recruits roll into baseline');
assert.equal(nextMonday.last7Alert,true);
const inAnotherWeek=analyze(nodes,'2026-12-02').map.get('P');
assert.equal(inAnotherWeek.last7Start,'2026-11-26');
assert.equal(inAnotherWeek.last7Base,4); // Nov 25 is now in the baseline
assert.equal(inAnotherWeek.last7New,1);

const onlyNew=[G,member('Z','01','2026-11-30')];
for(let i=0;i<5;i++)onlyNew.push(member('fresh'+i,'Z','2026-11-30',3));
const noBase=analyze(onlyNew,'2026-11-30').map.get('Z');
assert.equal(noBase.last7Base,0);assert.equal(noBase.last7GrowthPct,null);assert.equal(noBase.last7Alert,false);
for(const prefix of ['01','02','03','06','08']){
 const root=member(prefix,null,'2025-01-01',1);
 const rows=[root,...Array.from({length:6},(_,i)=>member(prefix+'child'+i,prefix,'2026-01-01',2))];
 const result=analyze(rows,'2026-11-30');
 assert.ok(!result.list.some(x=>x.member.id===prefix),prefix+' group root excluded');
 assert.equal(result.map.get(prefix).excluded,true);
}

// Excluded SAN heads are not listed or marked, but their members remain in the tree.
for(const acc of ['San001','san002','SAN003','SaN04','SAN005','san006','san0007','San008']){
 const node=member(acc,'01','2026-01-01',2);
 const rows=[G,node,...Array.from({length:5},(_,i)=>member(acc+'d'+i,acc,'2026-02-01',3))];
 const out=analyze(rows,'2026-11-30');
 assert.equal(out.map.get(acc).excluded,true,acc+' must be excluded case-insensitively');
 assert.equal(out.map.get(acc).inRoster,false);
 assert.equal(out.list.some(x=>x.member.id===acc),false);
 assert.equal(out.map.get(acc+'d0').excluded,false,'descendants are not automatically excluded');
}
assert.equal(call('v12MealAccountKey','SAN001'),'SAN1');
assert.equal(call('v12MealAccountKey','san002'),'SAN2');
assert.equal(call('v12MealAccountKey','San008'),'SAN8');
assert.equal(call('v12MealAccountKey','SAN005'),'SAN5'); // SAN005 is now excluded
const exiting=[G,member('T','01','2026-09-01'),member('T1','T','2026-10-01',3),member('T2','T','2026-11-10',3)];
// Last 2nd recruit entered Nov 10; qualification expires Dec 10.
const in8=analyze(exiting,'2026-12-02').map.get('T');
assert.equal(in8.remaining,8);assert.equal(in8.expiringSoon,false);assert.equal(in8.inRoster,true);
const in7=analyze(exiting,'2026-12-03').map.get('T');
assert.equal(in7.remaining,7);assert.equal(in7.expiringSoon,true);assert.equal(in7.active,true);
const in1=analyze(exiting,'2026-12-09').map.get('T');
assert.equal(in1.remaining,1);assert.equal(in1.expiringSoon,true);
const expiresToday=analyze(exiting,'2026-12-10');
assert.equal(expiresToday.map.get('T').active,false);
assert.equal(expiresToday.map.get('T').expiryDays,0);
assert.equal(expiresToday.map.get('T').inRoster,true);
assert.equal(expiresToday.expiredCount,1);
const lastVisible=analyze(exiting,'2026-12-16');
assert.equal(lastVisible.map.get('T').expiryDays,6);
assert.equal(lastVisible.map.get('T').inRoster,true);
assert.ok(lastVisible.list.some(x=>x.member.id==='T'));
const firstHidden=analyze(exiting,'2026-12-17');
assert.equal(firstHidden.map.get('T').expiryDays,7);
assert.equal(firstHidden.map.get('T').inRoster,false);
assert.equal(firstHidden.list.some(x=>x.member.id==='T'),false);
assert.equal(firstHidden.alertCount,0,'old red gap warnings must also leave roster');
const near=analyze(exiting,'2026-12-03');
assert.equal(near.expiringCount,1);
assert.equal(near.list[0].expiringSoon,true);
assert.equal(near.list[0].warning,'直属2人加入间隔超过1个月','original red gap warning remains');
const renewed=analyze([...exiting,member('T3','T','2026-12-15',3)],'2026-12-17');
assert.equal(renewed.map.get('T').status,'active');
assert.equal(renewed.map.get('T').inRoster,true);
assert.equal(renewed.map.get('T').expiryDays,null);
assert.equal(renewed.map.get('T').expires,'2027-01-15');
const notExcluded=[G,member('SAN009','01','2026-01-01',2)];
for(let j=0;j<5;j++)notExcluded.push(member('san009-'+j,'SAN009','2026-02-01',3));
assert.equal(analyze(notExcluded,'2026-11-30').map.get('SAN009').excluded,false);
assert.equal(analyze(notExcluded,'2026-11-30').map.get('SAN009').inRoster,true);


// Persistent rolling seven-day consecutive failures only since reaching the 5th direct.
const streakRows=[G,member('ST','01','2026-09-01',2)];
for(let i=0;i<5;i++)streakRows.push(member('STdirect'+i,'ST',i===4?'2026-11-13':'2026-09-01',3));
for(let i=0;i<100;i++)streakRows.push(member('STold'+i,'STdirect0','2026-09-02',4));
streakRows.push(member('STwk2','STdirect0','2026-11-20',4));
streakRows.push(member('STwk1','STdirect0','2026-11-29',4));
let streak=analyze(streakRows,'2026-11-30').map.get('ST');
assert.equal(streak.permanent,true);
assert.equal(streak.trigger,'2026-11-13');
assert.equal(streak.consecutiveMissed,3,'three adjacent 7-day windows failed since permanence began');
assert.equal(streak.last7Alert,true);
const strong=[...streakRows];
for(let i=0;i<20;i++)strong.push(member('STgrowth'+i,'STdirect0','2026-11-30',4));
const recovered=analyze(strong,'2026-11-30').map.get('ST');
assert.equal(recovered.last7Alert,false);
assert.equal(recovered.consecutiveMissed,0,'current qualified 7-day window resets streak');
assert.equal(analyze(nodes,'2026-11-30').map.get('P').consecutiveMissed,0,'growth above threshold resets');
assert.ok(full.includes("['会员账号','成员信息'")===false,'headers use a full labels array, not abbreviated hardcoded match');
assert.ok(full.includes("'仓位','引流收入'"),'new display has requested columns');
assert.ok(full.includes("Math.abs(Number(c||0))"),'abs display only');
assert.ok(full.includes("amountClass(m.profit_cents,'profit')"),'original sign controls profit colors');
assert.ok(full.includes("连续不达标（7天/周）"),'consecutive period column is displayed');
assert.ok(full.includes("meal/subsidy-date/"),'admin persists subsidy date via API');

assert.ok(full.includes("meal.onclick=v12MealOpen"),'branch menu button opens overlay');
assert.ok(full.includes("if(t.meal)t.meal.hidden=view!=='branch'"),'branch-only menu button');
console.log('V12 add-meal tests passed: root exclusions, red two-person gap, 7-day rolling boundaries, SAN01–SAN08 exclusions, 7-day expiry retention, rolling failure streak, positive display, popup wiring');
