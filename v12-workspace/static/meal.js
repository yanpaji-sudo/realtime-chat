'use strict';
// V12 加餐资格：仅给直属上级；纯前端只读计算，不改会员库。
let v12MealMarkersOn=true;
let v12MealCache={source:null,day:'',value:null};
let v12MealFilterGroup='',v12MealFilterState='active',v12MealFilterQuery='',v12MealSort='remaining';
function v12MealValidDay(s){
 const day=String(s||'').slice(0,10);
 if(!/^\d{4}-\d{2}-\d{2}$/.test(day))return false;
 const t=new Date(day+'T00:00:00Z');
 return !Number.isNaN(t.valueOf())&&t.toISOString().slice(0,10)===day;
}
function v12MealAddMonth(day){
 if(!v12MealValidDay(day))return '';
 const [year,month,dd]=day.split('-').map(Number);
 const last=new Date(Date.UTC(year,month+1,0)).getUTCDate();
 return new Date(Date.UTC(year,month,Math.min(dd,last))).toISOString().slice(0,10);
}
function v12MealDays(from,to){
 if(!v12MealValidDay(from)||!v12MealValidDay(to))return 0;
 return Math.max(0,Math.round((Date.parse(to+'T00:00:00Z')-Date.parse(from+'T00:00:00Z'))/86400000));
}
function v12MealAnalyze(rows,day){
 const today=v12MealValidDay(day)?day:new Date().toISOString().slice(0,10);
 const byId=new Map(rows.map(m=>[m.id,m])),children=new Map();
 for(const m of rows){
  if(!m.parent_id||m.parent_id===m.id||!byId.has(m.parent_id))continue;
  if(!v12MealValidDay(m.joined_on)||m.joined_on>today)continue;
  const arr=children.get(m.parent_id)||[];arr.push(m);children.set(m.parent_id,arr);
 }
 const map=new Map(),list=[],todayList=[];
 for(const m of rows){
  const direct=(children.get(m.id)||[]).slice().sort((a,b)=>a.joined_on.localeCompare(b.joined_on)||String(a.id).localeCompare(String(b.id)));
  const count=direct.length;
  const yesterdayCount=count-direct.filter(x=>x.joined_on===today).length;
  const todayTriggered=yesterdayCount<5&&count>=2&&count>yesterdayCount;
  const permanent=count>=5;
  const trigger=count>=2?direct[Math.min(4,count-1)].joined_on:'';
  const expires=permanent?'':count>=2?v12MealAddMonth(trigger):'';
  const remaining=permanent?null:expires?v12MealDays(today,expires):0;
  const active=permanent||Boolean(expires&&expires>today);
  const status=permanent?'permanent':active?'active':count>=2?'expired':'none';
  const item={member:m,count,permanent,trigger,expires,remaining,active,status,todayTriggered,
   group:String(m.group_account||m.account||'未分组')};
  map.set(m.id,item);
  if(count>=2)list.push(item);
  if(todayTriggered)todayList.push(item);
 }
 return {map,list,todayList,activeCount:list.filter(x=>x.active).length,permanentCount:list.filter(x=>x.permanent).length};
}
function v12MealData(){
 const day=businessDay||dateNow();
 if(v12MealCache.source!==members||v12MealCache.day!==day){
  v12MealCache={source:members,day,value:v12MealAnalyze(members,day)};
 }
 return v12MealCache.value;
}
function v12MealSummary(m){
 const x=v12MealData().map.get(m.id);
 if(!x||x.status==='none')return '未达到2位直属';
 if(x.permanent)return '长期加餐';
 if(!x.active)return '已到期（'+x.expires+'）';
 return '剩余 '+x.remaining+' 天（至 '+x.expires+'）';
}
function v12MealBadgeLabel(x){
 return x.permanent?'🍱 长期加餐':x.todayTriggered?'🍱 今日加餐 · 剩余'+x.remaining+'天':'🍱 加餐剩余'+x.remaining+'天';
}
function v12MealDecorateCard(card,m){
 const x=v12MealData().map.get(m.id);
 if(!x||!x.active)return;
 card.classList.add('v12-meal-card',x.permanent?'v12-meal-permanent':'v12-meal-temporary');
 if(x.todayTriggered)card.classList.add('v12-meal-today');
 const label=mk('span','v12-meal-card-badge',v12MealBadgeLabel(x));
 label.title='仅本上级加餐 · 直属'+x.count+'人 · '+v12MealSummary(m);
 card.append(label);
}
function v12MealDecorateSvg(group,m,w,h){
 const x=v12MealData().map.get(m.id);
 if(!x||!x.active)return;
 group.classList.add('v12-meal-svg-node',x.permanent?'v12-meal-permanent':'v12-meal-temporary');
 if(x.todayTriggered)group.classList.add('v12-meal-today');
 group.append(svgEl('ellipse',{cx:w/2,cy:h/2,rx:w/2+7,ry:h/2+6,class:'v12-meal-svg-ring',fill:'none','vector-effect':'non-scaling-stroke','aria-hidden':'true'}));
 const txt=x.permanent?'长期加餐':x.todayTriggered?'今日加餐 · '+x.remaining+'天':'加餐剩余 '+x.remaining+'天';
 group.append(svgEl('text',{x:w/2,y:h+15,class:'v12-meal-svg-label','text-anchor':'middle'},txt));
 group.append(svgEl('title',{},'加餐资格仅归该上级；直属'+x.count+'人；'+v12MealSummary(m)));
}
function v12MealSyncTop(){
 const d=v12MealData(),n=el('mealTodayCount'),active=el('mealActiveCount');
 if(n)n.textContent=String(d.todayList.length);
 if(active)active.textContent='当前加餐 '+d.activeCount+'人 · 长期 '+d.permanentCount+'人';
}
function v12MealFocus(m){
 teamFocusId=null;teamFocusRestoreGroup='';selectedTreeGroup='';
 view='branch';branchSelectedAccount=m.account;branchClosed.clear();
 branchFocusRequested=true;branchViewportReady=false;branchResetRequested=true;
 query='';el('search').value='';render();
}
function v12MealRowsSorted(){
 const data=v12MealData();
 let rows=data.list.filter(x=>(!v12MealFilterGroup||x.group===v12MealFilterGroup)
  &&(v12MealFilterState==='all'||v12MealFilterState==='today'&&x.todayTriggered
   ||v12MealFilterState==='active'&&x.active||v12MealFilterState==='permanent'&&x.permanent
   ||v12MealFilterState==='temporary'&&x.active&&!x.permanent
   ||v12MealFilterState==='expired'&&x.status==='expired')
  &&(!v12MealFilterQuery||(x.member.account+' '+(x.member.remark||'')+' '+x.group).toLowerCase().includes(v12MealFilterQuery.toLowerCase())));
 rows.sort((a,b)=>{
  if(v12MealSort==='group')return a.group.localeCompare(b.group,'zh-CN')||a.member.account.localeCompare(b.member.account,'zh-CN');
  if(v12MealSort==='balance')return Number(b.member.balance_cents||0)-Number(a.member.balance_cents||0);
  if(v12MealSort==='profit')return Number(b.member.profit_cents||0)-Number(a.member.profit_cents||0);
  return Number(a.permanent)-Number(b.permanent)||(a.remaining??999999)-(b.remaining??999999)||a.member.account.localeCompare(b.member.account,'zh-CN');
 });
 return rows;
}
function v12MealRenderPage(){
 const d=v12MealData();
 const root=mk('div','v12-meal-page');
 const heading=mk('div','v12-meal-head');
 heading.append(mk('h3','','🍱 加餐名单 · 直属上级资格'));
 heading.append(mk('p','', '只给直属上级加餐：第2/3/4位直属新人加入，按其加入日期获得1个自然月资格；第5位加入转长期加餐。各次一个月有效期不叠加，以最后有效到期日为准。'));
 root.append(heading);
 const stats=mk('div','v12-meal-stats');
 for(const [label,num,filter] of [['今日加餐',d.todayList.length,'today'],['当前加餐',d.activeCount,'active'],['长期加餐',d.permanentCount,'permanent'],['全部曾达标',d.list.length,'all']]){
  const b=mk('button','v12-meal-stat');
  b.type='button';b.append(mk('small','',label),mk('strong','',String(num)));
  b.onclick=()=>{v12MealFilterState=filter;v12MealFilterGroup='';v12MealFilterQuery='';render()};
  stats.append(b);
 }
 root.append(stats);
 const bar=mk('div','v12-meal-filters');
 const groups=mk('select','filter-select');
 groups.append(new Option('全部分组',''));
 for(const g of [...new Set(d.list.map(x=>x.group))].sort((a,b)=>a.localeCompare(b,'zh-CN')))groups.append(new Option('分组 '+g,g));
 groups.value=v12MealFilterGroup;groups.onchange=()=>{v12MealFilterGroup=groups.value;drawRows()};
 const states=mk('select','filter-select');
 for(const [v,t] of [['active','当前加餐'],['today','当日加餐'],['permanent','长期加餐'],['temporary','限时加餐'],['expired','已到期'],['all','全部历史达标']])states.append(new Option(t,v));
 states.value=v12MealFilterState;states.onchange=()=>{v12MealFilterState=states.value;drawRows()};
 const sort=mk('select','filter-select');
 for(const [v,t] of [['remaining','按剩余天数'],['group','按分组'],['balance','按余额'],['profit','按输赢']])sort.append(new Option(t,v));
 sort.value=v12MealSort;sort.onchange=()=>{v12MealSort=sort.value;drawRows()};
 const search=mk('input','v12-meal-search');search.placeholder='搜索账号、备注或分组';search.value=v12MealFilterQuery;search.oninput=()=>{v12MealFilterQuery=search.value;drawRows()};
 bar.append(groups,states,sort,search);root.append(bar);
 const count=mk('p','v12-meal-count');
 root.append(count);
 const scroll=mk('div','v12-meal-scroll');
 const table=mk('table','v12-meal-table');
 const thead=mk('thead'),tr=mk('tr');
 for(const t of ['分组','上级会员账号','备注','直属人数','余额','本人输赢','最近触发日期','加餐截止日期','剩余时间','状态','树状图'])tr.append(mk('th','',t));
 thead.append(tr);table.append(thead);
 const body=mk('tbody');table.append(body);scroll.append(table);root.append(scroll);
 const foot=mk('p','v12-meal-foot','每天自动按北京时间计算；不改变上级或下级的实际余额、收益和加餐发放数据。加入日期修正后会同步重新计算。');
 root.append(foot);
 function drawRows(){
  const all=v12MealRowsSorted(),shown=all.slice(0,500);
  count.textContent='当前符合筛选 '+all.length+' 位上级'+(all.length>500?'，先展示前500位，请筛选缩小范围':'');
  body.replaceChildren();
  if(!shown.length){const tr=mk('tr'),td=mk('td','','没有符合条件的上级会员');td.colSpan=11;tr.append(td);body.append(tr);return}
  for(const x of shown){
   const m=x.member,tr=mk('tr');
   const status=x.permanent?'长期':x.active?'加餐中':'已到期';
   const remain=x.permanent?'长期':x.active?x.remaining+'天':'0天';
   const fields=[x.group,m.account,m.remark||'—',String(x.count),money(m.balance_cents,true),money(m.profit_cents,true),x.trigger||'—',x.expires||'长期',remain,status];
   fields.forEach((val,i)=>{
    const td=mk('td',i===5?amountClass(m.profit_cents,'profit'):i===9?(x.active?'v12-meal-good':'v12-meal-expired'):'',val);
    tr.append(td);
   });
   if(x.todayTriggered)tr.classList.add('v12-meal-row-today');
   const action=mk('td'),btn=mk('button','tiny','🎯 定位');
   btn.type='button';btn.onclick=()=>v12MealFocus(m);action.append(btn);tr.append(action);body.append(tr);
  }
 }
 drawRows();return root;
}
// DOM has already parsed when deferred scripts execute.
const v12MealTodayTile=document.getElementById('mealTodayTile');
if(v12MealTodayTile){
 v12MealTodayTile.addEventListener('click',()=>{view='meal';v12MealFilterState='today';render()});
 v12MealTodayTile.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();view='meal';v12MealFilterState='today';render()}});
}
