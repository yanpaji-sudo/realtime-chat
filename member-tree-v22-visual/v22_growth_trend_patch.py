"""V22 leaderboard-only growth board; historic monthly line and bar charts.
Purely frontend: all database, server, financial totals and other pages remain untouched.
"""
from pathlib import Path
p=Path('member-tree/static/app.js')
hp=Path('member-tree/static/index.html')
j=p.read_text(encoding='utf8')
h=hp.read_text(encoding='utf8')
def change(old,new,name):
 global j
 assert j.count(old)==1,(name,j.count(old))
 j=j.replace(old,new,1)

# The period growth rate is new / (ending team count - new), with no /7 or /30.
change('return days>0?100/(n-1)/days:null;', 'return days>=0?100*(n-1):null;', 'total growth')
change(" const divisor=period==='week'?7:period==='month'?30:1;\n return 100*adds/prior/divisor;",
       ' return 100*adds/prior;', 'week and month growth')
change("'1÷（团队总人数－1）÷该团队首位成员加入至今的天数'",
       "'（当前团队人数－初始1人）÷初始1人'",'total tooltip')
change("'本周新增人数÷（团队总人数－本周新增人数）÷7'",
       "'本周新增人数÷（团队总人数－本周新增人数）'",'week tooltip')
change("'本月新增人数÷（团队总人数－本月新增人数）÷30'",
       "'本月新增人数÷（团队总人数－本月新增人数）'",'month tooltip')
change("新增百分比：当日＝新增÷（团队人数－当日新增）；本周＝新增÷（团队人数－本周新增）÷7；本月＝新增÷（团队人数－本月新增）÷30；总榜＝1÷（团队人数－1）÷本团队首位会员加入至今的天数。无历史基数或不足一天显示“—”。",
       "新增百分比：当日/周/月＝本期新增÷（期末团队人数－本期新增）；总榜＝（团队人数－1）÷初始1人；期初人数为0时显示“—”。",
       'growth description')

growth=r'''
// Growth board is displayed strictly inside the V22 team ranking view.
let v22GrowthBoardMode=false;
let v22GrowthPeriod='month';
let v22GrowthDescending=true;
let v22GrowthExpanded=new Set();
function v22GrowthValidDate(value){
 const v=String(value||'').slice(0,10);
 if(!/^\d{4}-\d{2}-\d{2}$/.test(v))return false;
 const d=new Date(v+'T12:00:00Z');
 return !Number.isNaN(d.valueOf())&&d.toISOString().slice(0,10)===v;
}
function v22GrowthHistoryMonths(start,end){
 if(!v22GrowthValidDate(start)||!v22GrowthValidDate(end)||start>end)return [];
 const months=[],d=new Date(start.slice(0,7)+'-01T12:00:00Z');
 for(let i=0;i<300&&d.toISOString().slice(0,7)<=end.slice(0,7);i++){
  months.push(d.toISOString().slice(0,7));d.setUTCMonth(d.getUTCMonth()+1);
 }
 return months;
}
function v22GrowthTeamRows(team,rows,day){
 const index=new Map(rows.map(m=>[m.id,m]));
 const children=new Map();
 for(const member of rows){
  const key=member.parent_id||'';
  if(!children.has(key))children.set(key,[]);
  children.get(key).push(member.id);
 }
 const out=[],stack=[team.id],seen=new Set();
 while(stack.length){
  const id=stack.pop();if(seen.has(id))continue;seen.add(id);
  const m=index.get(id);
  if(m&&v22GrowthValidDate(m.joined_on)&&m.joined_on<=day)out.push(m);
  for(const child of children.get(id)||[])stack.push(child);
 }
 return out;
}
function v22GrowthMonthlySeries(entry,rows,day){
 const people=v22GrowthTeamRows(entry,rows,day);
 const earliest=people.reduce((s,m)=>!s||m.joined_on<s?m.joined_on:s,'');
 const buckets=new Map();
 for(const m of people){
  const month=m.joined_on.slice(0,7);
  buckets.set(month,(buckets.get(month)||0)+1);
 }
 let prior=0;
 return v22GrowthHistoryMonths(earliest,day).map(month=>{
  const added=buckets.get(month)||0;
  const item={month,added,prior,ending:prior+added,percent:prior>0?100*added/prior:null};
  prior+=added;return item;
 });
}
function v22GrowthPct(team,day,period){return v22RankGrowthPercent(team,day,period)}
function v22GrowthFmt(pct){return pct===null||!Number.isFinite(pct)?'—':pct.toFixed(2)+'%'}
function v22GrowthToggle(account){
 v22GrowthExpanded.has(account)?v22GrowthExpanded.delete(account):v22GrowthExpanded.add(account);render();
}
function v22GrowthSvgChart(series,kind){
 const rate=kind==='rate',heading=rate?'历史月度增速趋势':'每月新增人数';
 const wrap=mk('section','v22-growth-chart');wrap.append(mk('h4','',heading));
 const width=Math.max(640,series.length*90+96),height=265,left=55,right=25,top=24,bottom=53;
 const plotW=width-left-right,plotH=height-top-bottom;
 const nums=series.map(x=>rate?x.percent:x.added).filter(x=>x!==null&&Number.isFinite(x));
 const highest=Math.max(rate?10:1,...nums),maxVal=Math.max(rate?10:1,Math.ceil(highest*1.12));
 const svg=svgEl('svg',{class:'v22-growth-svg',viewBox:'0 0 '+width+' '+height,width,height,role:'img','aria-label':heading});
 for(let step=0;step<=4;step++){
  const y=top+plotH*(1-step/4);
  svg.append(svgEl('line',{x1:left,y1:y,x2:width-right,y2:y,class:'v22-growth-grid'}));
  svg.append(svgEl('text',{x:left-10,y:y+4,'text-anchor':'end',class:'v22-growth-axis'},
   (maxVal*step/4).toFixed(0)+(rate?'%':'人')));
 }
 const gap=plotW/Math.max(1,series.length),dots=[];
 series.forEach((v,i)=>{
  const x=left+gap*(i+.5),n=rate?v.percent:v.added;
  svg.append(svgEl('text',{x,y:height-18,'text-anchor':'middle',class:'v22-growth-axis'},v.month.slice(5)+'月'));
  if(rate){dots.push(n===null?null:{x,y:top+plotH-n/maxVal*plotH,value:n,item:v});return}
  const bh=n/maxVal*plotH,bar=svgEl('rect',{x:x-Math.min(28,gap*.32),y:top+plotH-bh,
   width:Math.min(56,gap*.64),height:Math.max(bh,0),rx:5,class:'v22-growth-bar'});
  bar.append(svgEl('title',{},v.month+' 新增'+n+'人，月初'+v.prior+'人'));
  svg.append(bar);
 });
 if(rate){
  let run=[];
  const flush=()=>{
   if(run.length>1)svg.append(svgEl('polyline',{points:run.map(p=>p.x+','+p.y).join(' '),
    fill:'none',class:'v22-growth-line'}));
   run=[];
  };
  for(const pt of dots){if(!pt){flush();continue}run.push(pt)}flush();
  for(const pt of dots){if(!pt)continue;
   const circle=svgEl('circle',{cx:pt.x,cy:pt.y,r:4.4,class:'v22-growth-dot'});
   circle.append(svgEl('title',{},pt.item.month+' 增速'+v22GrowthFmt(pt.value)));
   svg.append(circle);
  }
 }
 const scroll=mk('div','v22-growth-chart-scroll');scroll.append(svg);wrap.append(scroll);return wrap;
}
function v22GrowthTrend(entry,day){
 const series=v22GrowthMonthlySeries(entry,members,day);
 const detail=mk('div','v22-growth-trend');
 detail.append(mk('h3','',entry.account+' · '+(entry.teamName||'团队')+' 历史月度统计'));
 detail.append(mk('p','v22-growth-note','每月增速 = 当月新增人数 ÷ 月初团队人数 × 100%。建队首月期初人数为0，增速显示“—”；新增人数仍正常展示。'));
 if(!series.length){detail.append(mk('p','', '缺少有效加入日期，暂无趋势'));return detail}
 detail.append(v22GrowthSvgChart(series,'rate'),v22GrowthSvgChart(series,'adds'));
 const table=mk('table','v22-growth-month-table'),head=mk('tr');
 ['月份','月初人数','当月新增','月末人数','月度增速'].forEach(t=>head.append(mk('th','',t)));
 table.append(head);
 for(const item of series){
  const tr=mk('tr');
  [item.month,item.prior,item.added,item.ending,v22GrowthFmt(item.percent)].forEach(x=>tr.append(mk('td','',String(x))));
  table.append(tr);
 }
 const scroll=mk('div','v22-growth-chart-scroll');scroll.append(table);detail.append(scroll);return detail;
}
function v22RenderGrowthBoard(){
 const day=businessDay||dateNow(),period=v22GrowthPeriod;
 const all=computeRanking(members,day,period);
 const ordered=all.slice().sort((a,b)=>{
  const x=v22GrowthPct(a,day,period),y=v22GrowthPct(b,day,period);
  if(x===null||y===null){if(x===null&&y!==null)return 1;if(y===null&&x!==null)return -1}
  if(x!==null&&y!==null&&x!==y)return v22GrowthDescending?y-x:x-y;
  return b.newCount-a.newCount||a.account.localeCompare(b.account,'zh-CN');
 });
 const root=mk('div','ranking v22-growth-board'),header=mk('div','ranking-header');
 header.append(mk('div','ranking-title','📈 团队增速榜'));
 const back=mk('button','button','← 返回资金排行榜');back.onclick=()=>{v22GrowthBoardMode=false;v22GrowthExpanded.clear();render()};header.append(back);
 const tabs=mk('div','v22-growth-tabs');
 for(const [key,title] of [['daily','当天增速'],['week','周增速'],['month','月增速'],['total','总增速']]){
  const b=mk('button','button'+(period===key?' selected':''),title);
  b.type='button';b.onclick=()=>{v22GrowthPeriod=key;v22GrowthExpanded.clear();render()};tabs.append(b);
 }header.append(tabs);
 const sort=mk('button','button',v22GrowthDescending?'↓ 增速从高到低':'↑ 增速从低到高');
 sort.onclick=()=>{v22GrowthDescending=!v22GrowthDescending;render()};header.append(sort);
 const maximize=mk('button','button',fullscreenActive()?'⛶ 退出全屏':'⛶ 排行榜最大化');
 maximize.onclick=toggleTreeFullscreen;header.append(maximize);
 header.append(mk('p','v22-growth-note','仅统计第二层团队及其全部下级。当天、周、月增速＝期间新增人数÷（期末团队人数－期间新增人数）；总增速＝（团队人数－1）÷初始1人。'));
 if(period==='total')header.append(mk('p','v22-growth-note','点击团队名称或“查看月度趋势”，展示历月增速折线图及每月新增人数柱状图。'));
 root.append(header);
 const shell=mk('div','table-scroll'),table=mk('table','member-table v22-growth-table'),head=mk('tr');
 ['名次','团队名称','第二层账号','所属第1层','团队总人数',period==='total'?'累计新增人数':'本期新增人数','期初基数',period==='total'?'累计总增速':'增速百分比','操作'].forEach(s=>head.append(mk('th','',s)));
 table.append(head);
 const filtered=ordered.filter(x=>!query||v22RemarkSearchMatches(x,query));
 filtered.forEach((entry,i)=>{
  const rate=v22GrowthPct(entry,day,period),base=period==='total'?1:Math.max(0,entry.teamCount-entry.newCount),added=period==='total'?Math.max(0,entry.teamCount-1):entry.newCount;
  const tr=mk('tr');tr.append(mk('td','',String(i+1)));
  const nameTd=mk('td'),name=mk('button','v22-growth-link',entry.teamName||entry.account);
  name.type='button';name.onclick=()=>v22GrowthToggle(entry.account);nameTd.append(name);tr.append(nameTd);
  [entry.account,entry.group||'—',entry.teamCount,added,base,v22GrowthFmt(rate)].forEach((x,index)=>tr.append(mk('td',index===5?'v22-growth-percent':'',String(x))));
  const ops=mk('td'),btn=mk('button','tiny',v22GrowthExpanded.has(entry.account)?'收起':period==='total'?'查看月度趋势':'查看计算');
  btn.onclick=()=>v22GrowthToggle(entry.account);ops.append(btn);tr.append(ops);table.append(tr);
  if(v22GrowthExpanded.has(entry.account)){
   const detail=mk('tr','v22-growth-expanded'),cell=mk('td');cell.colSpan=9;
   if(period==='total')cell.append(v22GrowthTrend(entry,day));
   else cell.append(mk('p','v22-growth-note',entry.account+' 本期新增 '+added+'人 ÷ 期初 '+base+'人 = '+v22GrowthFmt(rate)));
   detail.append(cell);table.append(detail);
  }
 });
 if(!filtered.length){const row=mk('tr'),cell=mk('td','empty','无符合条件的第二层团队');cell.colSpan=9;row.append(cell);table.append(row)}
 shell.append(table);root.append(shell);return root;
}
'''
assert j.count("let v22RankingSortField='score';")==1
j=j.replace("let v22RankingSortField='score';",growth+"\nlet v22RankingSortField='score';",1)
change("function renderRanking(){","function renderRanking(){\n if(v22GrowthBoardMode)return v22RenderGrowthBoard();",'ranking only')
change(" header.append(tabs);\n header.append(mk('p','ranking-note',",
       " header.append(tabs);\n const growthBtn=mk('button','button v22-growth-open','📈 增速榜');growthBtn.type='button';growthBtn.onclick=()=>{v22GrowthBoardMode=true;v22GrowthPeriod='month';v22GrowthExpanded.clear();render()};header.append(growthBtn);\n header.append(mk('p','ranking-note',",
       'finance mode switch')
assert j.count('function v22RenderGrowthBoard(')==1
assert h.count('</body>')==1
h=h.replace('</body>',r'''
<style id="v22-growth-board-css">
.v22-growth-board{width:100%;min-width:0}
.v22-growth-open{border-color:#9cbedb!important;color:#16609c!important;font-weight:800}
.v22-growth-tabs{display:flex;gap:8px;flex-wrap:wrap;margin:9px 0}
.v22-growth-note{font-size:12px;color:#587087;line-height:1.7;margin:8px 0}
.v22-growth-table th,.v22-growth-table td{text-align:center;white-space:nowrap}
.v22-growth-table .v22-growth-percent{font-weight:900;color:#18784e;font-variant-numeric:tabular-nums}
.v22-growth-link{background:transparent;color:#155f9e;border:0;text-decoration:underline;cursor:pointer;font-weight:800;padding:4px}
.v22-growth-expanded td{padding:9px 12px!important;background:#f8fbff}
.v22-growth-trend{border:1px solid #dee7f1;border-radius:12px;padding:14px;background:white;text-align:left}
.v22-growth-trend h3{font-size:17px;margin:3px 0 8px}
.v22-growth-chart{border:1px solid #e3eaf2;border-radius:10px;background:white;padding:12px;margin:12px 0}
.v22-growth-chart h4{font-size:13px;font-weight:800;margin:0 0 7px;color:#203553}
.v22-growth-chart-scroll{overflow-x:auto;max-width:100%}
.v22-growth-svg{display:block;min-width:620px;max-width:none}
.v22-growth-grid{stroke:#e3eaf3;stroke-width:1}
.v22-growth-axis{fill:#6c7f90;font-size:12px}
.v22-growth-line{stroke:#5198ed;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.v22-growth-dot{fill:#5198ed;stroke:white;stroke-width:1.5}
.v22-growth-bar{fill:#5198ed}
.v22-growth-month-table{border-collapse:collapse;min-width:550px;width:100%;font-size:12px}
.v22-growth-month-table th,.v22-growth-month-table td{border-bottom:1px solid #e8edf5;padding:10px;text-align:center}
.v22-growth-month-table th{background:#edf4fe}
</style>
</body>''',1)
p.write_text(j,encoding='utf8')
hp.write_text(h,encoding='utf8')
print('PATCH OK: V22 only ranking, 4 rates, monthly SVG line+bars, 0-division guard')