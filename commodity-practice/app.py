import os,json,secrets,threading,hmac,time,math
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from urllib.parse import urlparse
from datetime import datetime,timezone
lock=threading.RLock()
def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
rows=[('XAU','黄金','贵金属',648.4,'克'),('XAG','白银','贵金属',8.6,'克'),('XPT','铂金','贵金属',310,'克'),('WTI','WTI原油','能源',68.5,'桶'),('BRENT','布伦特原油','能源',72.8,'桶'),('NG','天然气','能源',3.6,'单位'),('CU','铜','工业金属',9.4,'千克'),('AL','铝','工业金属',2.6,'千克'),('NI','镍','工业金属',15.8,'千克'),('SOY','大豆','农产品',4.8,'千克'),('CORN','玉米','农产品',2.4,'千克'),('WHEAT','小麦','农产品',2.9,'千克')]
goods={a:dict(code=a,name=b,category=c,price=d,buy=round(d*1.001,4),sell=round(d*.999,4),base=d,unit=e,history=[d]) for a,b,c,d,e in rows}
# Explicitly synthetic teaching history; no exchange market feed.
def practice_history(base,code):
 now=int(time.time())
 anchor=now-now%60
 phase=sum(ord(x) for x in code)
 times=sorted(set([anchor-i*3600 for i in range(168,1,-1)]+[anchor-i*60 for i in range(120,-1,-1)]))
 return [[t,round(max(base*.5,base*(1+.008*math.sin(i*.19+phase)+.004*math.cos(i*.53+phase))),4)] for i,t in enumerate(times[:-1])]+[[now,base]]
for g in goods.values():
 g['ticks']=practice_history(g['price'],g['code'])

trainers=[dict(id='T01',name='黄金练习员 A',code='XAU',description='黄金现货买入练习'),dict(id='T02',name='能源练习员 B',code='WTI',description='原油买入练习'),dict(id='T03',name='金属练习员 C',code='CU',description='铜买入练习'),dict(id='T04',name='农产练习员 D',code='SOY',description='大豆买入练习')]
sessions={};admins={};audit=[];attempts={}
def new_account(uid=None,cap=2):
 return dict(uid=uid or 'SIM-'+secrets.token_hex(5).upper(),cap=cap,balance=100000,positions=[],orders=[],flows=[dict(time=stamp(),kind='初始练习积分',amount=100000)],settings={})
def flow(a,kind,amount):
 a['flows'].insert(0,dict(time=stamp(),kind=kind,amount=round(amount,2)));del a['flows'][200:]
def follow_amount(a,level):
 equity=a['balance']+sum(goods[p['code']]['sell']*p['qty'] for p in a['positions'])
 used=sum(p['price']*p['qty'] for p in a['positions'] if p.get('follow'))
 return max(0,math.floor(min(a['balance'],equity*level/10-used)*100+1e-7)/100)
def num(v):
 n=float(v)
 if not math.isfinite(n) or n<=0 or n>1e9:raise ValueError('数值必须大于零且在练习范围内')
 return n
def log(msg): audit.insert(0,{'time':stamp(),'message':msg});del audit[200:]
def state(a):
 positions=[]
 for p in a['positions']:
  g=goods[p['code']]
  positions.append(dict(p,now=g['sell'],pnl=round((g['sell']-p['price'])*p['qty'],2)))
 realized=sum(o.get('realized',0) for o in a['orders'])
 today=sum(o.get('realized',0) for o in a['orders'] if o['time'][:10]==stamp()[:10])
 return dict(uid=a['uid'],cap=a['cap'],followMax=follow_amount(a,a['cap']),levels=[follow_amount(a,i) for i in range(1,10)],flows=a['flows'],settings=a['settings'],realized=round(realized,2),today=round(today,2),balance=round(a['balance'],2),assets=round(a['balance']+sum(p['now']*p['qty'] for p in positions),2),positions=positions,orders=a['orders'][:100],goods=list(goods.values()),trainers=trainers,audit=audit[:10])
HTML=r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>商品模拟训练中心</title><link rel="preconnect" href="https://s3.tradingview.com"><link rel="preconnect" href="https://www.tradingview.com"><link rel="dns-prefetch" href="https://www.tradingview.com"><style>
*{box-sizing:border-box}body{margin:0;background:#edf2f8;color:#18304c;font:15px system-ui,sans-serif}button,input,select{font:inherit}button{cursor:pointer;border:0;border-radius:10px;padding:11px 15px;background:#086ac9;color:white}button.alt{background:#e7f1ff;color:#125a9d}button:disabled{opacity:.5}input,select{width:100%;padding:12px;border:1px solid #dbe4ef;border-radius:9px;background:white;margin:5px 0;color:#17324f}label{display:block;color:#526780;font-size:13px;margin-top:10px}header{position:sticky;top:0;z-index:10;background:#064785;color:white;text-align:center;padding:12px 8px;font-weight:700}header small{display:block;color:#d5ecff;font-size:12px;margin-top:3px}main{max-width:650px;margin:auto;padding:14px 14px 90px}.card{background:white;border-radius:14px;padding:17px;margin:12px 0;box-shadow:0 3px 12px #18304c0c}.hero{background:linear-gradient(130deg,#063c83,#097fe2);color:white;padding:22px;border-radius:18px}.hero h1{font-size:31px;margin:10px 0}.banner{background:linear-gradient(115deg,#032e6b,#087ed3);color:white;padding:24px 18px;border-radius:14px;margin:14px 0}.banner h2{margin:4px 0 10px}.muted{color:#718297;font-size:13px}.hero .muted,.banner .muted{color:#d7eaff}.row{display:flex;justify-content:space-between;align-items:center;gap:10px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.quick{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;text-align:center}.quick button{padding:11px 3px;background:#eaf3ff;color:#075cae}.tabs{display:flex;overflow:auto;gap:7px;margin:10px 0}.tabs button{white-space:nowrap;font-size:13px;padding:8px 12px}.quote{padding:13px 0;border-bottom:1px solid #edf1f7}.quote:last-child{border:0}.up{color:#13936c}.down{color:#d24a55}.price{font-size:19px;font-weight:700;color:#165d9f}.avatar{width:46px;height:46px;flex:none;border-radius:50%;background:#e2eeff;color:#086ac9;display:grid;place-items:center;font-weight:bold}.nav{position:fixed;bottom:0;left:0;right:0;display:flex;justify-content:center;background:white;border-top:1px solid #dfe7f0;z-index:12}.nav button{flex:1;max-width:130px;background:white;color:#70839a;font-size:12px;padding:9px 4px;border-radius:0}.nav button.active{color:#006dce;font-weight:700}.nav b{display:block;font-size:21px;margin-bottom:3px}h2{font-size:19px}h3{font-size:16px;margin:0 0 10px}.notice{background:#fff6dc;border:1px solid #efd68c;color:#79550c;border-radius:10px;padding:12px;font-size:13px;margin:12px 0}.full{width:100%;margin-top:10px}dialog{border:0;border-radius:18px;padding:24px;width:min(92vw,460px);color:#18304c}dialog::backdrop{background:#12243d88}.chart{width:100%;height:105px;background:#f3f8ff;border-radius:8px}.mini{width:76px;height:33px}.big{font-size:25px;font-weight:700}.audit{font-size:12px;padding:8px 0;border-bottom:1px solid #edf2f8}.admin{max-width:900px}#msg{position:fixed;bottom:80px;left:50%;transform:translateX(-50%);background:#17324f;color:white;padding:12px 18px;border-radius:10px;z-index:99;display:none;max-width:90vw}a{color:#086ac9}
 .candles{width:100%;height:auto;display:block;background:#f8fbff;border:1px solid #e7eef6;border-radius:10px;margin:8px 0}.ohlc{display:flex;gap:6px;flex-wrap:wrap;justify-content:space-between;font-size:12px;color:#526780;font-variant-numeric:tabular-nums}.khead{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:12px}.khead small{font-size:11px;color:#74889d}.candles rect[fill=transparent]{cursor:crosshair}.market-row{display:flex;align-items:center;gap:10px;min-height:156px}.market-label{flex:1;min-width:0}.market-label .muted{overflow-wrap:anywhere;font-size:11px;margin:5px 0}.market-label button{font-size:12px;padding:7px 9px;margin-top:7px}.market-mini{flex:0 0 58%;min-width:0;height:154px;overflow:hidden}.market-mini .tradingview-widget-copyright{line-height:19px}@media(max-width:360px){.market-mini{flex-basis:59%}.market-row{gap:5px}}.trade-full-chart{height:520px!important;min-height:520px!important;max-height:none!important;width:100%!important;display:block!important}.trade-full-chart .tradingview-widget-container__widget{height:488px!important;min-height:488px!important;width:100%!important}.trade-full-chart iframe{height:488px!important;min-height:488px!important;width:100%!important;display:block!important;border:0}.trade-full-chart .tradingview-widget-copyright{height:32px!important;line-height:32px!important}</style></head><body><header>全球商品 · 模拟训练中心<small>教学模拟盘｜虚拟积分｜无真实交易、充值或提现</small></header><main id="app"></main><div id="msg"></div><dialog id="modal"></dialog><nav class="nav" id="nav"></nav><script>
let S={},page='首页',cat='全部',q='',selected='XAU',qty='1',limit='',mode='market',find='',admin=location.pathname==='/admin',busy=false;
const $=id=>document.getElementById(id),fmt=n=>Number(n).toLocaleString('zh-CN',{maximumFractionDigits:4}),money=n=>Number(n).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2}),esc=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
async function api(path,data){const r=await fetch('/api/'+path,{method:data?'POST':'GET',headers:{'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,cache:'no-store'});const j=await r.json();if(!r.ok)throw Error(j.error||'请求失败');return j}
function toast(t){$('msg').textContent=t;$('msg').style.display='block';setTimeout(()=>$('msg').style.display='none',3500)}
async function act(path,data){if(busy)return;busy=true;try{await api(path,data);await refresh();toast('模拟操作成功')}catch(e){toast(e.message)}finally{busy=false}}
async function refresh(){if(admin){try{S=await api('admin');renderAdmin()}catch(e){renderLogin()}}else{S=await api('state');render()}}
function go(p){page=p;cat='全部';q='';quotePage=0;render();window.scrollTo(0,0)}
function chart(g,cls='mini'){let a=g.history.length>1?g.history:[g.price,g.price],lo=Math.min(...a),hi=Math.max(...a),d=a.map((v,i)=>(i/(a.length-1)*100)+','+(29-(hi===lo?15:(v-lo)/(hi-lo)*26))).join(' ');return '<svg class="'+cls+'" viewBox="0 0 100 32" preserveAspectRatio="none"><polyline points="'+d+'" fill="none" stroke="#128ac9" stroke-width="1.8" vector-effect="non-scaling-stroke"/></svg>'}

let kPeriod=300;
function candleData(g,sec){
 const buckets=new Map();
 for(const t of (g.ticks||[])){const key=Math.floor(t[0]/sec)*sec,p=Number(t[1]);if(!Number.isFinite(p))continue;let b=buckets.get(key);if(!b){b={t:key,o:p,h:p,l:p,c:p};buckets.set(key,b)}else{b.h=Math.max(b.h,p);b.l=Math.min(b.l,p);b.c=p}}
 return [...buckets.values()].sort((a,b)=>a.t-b.t).slice(-60)
}
function candleTime(t){const d=new Date(t*1000);return kPeriod>=3600?((d.getMonth()+1)+'/'+d.getDate()+(kPeriod===3600?' '+String(d.getHours()).padStart(2,'0')+':00':'')):(String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'))}
function candleInfo(b){return '<span>开 '+fmt(b.o)+'</span><span>高 '+fmt(b.h)+'</span><span>低 '+fmt(b.l)+'</span><span>收 '+fmt(b.c)+'</span>'}
function candleChart(g){
 const a=candleData(g,kPeriod);if(!a.length)return '<p>暂无模拟报价</p>';
 let lo=Math.min(...a.map(b=>b.l)),hi=Math.max(...a.map(b=>b.h)),pad=Math.max((hi-lo)*.12,g.price*.0006);lo-=pad;hi+=pad;
 const W=600,H=274,L=12,R=84,T=14,B=36,pw=W-L-R,ph=H-T-B,dx=pw/a.length,y=p=>T+(hi-p)/(hi-lo)*ph;
 let svg='<svg viewBox="0 0 '+W+' '+H+'" class="candles" role="img" aria-label="教学模拟蜡烛K线">';
 for(let i=0;i<5;i++){let p=hi-(hi-lo)*i/4,yy=y(p);svg+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'" stroke="#e3ebf4"/><text x="'+(W-R+6)+'" y="'+(yy+4)+'" fill="#687d92" font-size="12">'+fmt(p)+'</text>'}
 a.forEach((b,i)=>{let x=L+dx*(i+.5),color=b.c>=b.o?'#15976d':'#d84e61',w=Math.max(2,Math.min(13,dx*.62)),top=Math.min(y(b.o),y(b.c)),height=Math.max(1.7,Math.abs(y(b.o)-y(b.c)));svg+='<g><title>'+candleTime(b.t)+' 开 '+fmt(b.o)+' 高 '+fmt(b.h)+' 低 '+fmt(b.l)+' 收 '+fmt(b.c)+'</title><line x1="'+x+'" x2="'+x+'" y1="'+y(b.h)+'" y2="'+y(b.l)+'" stroke="'+color+'" stroke-width="1.3"/><rect x="'+(x-w/2)+'" y="'+top+'" width="'+w+'" height="'+height+'" fill="'+color+'"/><rect x="'+(x-dx/2)+'" y="'+T+'" width="'+dx+'" height="'+ph+'" fill="transparent" onclick="pickCandle('+i+')" onmousemove="pickCandle('+i+')"/></g>'});
 let last=a[a.length-1],yy=y(last.c);svg+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'" stroke="#176ac5" stroke-dasharray="4 4" opacity=".7"/>';
 const labels=[...new Set([0,Math.floor((a.length-1)/2),a.length-1])];labels.forEach((i,j)=>{svg+='<text x="'+(L+dx*(i+.5))+'" y="'+(H-10)+'" font-size="11" fill="#687d92" text-anchor="'+(labels.length===1?'middle':j===0?'start':j===labels.length-1?'end':'middle')+'">'+candleTime(a[i].t)+'</text>'});svg+='</svg>';
 return '<div class="khead"><b>模拟K线</b><small>预置教学历史 + 公开模拟报价</small></div><div class="tabs">'+[[60,'1分'],[300,'5分'],[900,'15分'],[3600,'1小时'],[86400,'日线']].map(([s,label])=>'<button class="'+(kPeriod===s?'':'alt')+'" onclick="kPeriod='+s+';render()">'+label+'</button>').join('')+'</div><div class="ohlc" id="ohlc">'+candleInfo(last)+'</div>'+svg+'<div class="muted">模拟数据，非交易所实时行情 · 时间为设备本地时区</div>'
}
function pickCandle(i){const g=S.goods.find(g=>g.code===selected),b=g&&candleData(g,kPeriod)[i];if(b&&$('ohlc'))$('ohlc').innerHTML=candleInfo(b)}


const marketSymbols={XAU:'OANDA:XAUUSD',XAG:'OANDA:XAGUSD',XPT:'OANDA:XPTUSD',WTI:'OANDA:WTICOUSD',BRENT:'OANDA:BCOUSD',NG:'OANDA:NATGASUSD',CU:'OANDA:XCUUSD',AL:'CAPITALCOM:ALUMINUM',NI:'CAPITALCOM:NICKEL',SOY:'OANDA:SOYBNUSD',CORN:'OANDA:CORNUSD',WHEAT:'OANDA:WHEATUSD'};
const exchangeSymbols={XAU:'COMEX:GC1!',XAG:'COMEX:SI1!',XPT:'NYMEX:PL1!',WTI:'NYMEX:CL1!',BRENT:'ICEEUR:BRN1!',NG:'NYMEX:NG1!',CU:'COMEX:HG1!',AL:'LME:AH1!',NI:'LME:NI1!',SOY:'CBOT:ZS1!',CORN:'CBOT:ZC1!',WHEAT:'CBOT:ZW1!'};
function externalChart(g){
 const symbol=marketSymbols[g.code],url='https://www.tradingview.com/symbols/'+encodeURIComponent(symbol.replace(':','-'))+'/';
 return '<div class="khead"><b>外部参考行情 · 现货/差价合约</b><small>TradingView</small></div><p class="muted">'+symbol+' · 来源为报价商参考行情，并非交易所期货原始报价；可能延迟，不受后台控制。</p><div id="external-chart" data-symbol="'+symbol+'" style="height:520px;min-height:520px;width:100%;background:#f7faff;border-radius:10px;overflow:hidden"></div><p class="muted">如该交易所限制嵌入或图表未加载，<a target="_blank" rel="noopener noreferrer" href="'+url+'">在 TradingView 查看参考报价</a>。不使用模拟图冒充外部行情。 <a target="_blank" rel="noopener noreferrer" href="https://www.tradingview.com/symbols/'+encodeURIComponent(exchangeSymbols[g.code].replace(':','-'))+'/">查看原交易所期货</a>。</p>'
}
function mountExternalChart(){
 const host=$('external-chart');if(!host||host.children.length)return;
 host.className='tradingview-widget-container trade-full-chart';
 const widget=document.createElement('div');widget.className='tradingview-widget-container__widget';widget.style.cssText='height:488px;min-height:488px;width:100%;display:block';host.appendChild(widget);
 const foot=document.createElement('div');foot.className='tradingview-widget-copyright';foot.style.cssText='height:32px;font-size:12px;text-align:center';const link=document.createElement('a');link.href='https://www.tradingview.com/symbols/'+encodeURIComponent(host.dataset.symbol.replace(':','-'))+'/';link.target='_blank';link.rel='noopener noreferrer nofollow';link.textContent=host.dataset.symbol+' 行情由 TradingView 提供';foot.appendChild(link);host.appendChild(foot);
 const script=document.createElement('script');script.type='text/javascript';script.src='https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js';script.async=true;script.textContent=JSON.stringify({autosize:false,width:'100%',height:488,symbol:host.dataset.symbol,interval:'15',timezone:'Asia/Shanghai',theme:'light',style:'1',locale:'zh_CN',allow_symbol_change:false,hide_side_toolbar:true,hide_top_toolbar:false,hide_legend:false,hide_volume:true,save_image:false,withdateranges:true,details:false,calendar:false,hotlist:false,studies:[],compareSymbols:[],watchlist:[],backgroundColor:'#ffffff',gridColor:'rgba(46,46,46,0.06)'});script.onerror=()=>{widget.textContent='外部行情加载失败，请使用下方原始行情链接。'};host.appendChild(script)
}

function tabs(){return '<div class="tabs">'+['全部','贵金属','能源','工业金属','农产品'].map(c=>'<button class="'+(cat===c?'':'alt')+'" onclick="cat=\''+c+'\';quotePage=0;render()">'+c+'</button>').join('')+'</div>'}

function marketMini(g){return '<div class="market-mini" data-mini-symbol="'+marketSymbols[g.code]+'" data-mini-code="'+g.code+'"><div class="muted">参考行情加载中</div></div>'}
let miniObserver=null,miniQueue=[],miniTimer=null,miniGeneration=0,quotePage=0,searchTimer=null;
function stopMinis(){if(miniObserver)miniObserver.disconnect();miniObserver=null;miniQueue=[];clearTimeout(miniTimer);miniTimer=null;miniGeneration++}
function scheduleMini(host){if(host.dataset.mounted||miniQueue.includes(host))return;miniQueue.push(host);if(!miniTimer)runMiniQueue()}
function runMiniQueue(){miniTimer=null;const host=miniQueue.shift();if(!host)return;if(host.isConnected&&!host.dataset.mounted)loadMini(host);if(miniQueue.length)miniTimer=setTimeout(runMiniQueue,350)}
function mountMarketMinis(){
 stopMinis();const hosts=[...document.querySelectorAll('[data-mini-symbol]:not([data-mounted])')];
 if('IntersectionObserver' in window){miniObserver=new IntersectionObserver(entries=>{entries.forEach(e=>{if(e.isIntersecting){miniObserver.unobserve(e.target);scheduleMini(e.target)}})},{rootMargin:'100px 0px'});hosts.forEach(h=>miniObserver.observe(h))}else hosts.forEach(scheduleMini)
}
function loadMini(host){
  host.dataset.mounted='1';host.innerHTML='';host.classList.add('tradingview-widget-container');
  const widget=document.createElement('div');widget.className='tradingview-widget-container__widget';widget.style.cssText='height:calc(100% - 19px);width:100%';host.appendChild(widget);
  const foot=document.createElement('div');foot.className='tradingview-widget-copyright';foot.style.cssText='font-size:10px;text-align:center;height:19px';const link=document.createElement('a');link.href='https://www.tradingview.com/symbols/'+encodeURIComponent(host.dataset.miniSymbol.replace(':','-'))+'/';link.target='_blank';link.rel='noopener noreferrer nofollow';link.textContent='TradingView · '+host.dataset.miniCode;foot.appendChild(link);host.appendChild(foot);
  const script=document.createElement('script');script.src='https://s3.tradingview.com/external-embedding/embed-widget-mini-symbol-overview.js';script.type='text/javascript';script.async=true;script.textContent=JSON.stringify({symbol:host.dataset.miniSymbol,width:'100%',height:'100%',locale:'zh_CN',dateRange:'1D',colorTheme:'light',isTransparent:true,autosize:true,largeChartUrl:''});script.onerror=()=>{widget.textContent='行情暂不可用'};host.appendChild(script)
}
function filterQuotes(){const el=$('quotes');if(el){el.innerHTML=quotes();mountMarketMinis()}}
function searchQuotes(value){q=value;quotePage=0;clearTimeout(searchTimer);searchTimer=setTimeout(filterQuotes,250)}
function changeQuotePage(delta){quotePage=Math.max(0,quotePage+delta);filterQuotes()}

function quotes(max=99){const rows=S.goods.filter(g=>(cat==='全部'||g.category===cat)&&(g.name+g.code).toLowerCase().includes(q.toLowerCase()));const size=max===99?4:max;const p=max===99?Math.min(quotePage,Math.max(0,Math.ceil(rows.length/size)-1)):0;const list=rows.slice(p*size,p*size+size).map(g=>'<div class="quote market-row"><div class="market-label"><b>'+g.name+'</b><div class="muted">'+marketSymbols[g.code]+'</div><button class="alt" onclick="selected=\''+g.code+'\';go(\'交易\')">查看K线 ›</button></div>'+marketMini(g)+'</div>').join('')||'<p class="muted">没有符合条件的商品</p>';return list+(max===99&&rows.length>size?'<div class="row" style="padding-top:10px"><button class="alt" '+(p===0?'disabled':'')+' onclick="changeQuotePage(-1)">上一页</button><span class="muted">'+(p+1)+' / '+Math.ceil(rows.length/size)+'</span><button class="alt" '+((p+1)*size>=rows.length?'disabled':'')+' onclick="changeQuotePage(1)">下一页</button></div>':'')}
function trainerList(){return S.trainers.filter(t=>(t.name+t.description).includes(find)).map(t=>'<div class="card"><div class="row"><div class="avatar">练</div><div style="flex:1"><b>'+t.name+'</b><div class="muted">虚构教学角色 · '+t.description+'</div></div><button onclick="follow(\''+t.id+'\')">一键跟投</button></div><p class="muted">按当前公开模拟报价练习买入，不承诺收益。</p></div>').join('')||'<p>无符合条件的练习员</p>'}
function render(){stopMinis();const a=$('app');$('nav').innerHTML=['首页','行情','交易','持仓','我的'].map((p,i)=>'<button class="'+(page===p?'active':'')+'" onclick="go(\''+p+'\')"><b>'+['⌂','▥','⇄','▣','◎'][i]+'</b>'+p+'</button>').join('');
let h='';if(page==='首页'){h='<div class="hero"><div>总资产（虚拟积分）</div><h1>'+money(S.assets)+'</h1><div class="row"><span>可用 '+money(S.balance)+'</span><button class="alt" onclick="go(\'持仓\')">资产分析 ›</button></div></div><div class="card">◉ 公告：全部报价为教学模拟数据，非真实行情</div><div class="card quick"><button onclick="reset()">重置练习</button><button onclick="go(\'行情\')">商品行情</button><button onclick="go(\'持仓\')">订单</button><button onclick="go(\'我的\')">帮助</button></div><div class="banner"><h2>洞察趋势 · 模拟实战</h2><div>黄金 / 能源 / 金属 / 农产品</div><p class="muted">学习交易逻辑，体验盈亏变化</p></div><div class="card"><h3>大宗商品 · 外部行情</h3><p class="muted">TradingView 报价商参考走势（现货/CFD），非期货原始报价，可能延迟</p>'+tabs()+quotes(4)+'</div><div class="banner"><h2>交易员模拟跟投</h2><p>搜索教学策略，练习跟投</p><button class="alt" onclick="go(\'跟投\')">一键跟投 ›</button></div><h2>练习策略</h2>'+trainerList()}
else if(page==='行情'){h='<div class="banner"><h2>大宗商品行情</h2><p>外部报价商参考行情（现货/CFD），可能延迟；点击查看完整蜡烛K线。</p></div><input placeholder="搜索商品 / 代码" value="'+esc(q)+'" oninput="searchQuotes(this.value)">'+tabs()+'<div class="card" id="quotes">'+quotes()+'</div>'}
else if(page==='交易'){let g=S.goods.find(g=>g.code===selected)||S.goods[0];h='<h2>模拟商品交易</h2><label>选择商品</label><select onchange="selected=this.value;limit=\'\';render()">'+S.goods.map(g=>'<option value="'+g.code+'" '+(g.code===selected?'selected':'')+'>'+g.name+' '+g.code+'</option>').join('')+'</select><div class="card"><div class="row"><h2>'+g.name+'</h2></div>'+externalChart(g)+'</div><div class="card"><h3>独立模拟成交报价（虚拟积分）</h3><p class="muted">教学价格由后台设定，与上方外部市场价格、单位及成交结果无关。</p><div class="grid"><div>模拟买入 <b id="sim-buy">'+fmt(g.buy)+'</b></div><div>模拟卖出 <b id="sim-sell">'+fmt(g.sell)+'</b></div></div></div><div class="card"><h3>练习买入</h3><label>委托类型</label><select onchange="mode=this.value;render()"><option value="market" '+(mode==='market'?'selected':'')+'>市价</option><option value="limit" '+(mode==='limit'?'selected':'')+'>限价（可自定义）</option></select>'+(mode==='limit'?'<label>最高可接受买入价</label><input id="limit" type="number" min="0" step="any" value="'+esc(limit||g.buy)+'" oninput="limit=this.value">':'')+'<label>数量（'+g.unit+'）</label><input id="qty" type="number" min="0" step="any" value="'+esc(qty)+'" oninput="qty=this.value"><p class="muted">可用余额 '+money(S.balance)+' 积分；限价低于当前报价时不成交。</p><button class="full" onclick="buy()">模拟买入</button><button class="alt full" onclick="go(\'持仓\')">卖出已有持仓</button></div><div class="notice">无杠杆、无现金价值。管理员的练习报价变动将公开显示。</div>'}
else if(page==='跟投'){h='<h2>搜索教学交易员</h2><input placeholder="输入练习员名称" value="'+esc(find)+'" oninput="find=this.value;document.getElementById(\'trainers\').innerHTML=trainerList()"><div id="trainers">'+trainerList()+'</div>'}
else if(page==='持仓'){h='<div class="hero"><div>模拟资产</div><h1>'+money(S.assets)+'</h1><div>可用积分 '+money(S.balance)+'</div></div><h2>当前持仓</h2>'+ (S.positions.map(p=>'<div class="card"><div class="row"><b>'+S.goods.find(g=>g.code===p.code).name+'</b><b class="'+(p.pnl>=0?'up':'down')+'">'+money(p.pnl)+'</b></div><p>买入 '+fmt(p.price)+' · 数量 '+fmt(p.qty)+'</p><p class="muted">当前卖价 '+fmt(p.now)+' · '+esc(p.source)+'</p><button class="full" onclick="closePos(\''+p.id+'\')">模拟卖出 / 平仓</button></div>').join('')||'<div class="card muted">暂无持仓</div>')+'<h2>成交记录</h2><div class="card">'+(S.orders.map(o=>'<div class="audit"><b>'+esc(o.side)+' '+esc(o.code)+'</b> · '+fmt(o.qty)+' × '+fmt(o.price)+' 积分<br><span class="muted">'+esc(o.time)+' '+esc(o.source)+'</span></div>').join('')||'暂无成交')+'</div>'}
else{h='<div class="card"><h2>我的练习账户</h2><p>匿名训练账户 · 初始 100,000 虚拟积分</p><button onclick="reset()">重置练习账户</button><p class="muted">模拟积分不可兑换、转账或提现。</p></div><div class="card"><h3>公开模拟报价记录</h3>'+(S.audit.map(x=>'<div class="audit">'+esc(x.message)+'<br><span class="muted">'+esc(x.time)+'</span></div>').join('')||'尚无报价变更')+'</div><div class="card"><h3>训练说明</h3><p>练习行情、买入、卖出、跟投及盈亏计算。所有订单均为模拟成交，无外部交易接口。</p><a href="/admin">教学管理后台</a></div>'}a.innerHTML=h;if(page==='交易')mountExternalChart();if(page==='首页'||page==='行情')mountMarketMinis()}
function buy(){act('buy',{code:selected,qty:qty,limit:mode==='limit'?$('limit').value:null})}
function closePos(id){if(confirm('按当前公开模拟卖价卖出此持仓？'))act('sell',{id})}
function reset(){if(confirm('清空本练习账户的全部持仓和订单，并恢复初始虚拟积分？'))act('reset',{})}
function follow(id){let t=S.trainers.find(x=>x.id===id),g=S.goods.find(x=>x.code===t.code);$('modal').innerHTML='<h2>模拟跟投</h2><p>'+t.name+' · '+g.name+'</p><p>公开模拟买价：'+fmt(g.buy)+' 积分/'+g.unit+'</p><label>投入虚拟积分</label><input id="amount" type="number" min="1" value="1000"><p class="muted">买入后实际盈亏随模拟报价变化，不存在固定收益。</p><button class="full" id="confirmFollow">确认模拟跟投</button><button class="alt full" onclick="$(\'modal\').close()">取消</button>';$('modal').showModal();$('confirmFollow').onclick=async()=>{if(busy)return;busy=true;try{await api('follow',{id,amount:$('amount').value});$('modal').innerHTML='<h2 style="text-align:center">✓ 模拟跟投成功</h2><p>已生成模拟成交订单。</p><button class="full" onclick="$(\'modal\').close();go(\'持仓\')">查看跟投详情</button><button class="alt full" onclick="$(\'modal\').close();go(\'首页\')">返回首页</button>';S=await api('state');render()}catch(e){toast(e.message)}finally{busy=false}}}
function renderLogin(){$('nav').style.display='none';$('app').innerHTML='<div class="card"><h2>教学管理后台</h2><p class="muted">仅授权教师可修改全体公开练习报价。</p><label>管理员口令</label><input id="password" type="password" autocomplete="current-password"><button class="full" onclick="login()">登录</button><p><a href="/">返回模拟前台</a></p></div>'}
async function login(){try{await api('login',{password:$('password').value});await refresh()}catch(e){toast(e.message)}}
function renderAdmin(){$('nav').style.display='none';$('app').className='admin';$('app').innerHTML='<div class="row"><h2>教学管理后台</h2><a href="/">返回前台</a></div><div class="notice">所有修改仅影响公开模拟行情，记录可由所有练习者查看。禁止真实入金及单独修改用户盈亏。</div><div class="grid"><div class="card">匿名练习账户<div class="big">'+S.accounts+'</div></div><div class="card">模拟成交数量<div class="big">'+S.orderCount+'</div></div></div><div class="card"><h3>商品报价设置</h3><label>商品</label><select id="adcode" onchange="adminFields()">'+S.goods.map(g=>'<option value="'+g.code+'">'+g.name+'</option>').join('')+'</select><label>显示价格</label><input id="adprice" type="number" step="any"><label>买入价</label><input id="adbuy" type="number" step="any"><label>卖出价</label><input id="adsell" type="number" step="any"><label>教学场景说明（公开）</label><input id="reason" maxlength="100" placeholder="例如：能源供应变化练习"><button class="full" onclick="saveQuote()">发布模拟报价</button></div><div class="card"><h3>教学交易员</h3>'+S.trainers.map(t=>'<p>'+esc(t.name)+' · '+esc(t.description)+'</p>').join('')+'<p class="muted">固定虚构策略，不显示编造的历史业绩。</p></div><div class="card"><h3>报价变更审计记录</h3>'+S.audit.map(x=>'<div class="audit">'+esc(x.message)+'<br>'+esc(x.time)+'</div>').join('')+'</div><button class="alt" onclick="act(\'logout\',{})">退出后台</button>';adminFields()}
function adminFields(){let g=S.goods.find(g=>g.code===$('adcode').value);$('adprice').value=g.price;$('adbuy').value=g.buy;$('adsell').value=g.sell}
function saveQuote(){act('quote',{code:$('adcode').value,price:$('adprice').value,buy:$('adbuy').value,sell:$('adsell').value,reason:$('reason').value})}
refresh().catch(e=>toast(e.message));setInterval(async()=>{if(!admin&&!busy&&!document.hidden){try{const next=await api('state');if(JSON.stringify(next.goods)!==JSON.stringify(S.goods)){S=next;if(!$('modal').open){if(page==='交易'){const g=S.goods.find(g=>g.code===selected);if(g&&$('sim-buy')&&$('sim-sell')){$('sim-buy').textContent=fmt(g.buy);$('sim-sell').textContent=fmt(g.sell)}}else if(page==='持仓'||page==='我的')render()}}}catch(e){}}},10000)
</script></body></html>"""
class Handler(BaseHTTPRequestHandler):
 def send_json(self,obj,status=200,cookie=None):
  data=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
  if cookie:self.send_header('Set-Cookie',cookie)
  self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def cookies(self):
  c=SimpleCookie()
  try:c.load(self.headers.get('Cookie',''))
  except:pass
  return {k:v.value for k,v in c.items()}
 def session(self):
  sid=self.cookies().get('practice')
  if sid in sessions:return sessions[sid],None
  if len(sessions)>=1000:raise ValueError('训练账户容量已满')
  sid=secrets.token_urlsafe(24);sessions[sid]=new_account()
  return sessions[sid],'practice='+sid+'; Path=/; HttpOnly; SameSite=Strict; Secure'
 def authorized(self):
  token=self.cookies().get('teacher','')
  return admins.get(token,0)>time.time()
 def do_GET(self):
  path=urlparse(self.path).path
  with lock:
   if path=='/api/state':
    try:a,c=self.session();return self.send_json(state(a),cookie=c)
    except ValueError as e:return self.send_json({'error':str(e)},400)
   if path=='/api/admin':
    if not self.authorized():return self.send_json({'error':'请登录'},401)
    return self.send_json(dict(goods=list(goods.values()),trainers=trainers,accounts=len(sessions),members=[dict(uid=a['uid'],cap=a['cap']) for a in sessions.values()],orderCount=sum(len(a['orders']) for a in sessions.values()),audit=audit))
  if path not in ('/','/admin'):return self.send_json({'error':'Not found'},404)
  data=HTML.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def do_POST(self):
  path=urlparse(self.path).path
  try:
   if 'application/json' not in self.headers.get('Content-Type',''):return self.send_json({'error':'JSON required'},415)
   length=int(self.headers.get('Content-Length','0'))
   if length>10000 or length<0:return self.send_json({'error':'请求过大'},413)
   d=json.loads(self.rfile.read(length));assert isinstance(d,dict)
   with lock:
    if path=='/api/login':
     ip=self.client_address[0];now=time.time();times=[t for t in attempts.get(ip,[]) if now-t<300];attempts[ip]=times
     if len(times)>=8:return self.send_json({'error':'登录尝试过多'},429)
     pw=os.environ.get('TEACHER_PASSWORD','')
     if not pw or not hmac.compare_digest(str(d.get('password','')).encode(),pw.encode()):times.append(now);return self.send_json({'error':'口令错误'},401)
     token=secrets.token_urlsafe(32);admins[token]=now+28800
     return self.send_json({'ok':True},cookie='teacher='+token+'; Path=/; HttpOnly; SameSite=Strict; Secure')
    if path=='/api/logout':
     admins.pop(self.cookies().get('teacher',''),None);return self.send_json({'ok':True},cookie='teacher=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict; Secure')
    if path=='/api/quote':
     if not self.authorized():return self.send_json({'error':'需要教师权限'},403)
     g=goods[d['code']];p,b,s=[num(d[k]) for k in ('price','buy','sell')];reason=str(d.get('reason','')).strip()[:100]
     if not reason or not s<=p<=b:raise ValueError('请填写场景说明，且卖出价 ≤ 显示价 ≤ 买入价')
     old=g['price'];g.update(price=p,buy=b,sell=s);g['history']=(g['history']+[p])[-50:];g['ticks']=(g['ticks']+[[int(time.time()),p]])[-600:];log(g['name']+'：'+str(old)+' → '+str(p)+'；买 '+str(b)+' / 卖 '+str(s)+'；'+reason)
     return self.send_json({'ok':True})
    if path=='/api/cap':
     if not self.authorized():return self.send_json({'error':'需要教师权限'},403)
     member=next((v for v in sessions.values() if v['uid']==d.get('uid')),None)
     cap=d.get('cap')
     if member is None or type(cap) is not int or not 1<=cap<=9:raise ValueError('请选择有效练习账号与1至9成仓上限')
     member['cap']=cap
     return self.send_json({'ok':True})
    if path not in ('/api/buy','/api/sell','/api/follow','/api/reset','/api/practice-funds','/api/practice-settings','/api/practice-exit'):return self.send_json({'error':'Not found'},404)
    a,c=self.session()
    if path=='/api/reset':
     uid,cap=a['uid'],a['cap'];a.clear();a.update(new_account(uid,cap));return self.send_json({'ok':True},cookie=c)
    if path=='/api/practice-exit':
     return self.send_json({'ok':True},cookie='practice=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict; Secure')
    if path=='/api/practice-settings':
     key=d.get('key');value=d.get('value')
     if key not in ('identity','email','phone','login','funds','address') or value!='已完成演练':raise ValueError('仅允许教学演练状态')
     a['settings'][key]=value;return self.send_json({'ok':True},cookie=c)
    if path=='/api/practice-funds':
     amount=round(num(d.get('amount')),2)
     if not 100<=amount<=100000:raise ValueError('每次练习积分范围为100至100000')
     method=d.get('method');direction=d.get('direction')
     if method not in ('第三方流程演练','数字资产流程演练','线下流程演练','线上流程演练'):raise ValueError('无效的演练方式')
     if direction=='in':
      if a['balance']+amount>1000000:raise ValueError('练习积分余额上限100万')
      a['balance']+=amount;flow(a,'模拟入金 · '+method,amount)
     elif direction=='out':
      if amount>a['balance']:raise ValueError('可用模拟积分不足')
      a['balance']-=amount;flow(a,'模拟出金 · '+method,-amount)
     else:raise ValueError('无效方向')
     return self.send_json({'ok':True},cookie=c)
    if path=='/api/sell':
     p=next((p for p in a['positions'] if p['id']==d.get('id')),None)
     if not p:raise ValueError('持仓不存在')
     price=goods[p['code']]['sell'];a['balance']+=price*p['qty'];a['positions'].remove(p);order=dict(p,price=price,side='卖出',time=stamp(),realized=round((price-p['price'])*p['qty'],2));flow(a,'模拟卖出',price*p['qty'])
    else:
     if len(a['positions'])>=100:raise ValueError('持仓数量已达练习上限')
     source='自主练习';is_follow=False
     if path=='/api/follow':
      t=next(t for t in trainers if t['id']==d['id']);g=goods[t['code']]
      amount=round(num(d['amount']),2);level=d.get('level')
      if type(level) is not int or not 1<=level<=a['cap']:raise ValueError('超出账号模拟仓位权限')
      if str(d.get('code',''))!='000000':raise ValueError('请输入页面公开演练码000000')
      if amount>follow_amount(a,level)+1e-8:raise ValueError('超出当前可跟投积分')
      qty=amount/g['buy'];source=t['name'];is_follow=True
     else:
      g=goods[d['code']];qty=num(d['qty'])
      if d.get('limit') is not None and num(d['limit'])<g['buy']:raise ValueError('限价低于当前买价，本次未成交')
     price=g['buy'];cost=price*qty
     if cost>a['balance']+1e-8 or cost<0.01:raise ValueError('虚拟积分不足或订单金额太小')
     a['balance']-=cost;p=dict(id=secrets.token_hex(8),code=g['code'],price=price,qty=qty,source=source,time=stamp(),follow=is_follow);a['positions'].append(p);order=dict(p,side='买入');flow(a,'模拟跟投' if is_follow else '模拟买入',-cost)
    a['orders'].insert(0,order);del a['orders'][200:]
    return self.send_json({'ok':True},cookie=c)
  except (ValueError,KeyError,TypeError,AssertionError,StopIteration,OverflowError) as e:return self.send_json({'error':str(e) if isinstance(e,ValueError) else '参数无效'},400)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
