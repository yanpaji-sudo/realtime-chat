import os,json,secrets,threading,hmac,time,math
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from urllib.parse import urlparse
from datetime import datetime,timezone
lock=threading.RLock()
def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
rows=[('XAU','黄金','贵金属',648.4,'克'),('XAG','白银','贵金属',8.6,'克'),('XPT','铂金','贵金属',310,'克'),('WTI','WTI原油','能源',68.5,'桶'),('BRENT','布伦特原油','能源',72.8,'桶'),('NG','天然气','能源',3.6,'单位'),('CU','铜','工业金属',9.4,'千克'),('AL','铝','工业金属',2.6,'千克'),('NI','镍','工业金属',15.8,'千克'),('SOY','大豆','农产品',4.8,'千克'),('CORN','玉米','农产品',2.4,'千克'),('WHEAT','小麦','农产品',2.9,'千克')]
goods={a:dict(code=a,name=b,category=c,price=d,buy=round(d*1.001,4),sell=round(d*.999,4),base=d,unit=e,history=[d]) for a,b,c,d,e in rows}
trainers=[dict(id='T01',name='黄金练习员 A',code='XAU',description='黄金现货买入练习'),dict(id='T02',name='能源练习员 B',code='WTI',description='原油买入练习'),dict(id='T03',name='金属练习员 C',code='CU',description='铜买入练习'),dict(id='T04',name='农产练习员 D',code='SOY',description='大豆买入练习')]
sessions={};admins={};audit=[];attempts={}
def new_account():return dict(balance=100000,positions=[],orders=[])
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
 return dict(balance=round(a['balance'],2),assets=round(a['balance']+sum(p['now']*p['qty'] for p in positions),2),positions=positions,orders=a['orders'][:100],goods=list(goods.values()),trainers=trainers,audit=audit[:10])
HTML=r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>商品模拟训练中心</title><style>
*{box-sizing:border-box}body{margin:0;background:#edf2f8;color:#18304c;font:15px system-ui,sans-serif}button,input,select{font:inherit}button{cursor:pointer;border:0;border-radius:10px;padding:11px 15px;background:#086ac9;color:white}button.alt{background:#e7f1ff;color:#125a9d}button:disabled{opacity:.5}input,select{width:100%;padding:12px;border:1px solid #dbe4ef;border-radius:9px;background:white;margin:5px 0;color:#17324f}label{display:block;color:#526780;font-size:13px;margin-top:10px}header{position:sticky;top:0;z-index:10;background:#064785;color:white;text-align:center;padding:12px 8px;font-weight:700}header small{display:block;color:#d5ecff;font-size:12px;margin-top:3px}main{max-width:650px;margin:auto;padding:14px 14px 90px}.card{background:white;border-radius:14px;padding:17px;margin:12px 0;box-shadow:0 3px 12px #18304c0c}.hero{background:linear-gradient(130deg,#063c83,#097fe2);color:white;padding:22px;border-radius:18px}.hero h1{font-size:31px;margin:10px 0}.banner{background:linear-gradient(115deg,#032e6b,#087ed3);color:white;padding:24px 18px;border-radius:14px;margin:14px 0}.banner h2{margin:4px 0 10px}.muted{color:#718297;font-size:13px}.hero .muted,.banner .muted{color:#d7eaff}.row{display:flex;justify-content:space-between;align-items:center;gap:10px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.quick{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;text-align:center}.quick button{padding:11px 3px;background:#eaf3ff;color:#075cae}.tabs{display:flex;overflow:auto;gap:7px;margin:10px 0}.tabs button{white-space:nowrap;font-size:13px;padding:8px 12px}.quote{padding:13px 0;border-bottom:1px solid #edf1f7}.quote:last-child{border:0}.up{color:#13936c}.down{color:#d24a55}.price{font-size:19px;font-weight:700;color:#165d9f}.avatar{width:46px;height:46px;flex:none;border-radius:50%;background:#e2eeff;color:#086ac9;display:grid;place-items:center;font-weight:bold}.nav{position:fixed;bottom:0;left:0;right:0;display:flex;justify-content:center;background:white;border-top:1px solid #dfe7f0;z-index:12}.nav button{flex:1;max-width:130px;background:white;color:#70839a;font-size:12px;padding:9px 4px;border-radius:0}.nav button.active{color:#006dce;font-weight:700}.nav b{display:block;font-size:21px;margin-bottom:3px}h2{font-size:19px}h3{font-size:16px;margin:0 0 10px}.notice{background:#fff6dc;border:1px solid #efd68c;color:#79550c;border-radius:10px;padding:12px;font-size:13px;margin:12px 0}.full{width:100%;margin-top:10px}dialog{border:0;border-radius:18px;padding:24px;width:min(92vw,460px);color:#18304c}dialog::backdrop{background:#12243d88}.chart{width:100%;height:105px;background:#f3f8ff;border-radius:8px}.mini{width:76px;height:33px}.big{font-size:25px;font-weight:700}.audit{font-size:12px;padding:8px 0;border-bottom:1px solid #edf2f8}.admin{max-width:900px}#msg{position:fixed;bottom:80px;left:50%;transform:translateX(-50%);background:#17324f;color:white;padding:12px 18px;border-radius:10px;z-index:99;display:none;max-width:90vw}a{color:#086ac9}
</style></head><body><header>全球商品 · 模拟训练中心<small>教学模拟盘｜虚拟积分｜无真实交易、充值或提现</small></header><main id="app"></main><div id="msg"></div><dialog id="modal"></dialog><nav class="nav" id="nav"></nav><script>
let S={},page='首页',cat='全部',q='',selected='XAU',qty='1',limit='',mode='market',find='',admin=location.pathname==='/admin',busy=false;
const $=id=>document.getElementById(id),fmt=n=>Number(n).toLocaleString('zh-CN',{maximumFractionDigits:4}),money=n=>Number(n).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2}),esc=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
async function api(path,data){const r=await fetch('/api/'+path,{method:data?'POST':'GET',headers:{'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,cache:'no-store'});const j=await r.json();if(!r.ok)throw Error(j.error||'请求失败');return j}
function toast(t){$('msg').textContent=t;$('msg').style.display='block';setTimeout(()=>$('msg').style.display='none',3500)}
async function act(path,data){if(busy)return;busy=true;try{await api(path,data);await refresh();toast('模拟操作成功')}catch(e){toast(e.message)}finally{busy=false}}
async function refresh(){if(admin){try{S=await api('admin');renderAdmin()}catch(e){renderLogin()}}else{S=await api('state');render()}}
function go(p){page=p;cat='全部';q='';render();window.scrollTo(0,0)}
function chart(g,cls='mini'){let a=g.history.length>1?g.history:[g.price,g.price],lo=Math.min(...a),hi=Math.max(...a),d=a.map((v,i)=>(i/(a.length-1)*100)+','+(29-(hi===lo?15:(v-lo)/(hi-lo)*26))).join(' ');return '<svg class="'+cls+'" viewBox="0 0 100 32" preserveAspectRatio="none"><polyline points="'+d+'" fill="none" stroke="#128ac9" stroke-width="1.8" vector-effect="non-scaling-stroke"/></svg>'}
function tabs(){return '<div class="tabs">'+['全部','贵金属','能源','工业金属','农产品'].map(c=>'<button class="'+(cat===c?'':'alt')+'" onclick="cat=\''+c+'\';render()">'+c+'</button>').join('')+'</div>'}
function quotes(max=99){return S.goods.filter(g=>(cat==='全部'||g.category===cat)&&(g.name+g.code).toLowerCase().includes(q.toLowerCase())).slice(0,max).map(g=>{let p=(g.price/g.base-1)*100;return '<div class="quote row" onclick="selected=\''+g.code+'\';go(\'交易\')"><div><b>'+g.name+'</b><div class="muted">'+g.code+' · 积分/'+g.unit+'</div></div><div style="text-align:right"><div class="price">'+fmt(g.price)+'</div><small class="'+(p>=0?'up':'down')+'">'+(p>=0?'+':'')+p.toFixed(2)+'%</small></div>'+chart(g)+'</div>'}).join('')||'<p class="muted">没有符合条件的商品</p>'}
function trainerList(){return S.trainers.filter(t=>(t.name+t.description).includes(find)).map(t=>'<div class="card"><div class="row"><div class="avatar">练</div><div style="flex:1"><b>'+t.name+'</b><div class="muted">虚构教学角色 · '+t.description+'</div></div><button onclick="follow(\''+t.id+'\')">一键跟投</button></div><p class="muted">按当前公开模拟报价练习买入，不承诺收益。</p></div>').join('')||'<p>无符合条件的练习员</p>'}
function render(){const a=$('app');$('nav').innerHTML=['首页','行情','交易','持仓','我的'].map((p,i)=>'<button class="'+(page===p?'active':'')+'" onclick="go(\''+p+'\')"><b>'+['⌂','▥','⇄','▣','◎'][i]+'</b>'+p+'</button>').join('');
let h='';if(page==='首页'){h='<div class="hero"><div>总资产（虚拟积分）</div><h1>'+money(S.assets)+'</h1><div class="row"><span>可用 '+money(S.balance)+'</span><button class="alt" onclick="go(\'持仓\')">资产分析 ›</button></div></div><div class="card">◉ 公告：全部报价为教学模拟数据，非真实行情</div><div class="card quick"><button onclick="reset()">重置练习</button><button onclick="go(\'行情\')">商品行情</button><button onclick="go(\'持仓\')">订单</button><button onclick="go(\'我的\')">帮助</button></div><div class="banner"><h2>洞察趋势 · 模拟实战</h2><div>黄金 / 能源 / 金属 / 农产品</div><p class="muted">学习交易逻辑，体验盈亏变化</p></div><div class="card"><h3>大宗商品行情</h3>'+tabs()+quotes(4)+'</div><div class="banner"><h2>交易员模拟跟投</h2><p>搜索教学策略，练习跟投</p><button class="alt" onclick="go(\'跟投\')">一键跟投 ›</button></div><h2>练习策略</h2>'+trainerList()}
else if(page==='行情'){h='<div class="banner"><h2>大宗商品行情</h2><p>教学模拟报价 · 非实时市场行情</p></div><input placeholder="搜索商品 / 代码" value="'+esc(q)+'" oninput="q=this.value;document.getElementById(\'quotes\').innerHTML=quotes()">'+tabs()+'<div class="card" id="quotes">'+quotes()+'</div>'}
else if(page==='交易'){let g=S.goods.find(g=>g.code===selected)||S.goods[0];h='<h2>模拟商品交易</h2><label>选择商品</label><select onchange="selected=this.value;limit=\'\';render()">'+S.goods.map(g=>'<option value="'+g.code+'" '+(g.code===selected?'selected':'')+'>'+g.name+' '+g.code+'</option>').join('')+'</select><div class="card"><div class="row"><h2>'+g.name+'</h2><span class="price">'+fmt(g.price)+'</span></div>'+chart(g,'chart')+'<div class="grid"><div>模拟买入 <b>'+fmt(g.buy)+'</b></div><div>模拟卖出 <b>'+fmt(g.sell)+'</b></div></div></div><div class="card"><h3>练习买入</h3><label>委托类型</label><select onchange="mode=this.value;render()"><option value="market" '+(mode==='market'?'selected':'')+'>市价</option><option value="limit" '+(mode==='limit'?'selected':'')+'>限价（可自定义）</option></select>'+(mode==='limit'?'<label>最高可接受买入价</label><input id="limit" type="number" min="0" step="any" value="'+esc(limit||g.buy)+'" oninput="limit=this.value">':'')+'<label>数量（'+g.unit+'）</label><input id="qty" type="number" min="0" step="any" value="'+esc(qty)+'" oninput="qty=this.value"><p class="muted">可用余额 '+money(S.balance)+' 积分；限价低于当前报价时不成交。</p><button class="full" onclick="buy()">模拟买入</button><button class="alt full" onclick="go(\'持仓\')">卖出已有持仓</button></div><div class="notice">无杠杆、无现金价值。管理员的练习报价变动将公开显示。</div>'}
else if(page==='跟投'){h='<h2>搜索教学交易员</h2><input placeholder="输入练习员名称" value="'+esc(find)+'" oninput="find=this.value;document.getElementById(\'trainers\').innerHTML=trainerList()"><div id="trainers">'+trainerList()+'</div>'}
else if(page==='持仓'){h='<div class="hero"><div>模拟资产</div><h1>'+money(S.assets)+'</h1><div>可用积分 '+money(S.balance)+'</div></div><h2>当前持仓</h2>'+ (S.positions.map(p=>'<div class="card"><div class="row"><b>'+S.goods.find(g=>g.code===p.code).name+'</b><b class="'+(p.pnl>=0?'up':'down')+'">'+money(p.pnl)+'</b></div><p>买入 '+fmt(p.price)+' · 数量 '+fmt(p.qty)+'</p><p class="muted">当前卖价 '+fmt(p.now)+' · '+esc(p.source)+'</p><button class="full" onclick="closePos(\''+p.id+'\')">模拟卖出 / 平仓</button></div>').join('')||'<div class="card muted">暂无持仓</div>')+'<h2>成交记录</h2><div class="card">'+(S.orders.map(o=>'<div class="audit"><b>'+esc(o.side)+' '+esc(o.code)+'</b> · '+fmt(o.qty)+' × '+fmt(o.price)+' 积分<br><span class="muted">'+esc(o.time)+' '+esc(o.source)+'</span></div>').join('')||'暂无成交')+'</div>'}
else{h='<div class="card"><h2>我的练习账户</h2><p>匿名训练账户 · 初始 100,000 虚拟积分</p><button onclick="reset()">重置练习账户</button><p class="muted">模拟积分不可兑换、转账或提现。</p></div><div class="card"><h3>公开模拟报价记录</h3>'+(S.audit.map(x=>'<div class="audit">'+esc(x.message)+'<br><span class="muted">'+esc(x.time)+'</span></div>').join('')||'尚无报价变更')+'</div><div class="card"><h3>训练说明</h3><p>练习行情、买入、卖出、跟投及盈亏计算。所有订单均为模拟成交，无外部交易接口。</p><a href="/admin">教学管理后台</a></div>'}a.innerHTML=h}
function buy(){act('buy',{code:selected,qty:qty,limit:mode==='limit'?$('limit').value:null})}
function closePos(id){if(confirm('按当前公开模拟卖价卖出此持仓？'))act('sell',{id})}
function reset(){if(confirm('清空本练习账户的全部持仓和订单，并恢复初始虚拟积分？'))act('reset',{})}
function follow(id){let t=S.trainers.find(x=>x.id===id),g=S.goods.find(x=>x.code===t.code);$('modal').innerHTML='<h2>模拟跟投</h2><p>'+t.name+' · '+g.name+'</p><p>公开模拟买价：'+fmt(g.buy)+' 积分/'+g.unit+'</p><label>投入虚拟积分</label><input id="amount" type="number" min="1" value="1000"><p class="muted">买入后实际盈亏随模拟报价变化，不存在固定收益。</p><button class="full" id="confirmFollow">确认模拟跟投</button><button class="alt full" onclick="$(\'modal\').close()">取消</button>';$('modal').showModal();$('confirmFollow').onclick=async()=>{if(busy)return;busy=true;try{await api('follow',{id,amount:$('amount').value});$('modal').innerHTML='<h2 style="text-align:center">✓ 模拟跟投成功</h2><p>已生成模拟成交订单。</p><button class="full" onclick="$(\'modal\').close();go(\'持仓\')">查看跟投详情</button><button class="alt full" onclick="$(\'modal\').close();go(\'首页\')">返回首页</button>';S=await api('state');render()}catch(e){toast(e.message)}finally{busy=false}}}
function renderLogin(){$('nav').style.display='none';$('app').innerHTML='<div class="card"><h2>教学管理后台</h2><p class="muted">仅授权教师可修改全体公开练习报价。</p><label>管理员口令</label><input id="password" type="password" autocomplete="current-password"><button class="full" onclick="login()">登录</button><p><a href="/">返回模拟前台</a></p></div>'}
async function login(){try{await api('login',{password:$('password').value});await refresh()}catch(e){toast(e.message)}}
function renderAdmin(){$('nav').style.display='none';$('app').className='admin';$('app').innerHTML='<div class="row"><h2>教学管理后台</h2><a href="/">返回前台</a></div><div class="notice">所有修改仅影响公开模拟行情，记录可由所有练习者查看。禁止真实入金及单独修改用户盈亏。</div><div class="grid"><div class="card">匿名练习账户<div class="big">'+S.accounts+'</div></div><div class="card">模拟成交数量<div class="big">'+S.orderCount+'</div></div></div><div class="card"><h3>商品报价设置</h3><label>商品</label><select id="adcode" onchange="adminFields()">'+S.goods.map(g=>'<option value="'+g.code+'">'+g.name+'</option>').join('')+'</select><label>显示价格</label><input id="adprice" type="number" step="any"><label>买入价</label><input id="adbuy" type="number" step="any"><label>卖出价</label><input id="adsell" type="number" step="any"><label>教学场景说明（公开）</label><input id="reason" maxlength="100" placeholder="例如：能源供应变化练习"><button class="full" onclick="saveQuote()">发布模拟报价</button></div><div class="card"><h3>教学交易员</h3>'+S.trainers.map(t=>'<p>'+esc(t.name)+' · '+esc(t.description)+'</p>').join('')+'<p class="muted">固定虚构策略，不显示编造的历史业绩。</p></div><div class="card"><h3>报价变更审计记录</h3>'+S.audit.map(x=>'<div class="audit">'+esc(x.message)+'<br>'+esc(x.time)+'</div>').join('')+'</div><button class="alt" onclick="act(\'logout\',{})">退出后台</button>';adminFields()}
function adminFields(){let g=S.goods.find(g=>g.code===$('adcode').value);$('adprice').value=g.price;$('adbuy').value=g.buy;$('adsell').value=g.sell}
function saveQuote(){act('quote',{code:$('adcode').value,price:$('adprice').value,buy:$('adbuy').value,sell:$('adsell').value,reason:$('reason').value})}
refresh().catch(e=>toast(e.message));setInterval(async()=>{if(!admin&&!busy){try{const next=await api('state');if(JSON.stringify(next.goods)!==JSON.stringify(S.goods)){S=next;if(!$('modal').open)render()}}catch(e){}}},5000)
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
    return self.send_json(dict(goods=list(goods.values()),trainers=trainers,accounts=len(sessions),orderCount=sum(len(a['orders']) for a in sessions.values()),audit=audit))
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
     old=g['price'];g.update(price=p,buy=b,sell=s);g['history']=(g['history']+[p])[-50:];log(g['name']+'：'+str(old)+' → '+str(p)+'；买 '+str(b)+' / 卖 '+str(s)+'；'+reason)
     return self.send_json({'ok':True})
    if path not in ('/api/buy','/api/sell','/api/follow','/api/reset'):return self.send_json({'error':'Not found'},404)
    a,c=self.session()
    if path=='/api/reset':a.clear();a.update(new_account());return self.send_json({'ok':True},cookie=c)
    if path=='/api/sell':
     p=next((p for p in a['positions'] if p['id']==d.get('id')),None)
     if not p:raise ValueError('持仓不存在')
     price=goods[p['code']]['sell'];a['balance']+=price*p['qty'];a['positions'].remove(p);order=dict(p,price=price,side='卖出',time=stamp())
    else:
     if len(a['positions'])>=100:raise ValueError('持仓数量已达练习上限')
     source='自主练习'
     if path=='/api/follow':
      t=next(t for t in trainers if t['id']==d['id']);g=goods[t['code']];qty=num(d['amount'])/g['buy'];source=t['name']
     else:
      g=goods[d['code']];qty=num(d['qty'])
      if d.get('limit') is not None and num(d['limit'])<g['buy']:raise ValueError('限价低于当前买价，本次未成交')
     price=g['buy'];cost=price*qty
     if cost>a['balance']+1e-8 or cost<0.01:raise ValueError('虚拟积分不足或订单金额太小')
     a['balance']-=cost;p=dict(id=secrets.token_hex(8),code=g['code'],price=price,qty=qty,source=source,time=stamp());a['positions'].append(p);order=dict(p,side='买入')
    a['orders'].insert(0,order);del a['orders'][200:]
    return self.send_json({'ok':True},cookie=c)
  except (ValueError,KeyError,TypeError,AssertionError,StopIteration,OverflowError) as e:return self.send_json({'error':str(e) if isinstance(e,ValueError) else '参数无效'},400)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
