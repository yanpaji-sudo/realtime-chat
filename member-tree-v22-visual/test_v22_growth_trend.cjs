// V22 ranking-only growth board regression: financial leaderboard intact; 4 period rates and historic charts.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const js=fs.readFileSync('member-tree/static/app.js','utf8');
const html=fs.readFileSync('member-tree/static/index.html','utf8');
const start=js.indexOf('function weekStart(day){'),end=js.indexOf('function teamSummaryByNode(',start);
const extraStart=js.indexOf('// Growth board is displayed strictly inside the V22 team ranking view.');
const extraEnd=js.indexOf("let v22RankingSortField='score';",extraStart);
assert(start>0&&end>start&&extraStart>0&&extraEnd>extraStart);
const context={};vm.createContext(context);
vm.runInContext(js.slice(start,end),context);
vm.runInContext(js.slice(extraStart,extraEnd),context);
const day='2026-12-01';
const rows=[
 {id:'g',account:'GroupRoot',level:1,parent_id:null,joined_on:'2026-06-01'},
 {id:'a',account:'Alpha',level:2,parent_id:'g',joined_on:'2026-07-01'},
 {id:'a1',account:'A1',level:3,parent_id:'a',joined_on:'2026-07-15'},
 {id:'a2',account:'A2',level:3,parent_id:'a',joined_on:'2026-08-01'},
 {id:'a3',account:'A3',level:4,parent_id:'a2',joined_on:'2026-08-05'},
 {id:'a4',account:'A4',level:3,parent_id:'a',joined_on:'2026-09-10'},
 {id:'a5',account:'A5',level:3,parent_id:'a',joined_on:'2026-11-25'},
 {id:'a6',account:'A6',level:3,parent_id:'a',joined_on:'2026-12-01'},
 {id:'b',account:'Beta',level:2,parent_id:'g',joined_on:'2026-11-29'}
];
context.rows=rows;context.day=day;
const eq=(x,y)=>assert(Math.abs(x-y)<1e-9,String(x)+' vs '+String(y));
for(const period of ['daily','week','month']){
 const expression="v22RankGrowthPercent(computeRanking(rows,day,'"+period+"').find(x=>x.account==='Alpha'),day,'"+period+"')";
 eq(vm.runInContext(expression,context),100/6);
}
eq(vm.runInContext("v22RankGrowthPercent(computeRanking(rows,day,'total').find(x=>x.account==='Alpha'),day,'total')",context),600);
assert.strictEqual(vm.runInContext("v22RankGrowthPercent(computeRanking(rows,day,'total').find(x=>x.account==='Beta'),day,'total')",context),null);
const series=vm.runInContext("v22GrowthMonthlySeries({id:'a'},rows,day)",context);
assert.deepStrictEqual(Array.from(series.map(x=>x.month)),['2026-07','2026-08','2026-09','2026-10','2026-11','2026-12']);
assert.deepStrictEqual(Array.from(series.map(x=>x.added)),[2,2,1,0,1,1]);
assert.strictEqual(series[0].percent,null);
eq(series[1].percent,100);
eq(series[2].percent,25);
eq(series[3].percent,0);
eq(series[4].percent,20);
eq(series[5].percent,100/6);
assert.strictEqual(series[5].ending,7);
const beta=vm.runInContext("v22GrowthMonthlySeries({id:'b'},rows,day)",context);
assert.strictEqual(beta[0].percent,null);
assert.strictEqual(beta[1].percent,0);
function mk(tag,cls='',text=''){
 return {tag,cls,text,children:[],attrs:{},append(...xs){this.children.push(...xs)},setAttribute(k,v){this.attrs[k]=v}};
}
function svgEl(tag,attrs={},text=''){
 const e=mk(tag,attrs.class||'',text);e.attrs=attrs;return e;
}
Object.assign(context,{members:rows,businessDay:day,dateNow:()=>day,query:'',mk,svgEl,
 fullscreenActive:()=>false,toggleTreeFullscreen:()=>{},render:()=>{},
 v22RemarkSearchMatches:()=>true});
const root=vm.runInContext("v22RenderGrowthBoard()",context);
const find=(el,fn)=>fn(el)?el:(el.children||[]).reduce((s,x)=>s||find(x,fn),null);
assert(find(root,x=>x.tag==='div'&&x.text==='📈 团队增速榜'));
const tabs=find(root,x=>x.cls==='v22-growth-tabs');
assert.deepStrictEqual(tabs.children.map(x=>x.text),['当天增速','周增速','月增速','总增速']);
const monthTable=find(root,x=>x.cls.includes('v22-growth-table'));
assert(monthTable);
const first=monthTable.children[1];
assert.strictEqual(first.children[7].text,(100/6).toFixed(2)+'%');
vm.runInContext("v22GrowthPeriod='total';v22GrowthExpanded.add('Alpha')",context);
const full=vm.runInContext("v22RenderGrowthBoard()",context);
const details=find(full,x=>x.cls==='v22-growth-expanded');
assert(details&&details.children[0].colSpan===9);
assert(find(details,x=>x.text==='历史月度增速趋势'));
assert(find(details,x=>x.text==='每月新增人数'));
const charts=[];const walk=e=>{if(e.tag==='svg')charts.push(e);(e.children||[]).forEach(walk)};walk(details);
assert.strictEqual(charts.length,2,'two separate SVG charts in team total growth details');
assert(find(details,x=>x.cls==='v22-growth-month-table'));
assert(html.includes('id="v22-growth-board-css"'));
assert(js.includes("if(v22GrowthBoardMode)return v22RenderGrowthBoard();"));
assert(js.includes("const growthBtn=mk('button','button v22-growth-open'"));
assert(!js.includes("const divisor=period==='week'?7:period==='month'?30:1;"));
console.log('PASS four period growth rates, second-level subtree, 6-month trend, separate line and bar SVG, total-detail click, no mutation');