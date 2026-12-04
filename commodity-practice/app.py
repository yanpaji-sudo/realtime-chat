import os,json,secrets,threading,hmac,time,math,html,struct,zlib
from functools import lru_cache
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_DOWN
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from urllib.parse import urlparse,parse_qs
from datetime import datetime,timezone
lock=threading.RLock()
def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
rows=[('XAU','黄金','贵金属',648.4,'克'),('XAG','白银','贵金属',8.6,'克'),('XPT','铂金','贵金属',310,'克'),('WTI','WTI原油','能源',68.5,'桶'),('BRENT','布伦特原油','能源',72.8,'桶'),('NG','天然气','能源',3.6,'单位'),('CU','铜','工业金属',9.4,'千克'),('AL','铝','工业金属',2.6,'千克'),('NI','镍','工业金属',15.8,'千克'),('SOY','大豆','农产品',4.8,'千克'),('CORN','玉米','农产品',2.4,'千克'),('WHEAT','小麦','农产品',2.9,'千克'),('WXAU','周末黄金','周末商品',648.4,'克'),('WUSO','周末原油','周末商品',68.5,'桶')]
goods={a:dict(code=a,name=b,category=c,price=d,buy=round(d*1.001,4),sell=round(d*.999,4),base=d,unit=e,history=[d]) for a,b,c,d,e in rows}
# Separate weekend instruments. Values are fictional teaching seeds, never IG quotes.
WEEKEND_REFS={
 'WXAU':('Weekend Gold','https://www.ig.com/en/indices/markets-indices/weekend-gold'),
 'WUSO':('Weekend Oil - US Crude','https://www.ig.com/en/indices/markets-indices/weekend-oil---us-crude')
}
for code,(label,url) in WEEKEND_REFS.items():
 goods[code].update(weekend=True,referenceName=label,referenceUrl=url)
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
strategies=[{"id":"S01","name":"双均线趋势","code":"XAU","group":"趋势跟随","risk":"中","description":"使用短期与长期均线识别上行趋势。","entry":"在同一周期取最近5根与20根已收盘K线均价，5均线从下向上穿过20均线，下一根仍在20均线上方才模拟买入。","exit":"5均线下穿20均线或价格跌破最近回调低点即退出；当日结束复核。","kind":"strategy"},{"id":"S02","name":"顺势回踩","code":"CU","group":"趋势跟随","risk":"中","description":"在已经形成的上行趋势中等待回调。","entry":"连续出现更高高点和更高低点，回踩20均线附近后收盘重新站上均线才买入。","exit":"跌破回踩低点退出；接近前高时评估减仓或平仓。","kind":"strategy"},{"id":"S03","name":"阶梯抬高低点","code":"XAG","group":"趋势跟随","risk":"中","description":"用价格结构识别连续上行。","entry":"同周期出现三个逐步抬高的低点，价格突破最近一个反弹高点后买入。","exit":"收盘跌破最后一个有效低点退出；不在下跌中加仓。","kind":"strategy"},{"id":"S04","name":"趋势通道下沿","code":"AL","group":"趋势跟随","risk":"中","description":"利用上升通道的支撑做回踩练习。","entry":"在图上连接至少两个上升低点，第三次靠近通道下沿并出现收盘反弹才买入。","exit":"收盘跌破通道下沿退出；接近上沿时复核平仓。","kind":"strategy"},{"id":"S05","name":"动量延续","code":"WTI","group":"趋势跟随","risk":"高","description":"观察短期强势是否在整理后延续。","entry":"最近三根收盘价逐级抬高，短暂整理不破第一根低点，价格突破整理高点才买入。","exit":"跌破整理低点退出；波动扩大时停止追加。","kind":"strategy"},{"id":"S06","name":"箱体下沿反弹","code":"SOY","group":"区间回归","risk":"中","description":"在明确横盘区间练习支撑反弹。","entry":"最近20根K线至少两次触及相近支撑且未持续破位，靠近支撑并收出反弹K线后买入。","exit":"有效跌破箱底退出；接近箱顶时平仓。","kind":"strategy"},{"id":"S07","name":"布林下轨回归","code":"XAU","group":"区间回归","risk":"中","description":"观察价格偏离均值后的回归。","entry":"用20根收盘价均值和两倍标准差构建上下轨；横盘环境中价格触及下轨后重新收在轨内才买入。","exit":"再次收在下轨外退出；回到中轨时复核平仓。","kind":"strategy"},{"id":"S08","name":"RSI超卖修复","code":"XPT","group":"区间回归","risk":"中","description":"用相对强弱指标观察超卖后的修复。","entry":"同周期计算RSI(14)，先低于30，再向上穿过30且价格不再创新低时买入。","exit":"跌破修复前低点退出；RSI回到50附近复核平仓。","kind":"strategy"},{"id":"S09","name":"均值偏离回归","code":"CORN","group":"区间回归","risk":"中","description":"在稳定横盘中练习偏离均价后的回归。","entry":"计算20根收盘价均值及标准差，价格低于均值1.5倍标准差后重新向上且区间未破坏才买入。","exit":"跌破最近低点退出；回归20均值时复核。","kind":"strategy"},{"id":"S10","name":"双底确认","code":"WHEAT","group":"区间回归","risk":"中","description":"等待两个相近低点后的颈线确认。","entry":"两个低点相距至少5根K线，第二个低点未明显创新低，收盘突破两低点之间的反弹高点才买入。","exit":"跌破第二低点退出；按颈线至低点的高度设置观察目标。","kind":"strategy"},{"id":"S11","name":"20周期高点突破","code":"BRENT","group":"突破交易","risk":"高","description":"观察前期高点被突破后的延续。","entry":"记录此前20根已收盘K线最高价，不含信号K线；信号K线收盘站上该价且次根未跌回才买入。","exit":"收盘跌回突破位下方退出；随新高上移观察止损线。","kind":"strategy"},{"id":"S12","name":"窄幅整理突破","code":"NG","group":"突破交易","risk":"高","description":"等待波动收缩后方向明确。","entry":"比较最近5根与前20根平均振幅，短期明显收窄并形成箱体，收盘向上突破箱顶后买入。","exit":"价格收回箱体退出；跳价过大时放弃追价。","kind":"strategy"},{"id":"S13","name":"开盘区间突破","code":"WTI","group":"突破交易","risk":"高","description":"练习固定观察窗口的突破，不假设真实开盘时间。","entry":"自行设定练习起点，记录随后30分钟的高低点；窗口结束后5分钟K线收盘突破上沿才买入。","exit":"收盘跌回区间内退出；练习日结束复核。","kind":"strategy"},{"id":"S14","name":"突破回踩确认","code":"NI","group":"突破交易","risk":"高","description":"突破后等待回踩，以识别假突破。","entry":"价格收盘突破此前20根K线阻力，随后回踩该位但未有效跌破，再次收涨时买入。","exit":"跌破回踩低点退出；不在首次冲高时追价。","kind":"strategy"},{"id":"S15","name":"三角整理向上","code":"CU","group":"突破交易","risk":"高","description":"观察高低点逐渐收敛后的方向选择。","entry":"至少两个降低高点与两个抬高低点形成收敛区，价格收盘突破上边界后等待一根确认再买入。","exit":"收盘重返整理区间退出；若无突破则不交易。","kind":"strategy"},{"id":"S16","name":"固定风险预算","code":"XAU","group":"仓位与纪律","risk":"较低","description":"先确定可承受的虚拟积分损失，再安排仓位。","entry":"选定一个明确支撑反弹信号，入场前记下买入价和支撑下方退出价；用风险预算除以两者价差估算数量，再受账号仓位限制。","exit":"触及预设退出价即手动平仓；不移动退出线扩大损失。","kind":"strategy"},{"id":"S17","name":"分批建仓练习","code":"AL","group":"仓位与纪律","risk":"中","description":"将计划金额拆成两笔，比较一次性买入与分批执行。","entry":"首次支撑反弹只用计划金额一半；只有价格站稳突破位、原假设仍有效且有剩余仓位时，才手动下第二笔。","exit":"跌破原支撑则退出全部练习仓；不因亏损而追加。","kind":"strategy"},{"id":"S18","name":"移动退出线","code":"XAG","group":"仓位与纪律","risk":"中","description":"跟随有利走势上移保护线，不预设获利。","entry":"上行结构确认后买入，记录初始退出价；每次出现新的有效更高低点，再上移观察退出线。","exit":"价格跌破最新观察退出线则手动平仓；退出线不得下移。","kind":"strategy"},{"id":"S19","name":"时间退出纪律","code":"SOY","group":"仓位与纪律","risk":"较低","description":"练习按时间结束交易，而不是无限等待。","entry":"在有效支撑反弹后模拟买入，预先规定最多观察12根同周期K线。","exit":"达到12根即复核并退出，或在此之前触及预设退出价即退出。","kind":"strategy"},{"id":"S20","name":"盈亏比筛选","code":"XPT","group":"仓位与纪律","risk":"较低","description":"用入场价、支撑和阻力筛选候选交易。","entry":"入场前计算目标价减买入价与买入价减退出价；只练习前者至少为后者两倍且价差成本可接受的反弹场景。","exit":"到预设目标或退出价时手动平仓；实际结果不保证达到比例。","kind":"strategy"},{"id":"S21","name":"事件后波动确认","code":"WTI","group":"事件与波动","risk":"高","description":"练习在模拟供需事件后等待波动稳定。","entry":"教师公告事件场景后先观察3根同周期K线；若随后价格收盘突破这3根高点且未快速跌回才买入。","exit":"跌回事件区间退出；事件方向不清时不交易。","kind":"strategy"},{"id":"S22","name":"跳空回稳","code":"BRENT","group":"事件与波动","risk":"高","description":"观察模拟报价突变后是否形成可辨识支撑。","entry":"报价出现明显上跳后不立即买入；等待至少3根收盘K线、形成稳定低点，再突破反弹高点才买入。","exit":"跌破稳定低点退出；若买卖价差扩大则不入场。","kind":"strategy"},{"id":"S23","name":"ATR波动适配","code":"NG","group":"事件与波动","risk":"高","description":"通过平均真实波幅适配观察退出距离。","entry":"使用14根已收盘K线计算ATR，先确认上行突破；以1.5倍ATR作为初始观察退出距离，并按风险预算缩减练习量。","exit":"触及观察退出价手动平仓；ATR不足或报价间隔不一致时不交易。","kind":"strategy"},{"id":"S24","name":"低波动恢复","code":"CORN","group":"事件与波动","risk":"中","description":"等待波动异常后恢复为正常区间。","entry":"比较最近5根平均真实波幅与此前20根平均波幅，前者回落至后者附近且支撑反弹确认后买入。","exit":"重新异常放大并跌破支撑则退出；不追逐瞬时跳价。","kind":"strategy"},{"id":"S25","name":"模拟供需情景","code":"WHEAT","group":"事件与波动","risk":"高","description":"把公开的教学供需假设与价格反应分开验证。","entry":"教师给出供应收缩或需求增加的虚构场景后，只有价格连续两根收盘站上事件前高点才买入。","exit":"跌回事件前高点下方退出；假设与价格矛盾时取消计划。","kind":"strategy"},{"id":"S26","name":"跨品种相对强弱","code":"CU","group":"组合观察","risk":"中","description":"比较铜与铝的同周期价格变化，不直接做价差套利。","entry":"计算两者过去20根K线各自百分比变化，铜表现更强且自身突破最近5根高点时，仅模拟买入铜。","exit":"铜跌破自身突破位或相对优势消失时退出。","kind":"strategy"},{"id":"S27","name":"贵金属联动确认","code":"XAU","group":"组合观察","risk":"中","description":"用白银走势辅助验证黄金趋势，不假设必然联动。","entry":"黄金与白银均在各自20均线上方，且黄金收盘突破最近10根高点时，仅模拟买入黄金。","exit":"黄金跌回突破位或两者趋势明显背离时复核退出。","kind":"strategy"},{"id":"S28","name":"能源联动确认","code":"BRENT","group":"组合观察","risk":"高","description":"对照WTI与布伦特的同步走势。","entry":"两种原油同周期均出现更高低点，布伦特突破自身最近5根高点才买入布伦特。","exit":"布伦特跌破回调低点退出；不能用固定价差保证收益。","kind":"strategy"},{"id":"S29","name":"农产品相对强度","code":"SOY","group":"组合观察","risk":"中","description":"比较大豆、玉米、小麦的百分比走势。","entry":"三者使用相同20根K线窗口，大豆相对涨幅领先且自身收盘突破整理高点时才模拟买入大豆。","exit":"跌回整理区间或相对强度明显下降则复核退出。","kind":"strategy"},{"id":"S30","name":"跨类别分散练习","code":"XPT","group":"组合观察","risk":"中","description":"在不同商品类别间控制集中风险，不承诺分散可避免亏损。","entry":"检查现有模拟持仓类别和总仓位；只有贵金属仓位仍在计划上限内、铂金出现支撑反弹时，才用剩余预算练习买入。","exit":"铂金跌破支撑即退出；总仓位超计划时不新增任何跟单。","kind":"strategy"}]
trainers.extend(strategies)
AUTO_RULES={
 'S01':'5分钟收盘：5均线上穿20均线，下一根仍在20均线上方；下穿或跌破信号低点退出。',
 'S07':'5分钟收盘：20均线横盘（前后均线差不超过1%），收盘触及布林下轨后回轨内；回到中轨或再次跌出下轨退出。',
 'S08':'5分钟收盘：14周期简单RSI上穿30，且收盘和低点不再下降；RSI达到50或跌破信号低点退出。',
 'S11':'5分钟收盘：突破此前20根最高价，下一根仍在突破位上方；收盘跌回突破位退出。'
}
for t in strategies:
 t['auto']=t['id'] in AUTO_RULES
 if t['auto']:t['autoRule']=AUTO_RULES[t['id']]

sessions={};admins={};audit=[];attempts={}
ALLOWED_LEVELS=(1,2,3,5,7,9)
def new_account(uid=None,cap=2):
 return dict(uid=uid or 'SIM-'+secrets.token_hex(5).upper(),cap=cap,created=stamp(),balance=100000,positions=[],orders=[],flows=[dict(time=stamp(),kind='初始练习积分',amount=100000)],settings={},plans=[])
def flow(a,kind,amount):
 a['flows'].insert(0,dict(time=stamp(),kind=kind,amount=round(amount,2)));del a['flows'][200:]
def follow_amount(a,level):
 equity=a['balance']+sum(goods[p['code']]['sell']*p['qty'] for p in a['positions'])
 used=sum(p['price']*p['qty'] for p in a['positions'] if p.get('follow'))
 reserved=sum(p['amount'] for p in a.get('plans',[]) if p['status']=='waiting')
 return max(0,math.floor(min(a['balance']-reserved,equity*level/10-used-reserved)*100+1e-7)/100)
def num(v):
 n=float(v)
 if not math.isfinite(n) or n<=0 or n>1e9:raise ValueError('数值必须大于零且在练习范围内')
 return n
def log(msg): audit.insert(0,{'time':stamp(),'message':msg});del audit[200:]
def available(a):
 return max(0,a['balance']-sum(p['amount'] for p in a.get('plans',[]) if p['status']=='waiting'))
def closed_bars(g,now):
 d={}
 for ts,price in sorted(g['ticks']):
  k=int(ts)//300*300
  if k+300>now:continue
  if k not in d:d[k]=[k,price,price,price,price]
  else:
   z=d[k];z[2]=max(z[2],price);z[3]=min(z[3],price);z[4]=price
 return [d[k] for k in sorted(d)]
def mean(x):return sum(x)/len(x)
def bands(x):
 m=mean(x);return m,m-2*math.sqrt(mean([(v-m)**2 for v in x]))
def rsi(x):
 delta=[b-a for a,b in zip(x[-15:-1],x[-14:])]
 up=sum(max(v,0) for v in delta);down=sum(max(-v,0) for v in delta)
 return 50 if up+down==0 else 100*up/(up+down)
def contiguous(b):
 return len(b)>=23 and all(y[0]-x[0]==300 for x,y in zip(b[-23:-1],b[-22:]))
def signal(sid,b):
 if not contiguous(b):return None
 c=[x[4] for x in b];last,prev=c[-1],c[-2]
 low=min(x[3] for x in b[-3:])
 if sid=='S01' and mean(c[-7:-2])<=mean(c[-22:-2]) and mean(c[-6:-1])>mean(c[-21:-1]) and last>mean(c[-20:]):return low
 if sid=='S07':
  m,lo=bands(c[-20:]);pm,plo=bands(c[-21:-1])
  if abs(m/pm-1)<=.01 and prev<=plo and lo<last<m:return low
 if sid=='S08' and rsi(c[:-1])<30<=rsi(c) and last>=prev and b[-1][3]>=b[-2][3]:return low
 if sid=='S11':
  high=max(x[2] for x in b[-22:-2])
  if prev>high and last>=high:return high
 return None
def current_signal(t,now=None):
 if not t.get('auto'):return None
 now=time.time() if now is None else now
 g=goods[t['code']];b=closed_bars(g,now)
 if not b or now-b[-1][0]-300>=300:return None
 line=signal(t['id'],b)
 if line is None or min(g['buy'],g['sell'])<=line:return None
 return dict(id=t['id'],key=t['id']+'-'+str(b[-1][0]),name=t['name'],code=t['code'],product=g['name'],bar=b[-1][0],expires=b[-1][0]+600,buy=g['buy'],sell=g['sell'],line=line,rule=t['autoRule'],source='教学模拟报价')
def market_signals(a):
 result=[]
 for t in strategies:
  x=current_signal(t)
  if not x:continue
  if any(p['strategy']==t['id'] and (p['status'] in ('waiting','active') or p.get('signalKey')==x['key']) for p in a.get('plans',[])):continue
  result.append(x)
 return result
def rule_exit(sid,b,line):
 if not b:return False
 c=[x[4] for x in b]
 if c[-1]<line:return True
 if not contiguous(b):return False
 if sid=='S01':return mean(c[-5:])<mean(c[-20:])
 if sid=='S07':
  m,lo=bands(c[-20:]);return c[-1]<=lo or c[-1]>=m
 if sid=='S08':return rsi(c)>=50
 return False
def plan_close(a,p,pos,reason):
 price=goods[pos['code']]['sell'];a['balance']+=price*pos['qty'];a['positions'].remove(pos)
 realized=round((price-pos['price'])*pos['qty'],2)
 a['orders'].insert(0,dict(pos,price=price,side='卖出',time=stamp(),realized=realized,exitReason=reason));del a['orders'][200:]
 flow(a,'模拟策略平仓 · '+reason,price*pos['qty']);p.update(status='finished',reason=reason,realized=realized,ended=stamp())
def run_plans(a,now=None):
 now=time.time() if now is None else now
 for p in a.get('plans',[]):
  if p['status'] not in ('waiting','active'):continue
  g=goods[p['code']]
  if p['status']=='active':
   pos=next((x for x in a['positions'] if x['id']==p.get('position')),None)
   if not pos:p.update(status='finished',reason='手动平仓',ended=stamp());continue
   ret=g['sell']/pos['price']-1;why=''
   if ret<=-p['stop']/100:why='模拟止损'
   elif ret>=p['target']/100:why='模拟止盈'
   elif now>=p['expires']:why='授权到期'
   else:
    b=closed_bars(g,now)
    if b and b[-1][0]>p.get('lastBar',0):
     p['lastBar']=b[-1][0]
     if rule_exit(p['strategy'],b,p['line']):why='策略退出信号'
   if why:plan_close(a,p,pos,why)
   continue
  if now>=p['expires']:p.update(status='expired',reason='未触发，到期释放',ended=stamp());continue
  if p['level']>a['cap']:p.update(status='cancelled',reason='权限变更',ended=stamp());continue
  b=closed_bars(g,now)
  if not b or b[-1][0]+300<=p['created'] or b[-1][0]<=p.get('lastBar',0):continue
  p['lastBar']=b[-1][0]
  if now-b[-1][0]-300>300:continue
  line=signal(p['strategy'],b)
  if line is None or g['buy']<=line or g['sell']<=line or g['sell']/g['buy']-1<=-p['stop']/100:continue
  p['status']='checking';amount=p['amount']
  if amount>follow_amount(a,p['level'])+1e-8 or len(a['positions'])>=100:
   p.update(status='cancelled',reason='仓位或积分不足',ended=stamp());continue
  price=g['buy'];qty=amount/price;a['balance']-=amount
  pos=dict(id=secrets.token_hex(8),code=g['code'],price=price,qty=qty,source=p['name'],time=stamp(),follow=True,plan=p['id'])
  a['positions'].append(pos);a['orders'].insert(0,dict(pos,side='买入'));del a['orders'][200:]
  flow(a,'模拟策略建仓',-amount);p.update(status='active',position=pos['id'],line=line,entered=stamp(),reason='策略信号触发')
def worker():
 while True:
  time.sleep(3)
  with lock:
   for a in list(sessions.values()):
    try:run_plans(a)
    except Exception as e:print('Simulation strategy processing error:',type(e).__name__,flush=True)
def admin_report():
 # Read-only summaries of available virtual records, never real cash or brokerage statements.
 today=stamp()[:10]
 result=[]
 for a in sessions.values():
  orders=a['orders'];flows=a['flows'];positions=a['positions']
  purchases=[o for o in orders if o.get('side')=='买入' and o.get('follow')]
  incoming=[x for x in flows if x['kind'].startswith('模拟入金')]
  outgoing=[x for x in flows if x['kind'].startswith('模拟出金')]
  day=lambda x:str(x.get('time',''))[:10]==today
  total=lambda rows:round(sum(x['amount'] for x in rows),2)
  cost=lambda rows:round(sum(x['price']*x['qty'] for x in rows),2)
  result.append(dict(uid=a['uid'],cap=a['cap'],created=a.get('created'),balance=round(a['balance'],2),
   equity=round(a['balance']+sum(goods[p['code']]['sell']*p['qty'] for p in positions),2),
   positionCost=cost(positions),followCost=cost(purchases),todayFollowCost=cost([x for x in purchases if day(x)]),
   todayFollow=any(day(x) for x in purchases),incoming=total(incoming),outgoing=-total(outgoing),
   todayIncoming=total([x for x in incoming if day(x)]),todayOutgoing=-total([x for x in outgoing if day(x)]),
   realized=round(sum(o.get('realized',0) for o in orders),2),
   orderCount=len(orders),planCount=len(a.get('plans',[]))))
 def sm(k):return round(sum(m[k] for m in result),2)
 metrics=dict(accounts=len(result),todayAccounts=sum((m['created'] or '')[:10]==today for m in result),
  todayFollowers=sum(m['todayFollow'] for m in result),followCost=sm('followCost'),todayFollowCost=sm('todayFollowCost'),
  positionCost=sm('positionCost'),todayIncoming=sm('todayIncoming'),todayOutgoing=sm('todayOutgoing'),
  balance=sm('balance'),equity=sm('equity'),realized=sm('realized'),net=round(sm('incoming')-sm('outgoing'),2),
  incoming=sm('incoming'),outgoing=sm('outgoing'))
 return dict(metrics=metrics,members=result,asOf=stamp(),scope='当前内存账户及保留记录，UTC日界；重置或重启后历史不完整。虚拟积分非现金。')
def state(a):
 run_plans(a)
 positions=[]
 for p in a['positions']:
  g=goods[p['code']]
  positions.append(dict(p,now=g['sell'],pnl=round((g['sell']-p['price'])*p['qty'],2)))
 realized=sum(o.get('realized',0) for o in a['orders'])
 today=sum(o.get('realized',0) for o in a['orders'] if o['time'][:10]==stamp()[:10])
 return dict(uid=a['uid'],cap=a['cap'],followMax=follow_amount(a,a['cap']),levels=[follow_amount(a,i) for i in range(1,10)],flows=a['flows'],settings=a['settings'],realized=round(realized,2),today=round(today,2),balance=round(a['balance'],2),assets=round(a['balance']+sum(p['now']*p['qty'] for p in positions),2),positions=positions,orders=a['orders'][:100],goods=list(goods.values()),trainers=trainers,audit=audit[:10],plans=a.get('plans',[]),available=round(available(a),2),signals=market_signals(a))
def public_goods():
 return [{k:v for k,v in g.items() if k in ('code','name','category','unit','weekend','referenceName','referenceUrl')} for g in goods.values()]
def public_strategies():
 return [{k:v for k,v in t.items() if k in ('id','name','code','group','risk','description','entry','exit','kind')} for t in strategies]
def public_state():
 return dict(goods=public_goods(),trainers=public_strategies(),signals=[],marketDataMode='external_reference',tradingOpen=False)
PUBLIC_URL='https://commodity-practice-v1.onrender.com'
def share_metadata(t):
 e=lambda x:html.escape(str(x),quote=True)
 title=goods[t['code']]['name']+' · '+t['name']+'｜策略资料'
 desc=t['description']+' · 策略执行未开放'
 url=PUBLIC_URL+'/?strategy='+t['id']
 img=PUBLIC_URL+'/strategy-card/'+t['id']+'.png'
 tags={'og:title':title,'og:description':desc,'og:type':'website','og:url':url,'og:image':img,'og:image:width':'1200','og:image:height':'630','og:image:alt':title}
 return '<title>'+e(title)+'</title><meta name="description" content="'+e(desc)+'">'+''.join('<meta property="'+e(k)+'" content="'+e(v)+'">' for k,v in tags.items())+'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="'+e(title)+'"><meta name="twitter:description" content="'+e(desc)+'"><meta name="twitter:image" content="'+e(img)+'">'
# The preview graphic uses only strategy identifiers and decorative shapes, not simulated performance.
FONT5={
 'A':('01110','10001','10001','11111','10001','10001','10001'),
 'C':('01111','10000','10000','10000','10000','10000','01111'),
 'D':('11110','10001','10001','10001','10001','10001','11110'),
 'E':('11111','10000','10000','11110','10000','10000','11111'),
 'G':('01110','10001','10000','10111','10001','10001','01110'),
 'I':('11111','00100','00100','00100','00100','00100','11111'),
 'L':('10000','10000','10000','10000','10000','10000','11111'),
 'M':('10001','11011','10101','10101','10001','10001','10001'),
 'N':('10001','11001','10101','10011','10001','10001','10001'),
 'O':('01110','10001','10001','10001','10001','10001','01110'),
 'R':('11110','10001','10001','11110','10100','10010','10001'),
 'S':('01111','10000','10000','01110','00001','00001','11110'),
 'T':('11111','00100','00100','00100','00100','00100','00100'),
 'U':('10001','10001','10001','10001','10001','10001','01110'),
 'Y':('10001','10001','01010','00100','00100','00100','00100'),
 'X':('10001','10001','01010','00100','01010','10001','10001'),
 'W':('10001','10001','10001','10101','10101','11011','10001'),
 'B':('11110','10001','10001','11110','10001','10001','11110'),
 'H':('10001','10001','10001','11111','10001','10001','10001'),
 'P':('11110','10001','10001','11110','10000','10000','10000'),
 'F':('11111','10000','10000','11110','10000','10000','10000'),
 'V':('10001','10001','10001','10001','10001','01010','00100'),
 'K':('10001','10010','10100','11000','10100','10010','10001'),
 'Q':('01110','10001','10001','10001','10101','10010','01101'),
 '0':('01110','10001','10011','10101','11001','10001','01110'),
 '1':('00100','01100','00100','00100','00100','00100','01110'),
 '2':('01110','10001','00001','00010','00100','01000','11111'),
 '3':('11110','00001','00001','01110','00001','00001','11110'),
 '4':('00010','00110','01010','10010','11111','00010','00010'),
 '5':('11111','10000','10000','11110','00001','00001','11110'),
 '6':('01110','10000','10000','11110','10001','10001','01110'),
 '7':('11111','00001','00010','00100','01000','01000','01000'),
 '8':('01110','10001','10001','01110','10001','10001','01110'),
 '9':('01110','10001','10001','01111','00001','00001','01110'),
 ' ':('00000',)*7}
@lru_cache(maxsize=30)
def share_png(sid):
 t=next(t for t in strategies if t['id']==sid)
 w,h=1200,630
 bg=(16,39,66);gold=(225,190,116);white=(238,246,255);muted=(164,195,219)
 pixels=bytearray(bytes(bg)*(w*h))
 def rect(x,y,ww,hh,c):
  x1=max(0,x);x2=min(w,x+ww);y1=max(0,y);y2=min(h,y+hh)
  for yy in range(y1,y2):pixels[(yy*w+x1)*3:(yy*w+x2)*3]=bytes(c)*(x2-x1)
 def label(txt,x,y,k,c):
  for char in txt:
   for yy,row in enumerate(FONT5.get(char,FONT5[' '])):
    for xx,v in enumerate(row):
     if v=='1':rect(x+xx*k,y+yy*k,k,k,c)
   x+=6*k
 rect(28,28,1144,2,gold);rect(28,600,1144,2,gold);rect(28,28,2,574,gold);rect(1170,28,2,574,gold)
 rect(72,76,8,470,gold);label('STRATEGY CARD',112,85,5,gold)
 label(t['code'],112,180,14,white);label(sid,112,310,9,gold)
 rect(112,425,974,2,(68,92,120));label('NOT OPEN',112,465,5,muted)
 label('MARKET INFORMATION',112,535,4,muted)
 raw=b''.join(b'\x00'+pixels[y*w*3:(y+1)*w*3] for y in range(h))
 def chunk(tag,data):return struct.pack('!I',len(data))+tag+data+struct.pack('!I',zlib.crc32(tag+data)&0xffffffff)
 return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b'')
HTML=r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>全球商品策略中心｜公开行情</title><link rel="preconnect" href="https://s3.tradingview.com"><link rel="preconnect" href="https://www.tradingview.com"><link rel="dns-prefetch" href="https://www.tradingview.com"><style>
*{box-sizing:border-box}body{margin:0;background:#edf2f8;color:#18304c;font:15px system-ui,sans-serif}button,input,select{font:inherit}button{cursor:pointer;border:0;border-radius:10px;padding:11px 15px;background:#086ac9;color:white}button.alt{background:#e7f1ff;color:#125a9d}button:disabled{opacity:.5}input,select{width:100%;padding:12px;border:1px solid #dbe4ef;border-radius:9px;background:white;margin:5px 0;color:#17324f}label{display:block;color:#526780;font-size:13px;margin-top:10px}header{position:sticky;top:0;z-index:10;background:#064785;color:white;text-align:center;padding:12px 8px;font-weight:700}header small{display:block;color:#d5ecff;font-size:12px;margin-top:3px}main{max-width:650px;margin:auto;padding:14px 14px 90px}.card{background:white;border-radius:14px;padding:17px;margin:12px 0;box-shadow:0 3px 12px #18304c0c}.hero{background:linear-gradient(130deg,#063c83,#097fe2);color:white;padding:22px;border-radius:18px}.hero h1{font-size:31px;margin:10px 0}.banner{background:linear-gradient(115deg,#032e6b,#087ed3);color:white;padding:24px 18px;border-radius:14px;margin:14px 0}.banner h2{margin:4px 0 10px}.muted{color:#718297;font-size:13px}.hero .muted,.banner .muted{color:#d7eaff}.row{display:flex;justify-content:space-between;align-items:center;gap:10px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.quick{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;text-align:center}.quick button{padding:11px 3px;background:#eaf3ff;color:#075cae}.tabs{display:flex;overflow:auto;gap:7px;margin:10px 0}.tabs button{white-space:nowrap;font-size:13px;padding:8px 12px}.quote{padding:13px 0;border-bottom:1px solid #edf1f7}.quote:last-child{border:0}.up{color:#13936c}.down{color:#d24a55}.price{font-size:19px;font-weight:700;color:#165d9f}.avatar{width:46px;height:46px;flex:none;border-radius:50%;background:#e2eeff;color:#086ac9;display:grid;place-items:center;font-weight:bold}.nav{position:fixed;bottom:0;left:0;right:0;display:flex;justify-content:center;background:white;border-top:1px solid #dfe7f0;z-index:12}.nav button{flex:1;max-width:130px;background:white;color:#70839a;font-size:12px;padding:9px 4px;border-radius:0}.nav button.active{color:#006dce;font-weight:700}.nav b{display:block;font-size:21px;margin-bottom:3px}h2{font-size:19px}h3{font-size:16px;margin:0 0 10px}.notice{background:#fff6dc;border:1px solid #efd68c;color:#79550c;border-radius:10px;padding:12px;font-size:13px;margin:12px 0}.full{width:100%;margin-top:10px}dialog{border:0;border-radius:18px;padding:24px;width:min(92vw,460px);color:#18304c}dialog::backdrop{background:#12243d88}.chart{width:100%;height:105px;background:#f3f8ff;border-radius:8px}.mini{width:76px;height:33px}.big{font-size:25px;font-weight:700}.audit{font-size:12px;padding:8px 0;border-bottom:1px solid #edf2f8}.admin{max-width:900px}#msg{position:fixed;bottom:80px;left:50%;transform:translateX(-50%);background:#17324f;color:white;padding:12px 18px;border-radius:10px;z-index:99;display:none;max-width:90vw}a{color:#086ac9}
 .candles{width:100%;height:auto;display:block;background:#f8fbff;border:1px solid #e7eef6;border-radius:10px;margin:8px 0}.ohlc{display:flex;gap:6px;flex-wrap:wrap;justify-content:space-between;font-size:12px;color:#526780;font-variant-numeric:tabular-nums}.khead{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:12px}.khead small{font-size:11px;color:#74889d}.candles rect[fill=transparent]{cursor:crosshair}.market-row{display:flex;align-items:center;gap:10px;min-height:156px}.market-label{flex:1;min-width:0}.market-label .muted{overflow-wrap:anywhere;font-size:11px;margin:5px 0}.market-label button{font-size:12px;padding:7px 9px;margin-top:7px}.market-mini{flex:0 0 58%;min-width:0;height:154px;overflow:hidden}.market-mini .tradingview-widget-copyright{line-height:19px}@media(max-width:360px){.market-mini{flex-basis:59%}.market-row{gap:5px}}.trade-full-chart{height:520px!important;min-height:520px!important;max-height:none!important;width:100%!important;display:block!important}.trade-full-chart .tradingview-widget-container__widget{height:488px!important;min-height:488px!important;width:100%!important}.trade-full-chart iframe{height:488px!important;min-height:488px!important;width:100%!important;display:block!important;border:0}.trade-full-chart .tradingview-widget-copyright{height:32px!important;line-height:32px!important}.menu{padding:4px 14px}.menu-item{width:100%;background:#fff;color:#17324f;display:flex;align-items:center;gap:12px;padding:15px 2px;border-radius:0;border-bottom:1px solid #e8eef5;text-align:left}.menu-item:last-child{border-bottom:0}.menu-item small{color:#7b8ca0;white-space:nowrap}.menu-ico{background:#e7f0fa;color:#1468a9;border-radius:12px;padding:10px;min-width:38px;text-align:center}.navy{background:#132b48}.subhead{margin:4px 0 14px}.subhead h2{margin:0}.userhead{margin:8px 0 15px}.trader-card{padding:0;overflow:hidden}.trader-banner{display:flex;align-items:center;justify-content:center;gap:12px;background:linear-gradient(140deg,#064f97,#092848);color:white;padding:25px;border-radius:0 0 45% 12%}.trader-content{padding:18px}.pill{background:#e3effa;color:#0c64a7;padding:5px 10px;border-radius:20px}.levels{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:10px 0 20px}.levels button{padding:12px 5px}.levels button:disabled{background:#e9edf1;color:#75808b;opacity:1}.empty-coupon{padding:25px 10px;background:#f0f3f6;border:1px solid #d8e0e8;border-radius:12px;color:#7b8795;text-align:center;margin:10px 0}.sum-strip{padding:14px;background:#dfedfb;border-radius:10px;color:#164b7b;font-size:13px;margin:12px 0}.sheet{position:fixed;bottom:0;top:auto;margin:0 auto;width:min(100%,650px);max-width:100%;border-radius:22px 22px 0 0;padding:24px;max-height:85vh;overflow:auto}.success-icon{display:grid;place-items:center;width:86px;height:86px;margin:22px auto;background:#e3f5ec;color:#18865e;border-radius:50%;font-size:55px;font-weight:bold}.sheet .full{margin-top:16px}
/* Public preview presentation: transactional semantics remain explicitly virtual. */
:root{--navy:#10243c;--ink:#162b43;--gold:#cfac6b;--line:#dce5ee;--blue:#155d9c}
body{background:#f0f4f8;color:var(--ink);font-family:system-ui,"Microsoft YaHei",sans-serif}
header{background:#10243c;padding:13px 20px;text-align:left;border-bottom:2px solid var(--gold)}
.brand-shell{max-width:1050px;margin:auto;display:flex;align-items:center;justify-content:space-between;gap:12px}
.brand-name{font-size:19px;font-weight:750;letter-spacing:1px}.brand-en{font-size:10px;letter-spacing:2px;color:#b5c9dd;margin-top:3px}
.status-tag{font-size:11px;line-height:1.4;color:#f8e7be;border:1px solid #bca36c;border-radius:6px;padding:7px 10px;white-space:nowrap}
.mode-strip{background:#fff5df;border-bottom:1px solid #e9d3a0;color:#68470a;font-size:12px;text-align:center;padding:9px 12px;line-height:1.5}
main{max-width:870px;padding:18px 16px 100px}
.card{border:1px solid #e0e8f0;border-radius:12px;box-shadow:0 3px 14px #10243c07;padding:18px}
.hero,.banner{background:linear-gradient(120deg,#10243c,#1f466c);border:1px solid #254b6d;border-radius:14px}
.hero h1{font-size:34px;letter-spacing:.3px;font-variant-numeric:tabular-nums}.banner h2{font-size:23px}
button{background:#155d9c;border-radius:8px;font-weight:600}button.alt{background:#edf3fa;color:#194c79}
.nav button.active{color:#155d9c;border-top:3px solid #155d9c}.nav button{max-width:150px}
.section-kicker{font-size:10px;letter-spacing:2px;color:#647e98;font-weight:bold;margin-bottom:8px}
.status-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.status-cell{padding:13px;border:1px solid #dfe7ef;border-radius:8px;background:#f9fbfd;min-width:0}
.status-cell span{font-size:12px;color:#687c90;display:block;margin-bottom:5px}
.status-cell strong{font-size:14px;display:block}.status-cell small{font-size:11px;color:#687c90;display:block;margin-top:5px}
.strategy-pro{border-top:3px solid #c4a46b}.strategy-pro .avatar{border-radius:8px;background:#10243c;color:#e2c98d;font-size:12px}
.strategy-pro h3{font-size:17px}.strategy-pro .mode-label{font-size:11px;color:#48647d;background:#edf3fa;border-radius:4px;padding:4px 7px;margin-top:6px;display:inline-block}
@media(max-width:420px){header{padding:12px}.brand-name{font-size:16px}.brand-en{font-size:9px}.status-tag{font-size:10px;padding:5px}.status-cell{padding:10px}.nav button{font-size:11px}}

.signal-ticker{background:#10243c;color:#f4f7fb;border-bottom:1px solid #bfa36f;position:sticky;top:var(--ticker-offset,0px);z-index:9}
.signal-ticker[hidden]{display:none}
.signal-ticker.home-ticker{position:static;background:#fff6df;color:#79550c;border:1px solid #ecd398;border-radius:10px;margin:12px 0;overflow:hidden}
.home-ticker .ticker-inner{min-height:40px;padding:8px 12px}
.home-ticker .ticker-icon,.home-ticker .ticker-label{color:#98701f}
.home-ticker .ticker-meta{color:#79550c}
.home-ticker .ticker-button{background:#155d9c;color:#fff}
.home-ticker .ticker-next{color:#79550c;border-color:#d4b778}
.ticker-message.scrolling{display:inline-block;overflow:visible;text-overflow:clip;min-width:max-content;animation:strategyMarquee 12s linear infinite}
@keyframes strategyMarquee{from{transform:translateX(0)}to{transform:translateX(calc(-100% - 24px))}}
.ticker-track:hover .ticker-message,.ticker-track:focus-within .ticker-message{animation-play-state:paused}
@media(prefers-reduced-motion:reduce){.ticker-message.scrolling{animation:none;white-space:normal}}.ticker-inner{max-width:1050px;margin:auto;padding:8px 14px;display:flex;align-items:center;gap:9px;min-height:48px}
.ticker-icon{font-size:18px;color:#e2c98d;flex:none}.ticker-label{font-size:12px;font-weight:700;color:#e2c98d;white-space:nowrap;flex:none}
.ticker-track{min-width:0;flex:1;overflow:hidden}.ticker-message{font-size:13px;line-height:1.5;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ticker-meta{font-size:10px;line-height:1.4;color:#a9c2d8;display:block}.ticker-button{background:#cfac6b;color:#10243c;white-space:nowrap;padding:7px 10px;font-size:12px;flex:none;border-radius:6px}
.ticker-next{padding:7px 8px;background:transparent;border:1px solid #64809a;color:#fff;flex:none;font-size:11px}
@media(max-width:420px){.ticker-inner{padding:7px 8px;gap:6px}.ticker-label{font-size:11px}.ticker-button{padding:6px;font-size:11px}.ticker-icon{font-size:15px}.ticker-message{font-size:12px}}
</style></head><body><header><div class="brand-shell"><div><div class="brand-name">全球商品策略中心</div><div class="brand-en">GLOBAL COMMODITY STRATEGIES</div></div><span class="status-tag">公开行情</span></div></header><div class="mode-strip"><b>交易服务未开放</b> · 仅提供公开参考行情，不接受资金</div><section id="signal-ticker" class="signal-ticker" hidden aria-label="策略服务播报"><div class="ticker-inner"><span class="ticker-icon" aria-hidden="true">📣</span><span class="ticker-label">策略播报</span><div class="ticker-track" role="status" aria-live="polite"><span id="ticker-message" class="ticker-message">自动信号监测未开放</span><span id="ticker-meta" class="ticker-meta">行情展示已开放</span></div><button id="ticker-next" class="ticker-next" type="button" hidden>下一条</button><button id="ticker-action" class="ticker-button" type="button" disabled>查看</button></div></section><main id="app"></main><div id="msg"></div><dialog id="modal"></dialog><nav class="nav" id="nav"></nav><script>
let S={},page='首页',cat='全部',q='',selected='XAU',qty='1',limit='',mode='market',find='',admin=location.pathname==='/admin',busy=false;
const $=id=>document.getElementById(id),fmt=n=>n==null||!Number.isFinite(Number(n))?'--':Number(n).toLocaleString('zh-CN',{maximumFractionDigits:4}),money=n=>n==null||!Number.isFinite(Number(n))?'--':Number(n).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2}),esc=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
async function api(path,data){const r=await fetch('/api/'+path,{method:data?'POST':'GET',headers:{'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,cache:'no-store'});const j=await r.json();if(!r.ok)throw Error(j.error||'请求失败');return j}
function toast(t){$('msg').textContent=t;$('msg').style.display='block';setTimeout(()=>$('msg').style.display='none',3500)}
async function act(path,data){if(busy)return;busy=true;try{await api(path,data);await refresh();toast('操作成功')}catch(e){toast(e.message)}finally{busy=false}}
async function refresh(){if(admin){try{S=await api('admin');renderAdmin()}catch(e){renderLogin()}}else{S=await api('state');tickerSync();const id=new URLSearchParams(location.search).get('strategy');if(id&&S.trainers.some(t=>t.id===id)&&!window.strategyLinkOpened){window.strategyLinkOpened=true;activeTrainer=id;page='单日跟单'}render()}}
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
function weekendReference(g,compact=false){
 const link='<a target="_blank" rel="noopener noreferrer" href="'+esc(g.referenceUrl)+'">查看 IG 官方周末参考行情 ›</a>';
 return compact?'<div class="market-mini" style="padding:12px;background:#eef5fc;border-radius:10px;height:auto;min-height:110px"><b>周末独立报价 · IG</b><p class="muted">未接入实时数据流</p>'+link+'</div>':'<div class="notice"><b>IG · '+esc(g.referenceName)+'</b><p>周末差价合约参考市场，报价由 IG 独立提供，不等同于普通交易所期货。具体开休市时间和报价请以 IG 官方页面为准。</p><p>当前未接入授权实时数据流或K线嵌入，不展示伪造外部报价。</p>'+link+'</div>';
}
function externalChart(g){
 if(g.weekend)return weekendReference(g);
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

function weekendHome(){return '<div class="card"><h3>周末商品专区</h3><p class="muted">IG 官方独立周末市场，站内交易未开放。</p>'+S.goods.filter(g=>g.weekend).map(g=>'<div class="row" style="margin:10px 0"><div style="flex:1"><b>'+esc(g.name)+'</b><div class="muted">'+esc(g.referenceName)+'</div></div><button class="alt" onclick="selected=\''+g.code+'\';go(\'交易\')">查看行情 ›</button></div>').join('')+'</div>'}
function tabs(){return '<div class="tabs">'+['全部','贵金属','能源','工业金属','农产品','周末商品'].map(c=>'<button class="'+(cat===c?'':'alt')+'" onclick="cat=\''+c+'\';quotePage=0;render()">'+c+'</button>').join('')+'</div>'}

function marketMini(g){if(g.weekend)return weekendReference(g,true);return '<div class="market-mini" data-mini-symbol="'+marketSymbols[g.code]+'" data-mini-code="'+g.code+'"><div class="muted">参考行情加载中</div></div>'}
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

function quotes(max=99){const rows=S.goods.filter(g=>(cat==='全部'||g.category===cat)&&(g.name+g.code).toLowerCase().includes(q.toLowerCase()));const size=max===99?4:max;const p=max===99?Math.min(quotePage,Math.max(0,Math.ceil(rows.length/size)-1)):0;const list=rows.slice(p*size,p*size+size).map(g=>'<div class="quote market-row"><div class="market-label"><b>'+g.name+'</b><div class="muted">'+esc(g.weekend?'IG · '+g.referenceName:marketSymbols[g.code])+'</div><button class="alt" onclick="selected=\''+g.code+'\';go(\'交易\')">'+(g.weekend?'查看周末商品 ›':'查看K线 ›')+'</button></div>'+marketMini(g)+'</div>').join('')||'<p class="muted">没有符合条件的商品</p>';return list+(max===99&&rows.length>size?'<div class="row" style="padding-top:10px"><button class="alt" '+(p===0?'disabled':'')+' onclick="changeQuotePage(-1)">上一页</button><span class="muted">'+(p+1)+' / '+Math.ceil(rows.length/size)+'</span><button class="alt" '+((p+1)*size>=rows.length?'disabled':'')+' onclick="changeQuotePage(1)">下一页</button></div>':'')}
let strategyGroup='全部',followTab='teacher',manualStrategyId='';
function strategyInfo(t){return '<div style="padding:10px 12px;background:#f4f8fc;border-radius:10px;margin-top:10px"><span class="pill">'+esc(t.group)+'</span><p><b>简介：</b>'+esc(t.description)+'</p><p><b>参考入场条件：</b>'+esc(t.entry)+'</p><p><b>参考退出规则：</b>'+esc(t.exit)+'</p><p class="muted">策略资料仅供阅读，执行及自动信号监测未开放。</p></div>'}
function trainerList(){if(followTab==='teacher')return '<div class="card"><h3>策略员跟投</h3><p class="muted">未开放，暂无已验证策略员。</p></div>';const term=find.trim().toLowerCase();const rows=S.trainers.filter(t=>[t.id,t.name,t.description,t.code,S.goods.find(g=>g.code===t.code)?.name].join(' ').toLowerCase().includes(term)&&(strategyGroup==='全部'||t.group===strategyGroup));return rows.map(t=>'<div class="card strategy-pro"><div class="row"><div class="avatar">'+esc(t.id)+'</div><div style="flex:1"><b>'+esc(t.name)+'</b><div class="muted">'+esc(S.goods.find(g=>g.code===t.code)?.name||t.code)+'</div></div><button class="alt" onclick="follow(\''+t.id+'\')">查看详情</button></div>'+strategyInfo(t)+'</div>').join('')||'<div class="card">没有匹配的策略</div>'}
function followHub(){return '<h2>一键跟投</h2><div class="notice">跟投与策略自动执行未开放；可浏览策略资料及公开行情。</div><div class="card"><div class="grid"><button class="'+(followTab==='teacher'?'':'alt')+'" onclick="setFollowTab(\'teacher\')">策略员跟投</button><button class="'+(followTab==='strategy'?'':'alt')+'" onclick="setFollowTab(\'strategy\')">自主选策略</button></div><input placeholder="搜索策略或商品" value="'+esc(find)+'" oninput="find=this.value;$(\'trainers\').innerHTML=trainerList()">'+(followTab==='strategy'?'<label>策略分类</label><select onchange="strategyGroup=this.value;$(\'trainers\').innerHTML=trainerList()">'+strategyFilters()+'</select>':'')+'</div><div id="trainers">'+trainerList()+'</div>'}
function setFollowTab(tab){followTab=tab;find='';strategyGroup='全部';render()}
function ownStrategy(id){const t=S.trainers.find(x=>x.id===id&&x.kind==='strategy');if(!t)return;manualStrategyId=t.id;selected=t.code;limit='';qty='1';mode='market';go('交易')}
function ownStrategyContext(g){const t=S.trainers.find(x=>x.id===manualStrategyId&&x.code===g.code);return t?'<div class="card strategy-pro"><h3>'+esc(t.name)+'</h3>'+strategyInfo(t)+'</div>':''}
function strategyFilters(){return ['全部','趋势跟随','区间回归','突破交易','仓位与纪律','事件与波动','组合观察'].map(x=>'<option '+(x===strategyGroup?'selected':'')+' value="'+esc(x)+'">'+esc(x)+'</option>').join('')}

const allowedLevels=[1,2,3,5,7,9];
let activeTrainer='',activeSignal=null,followLevel=1,fundDirection='in',fundMethod='第三方流程演练';
function backHead(t,target='我的'){return '<div class="row subhead"><button class="alt" onclick="go(\''+target+'\')">‹ 返回</button><h2>'+esc(t)+'</h2><span style="width:52px"></span></div>'}
function item(label,icon,target,detail=''){return '<button class="menu-item" onclick="go(\''+target+'\')"><span class="menu-ico">'+icon+'</span><span style="flex:1;text-align:left">'+esc(label)+'</span><small>'+esc(detail)+'</small><span>›</span></button>'}
function ledgerPanel(isAdmin=false){const fields=['流水编号','交易时间',...(isAdmin?['会员账号']:[]),'交易商品','账变类型','成交价格','成交数量','账变金额','变动前余额','变动后余额','手续费','关联订单'];return '<div class="card"><div class="row"><h3>'+(isAdmin?'全站账变管理':'账变记录')+'</h3><span class="pill">未开放</span></div><p class="muted">尚未接入交易及资金流水服务，暂无可核验的账变记录。</p><div style="display:flex;flex-wrap:wrap;gap:8px"><input disabled placeholder="'+(isAdmin?'会员账号 / 流水编号':'流水编号 / 订单编号')+'" aria-label="搜索账变"><div class="grid" style="width:100%"><input disabled type="date" aria-label="开始日期"><input disabled type="date" aria-label="结束日期"></div><select disabled aria-label="账变类型"><option>全部账变类型</option><option>买入</option><option>卖出</option><option>跟投</option><option>平仓</option><option>资金冻结</option><option>资金解冻</option><option>手续费</option></select><button class="alt" disabled>查询</button><button class="alt" disabled>导出</button></div><div style="overflow-x:auto;margin-top:14px"><table style="width:100%;border-collapse:collapse;white-space:nowrap;text-align:left;font-size:12px"><thead><tr>'+fields.map(k=>'<th style="padding:10px;border-bottom:1px solid #dce5ee;background:#f4f8fc">'+esc(k)+'</th>').join('')+'</tr></thead><tbody><tr><td colspan="'+fields.length+'" style="padding:22px;text-align:center;color:#74869a">暂无记录 · 服务未开放</td></tr></tbody></table></div><p class="muted">成交账变须以实际成交回报和资金流水为准；未成交委托不能记为成交。</p></div>'}
function myPage(){return '<h2>个人中心</h2><div class="card"><h3>会员账户</h3><p>注册、账户资产、资金管理及订单服务未开放。</p><button class="full" disabled>会员注册未开放</button></div><div class="card"><div class="row"><h3>账变记录</h3><button class="alt" onclick="go(\'账变记录\')">查看 ›</button></div><p class="muted">查询买入、卖出及资金变动记录</p></div><div class="card"><a href="/admin">运营管理入口</a></div>'}
function copyUID(){if(navigator.clipboard)navigator.clipboard.writeText(S.uid).then(()=>toast('已复制练习账号')).catch(()=>toast(S.uid));else toast(S.uid)}
function settingsPage(){const s=S.settings||{};return backHead('设置')+'<div class="notice">以下仅为安全流程演练，不收集身份证、邮箱、手机号、真实密码或钱包地址。</div><div class="card menu">'+item('实名认证（演练）','♢','身份演练',s.identity||'未演练')+item('邮箱（演练）','✉','邮箱演练',s.email||'未演练')+item('手机号码（演练）','☎','手机演练',s.phone||'未演练')+item('设置登录密码（演练）','⚿','登录演练',s.login||'未演练')+item('设置资金密码（演练）','⚿','资金演练',s.funds||'未演练')+item('设置提款地址（演练）','↗','地址演练',s.address||'未演练')+'</div><div class="card menu">'+item('语言','◎','语言','简体中文')+item('用户协议','▤','用户协议')+item('关于我们','ⓘ','关于我们')+'</div><button class="full" onclick="exitPractice()">退出练习会话</button>'}
const settingMap={'身份演练':['identity','实名认证流程','演练身份：SIM-USER（虚构）'],'邮箱演练':['email','邮箱绑定流程','演练邮箱：user@example.invalid'],'手机演练':['phone','手机绑定流程','演练号码：SIM-PHONE（无真实号码）'],'登录演练':['login','登录密码设置流程','使用预置演练步骤，不输入真实密码。'],'资金演练':['funds','资金密码设置流程','使用预置演练步骤，不输入真实密码。'],'地址演练':['address','提款地址设置流程','演练地址：SIM-ADDRESS（不可转账）']};
function settingDemo(p){const d=settingMap[p];return backHead(d[1],'设置')+'<div class="card"><p>'+esc(d[2])+'</p><div class="notice">只保存是否完成教学步骤，不进行真实绑定或认证。</div><button class="full" onclick="finishSetting(\''+d[0]+'\')">完成流程演练</button></div>'}
async function finishSetting(key){if(busy)return;busy=true;try{await api('practice-settings',{key,value:'已完成演练'});S=await api('state');go('设置');toast('演练完成')}catch(e){toast(e.message)}finally{busy=false}}
async function exitPractice(){if(!confirm('退出当前匿名练习会话？退出后将无法找回本次会话。'))return;try{await api('practice-exit',{});location.href='/'}catch(e){toast(e.message)}}
function openFunds(dir){fundDirection=dir;fundMethod='第三方流程演练';go('资金演练页')}
function fundsPage(){const title=fundDirection==='in'?'模拟充值':'模拟提款';return backHead(title)+'<div class="notice">仅用于练习虚拟积分增减，不产生付款、收款或链上转账，不可兑换现金。</div><div class="card"><button class="menu-item" onclick="chooseFundMethod()"><span class="menu-ico">▤</span><span style="flex:1;text-align:left" id="methodlabel">'+esc(fundMethod)+'</span><span>⌄</span></button></div><div class="card"><label>练习金额（虚拟积分）</label><input type="number" id="fund-amount" min="100" max="100000" step="0.01" placeholder="100 - 100000" oninput="fundPreview()"><div class="muted">每次最低100积分 · 可用 '+money(S.balance)+'</div><div class="row quote"><span>预计积分变动</span><b id="fund-preview">0.00</b></div><button class="full" onclick="submitFunds()">确认模拟'+(fundDirection==='in'?'入金':'出金')+'</button></div><div class="card"><h3>重要提示</h3><p>以上方式只代表教学流程。没有银行账户、收款地址、支付二维码或真实资金审核。</p><button class="alt" onclick="go(\''+(fundDirection==='in'?'充值记录':'提款记录')+'\')">查看模拟记录</button></div>'}
function chooseFundMethod(){let d=$('modal');d.className='sheet';d.innerHTML='<div class="row"><h2>选择模拟方式</h2><button class="alt" onclick="closeSheet()">×</button></div>'+['第三方流程演练','数字资产流程演练','线下流程演练','线上流程演练'].map(x=>'<button class="menu-item" onclick="setFundMethod(\''+x+'\')"><span class="menu-ico">▤</span><span style="flex:1;text-align:left">'+x+'</span><span>'+(x===fundMethod?'●':'○')+'</span></button>').join('')+'<div class="menu-item"><span class="menu-ico">⚙</span><span>维护中（示例）</span></div>';d.showModal()}
function closeSheet(){$('modal').close();$('modal').className=''}
function setFundMethod(v){fundMethod=v;$('methodlabel').textContent=v;closeSheet()}
function fundPreview(){$('fund-preview').textContent=(fundDirection==='out'?'-':'+')+money(Math.max(0,Number($('fund-amount').value)||0))}
function submitFunds(){act('practice-funds',{amount:$('fund-amount').value,method:fundMethod,direction:fundDirection})}
function recordPage(p){let h=backHead(p);if(p==='历史订单')return h+'<div class="card">'+(S.orders.map(o=>'<div class="audit"><b>'+esc(o.side)+' '+esc(o.code)+'</b> · '+fmt(o.qty)+' × '+fmt(o.price)+' 积分<br><span class="muted">'+esc(o.time)+' '+esc(o.source)+'</span></div>').join('')||'暂无模拟成交')+'</div>';let f=S.flows.filter(x=>p==='资金记录'||(p==='充值记录'?x.kind.startsWith('模拟入金'):x.kind.startsWith('模拟出金')));return h+'<div class="card">'+(f.map(x=>'<div class="quote row"><div>'+esc(x.kind)+'<div class="muted">'+esc(x.time)+'</div></div><b class="'+(x.amount>=0?'up':'down')+'">'+(x.amount>=0?'+':'')+money(x.amount)+'</b></div>').join('')||'暂无记录')+'</div>'}
function infoPage(p){const copy={'代金券':'暂无可用教学代金券；不发放具有现金价值的优惠券。','客服中心':'本系统为模拟练习。技术问题请联系课程管理员。不要发送密码、身份证或支付资料。','邀请好友':'可分享公开的模拟教学入口，不提供推荐返佣或投资奖励。','语言':'当前版本支持简体中文。','用户协议':'本系统仅用于虚拟积分及交易流程学习。不存在真实资金、投资产品、保证收益或实际交易。外部市场行情仅作参考。','关于我们':'全球商品模拟训练中心 · 教学沙盒。所有积分、交易员和成交记录均为模拟数据。'};return backHead(p,['语言','用户协议','关于我们'].includes(p)?'设置':'我的')+'<div class="card"><p>'+esc(copy[p]||'')+'</p>'+(p==='邀请好友'?'<input readonly value="https://commodity-practice-v1.onrender.com"><button class="alt" onclick="navigator.clipboard.writeText(location.origin).then(()=>toast(\'已复制练习入口\')).catch(()=>toast(\'请复制上方链接\'))">复制练习入口</button>':'')+'</div>'}
function followPage(){const t=S.trainers.find(x=>x.id===activeTrainer);if(!t)return backHead('策略资料','跟投');return backHead('策略资料','跟投')+'<div class="card"><h2>'+esc(t.name)+'</h2>'+strategyInfo(t)+'<button class="alt full" onclick="ownStrategy(\''+t.id+'\')">查看对应商品行情</button><button class="full" disabled>跟投未开放</button></div>'}
function autoPage(t,g){const sig=activeSignal?.id===t.id?activeSignal:null;return backHead(sig?'信号跟单确认':'策略授权','跟投')+'<div class="card"><div class="row"><h2>'+esc(t.name)+'</h2><button class="alt" onclick="shareStrategy(activeTrainer)">分享策略卡片</button></div>'+strategyInfo(t)+(sig?'<div class="notice">当前模拟信号：'+esc(sig.product)+' · '+esc(sig.name)+'<br>模拟买价 '+fmt(sig.buy)+' · 有效至 '+esc(new Date(sig.expires*1000).toLocaleString())+'<br>确认后重新核验信号与报价，有效才模拟成交。</div>':'')+'<p>授权有效期：24小时；最多自动建仓一次。</p></div><div class="card"><p>可用虚拟积分 '+money(S.available)+'</p><label>仓位（已扣除其他跟单和预留）</label><div class="levels">'+allowedLevels.map(n=>'<button class="'+(n===followLevel?'':'alt')+'" '+(n>S.cap?'disabled':'')+' onclick="autoLevel('+n+')">'+n+'成仓</button>').join('')+'</div><label>授权金额（虚拟积分）</label><div class="row"><input id="follow-amount" type="number" min="0.01" step="0.01" value="'+Number(S.levels[followLevel-1]||0).toFixed(2)+'"><button onclick="autoLevel(S.cap)">最大</button></div><label>模拟止损比例 %</label><input id="plan-stop" type="number" value="2" min="0.1" max="20" step="0.1"><label>模拟止盈比例 %</label><input id="plan-target" type="number" value="4" min="0.1" max="50" step="0.1"><p class="muted">比例为示例，可修改；按下一次可用模拟卖价成交，跳价可能超出设定损失。数据不足时等待，不强制成交。</p><label>公开演练码 000000</label><input id="follow-code" maxlength="6" inputmode="numeric"><label style="display:flex;align-items:center;gap:8px"><input id="plan-consent" type="checkbox" style="width:auto">我授权此虚拟积分计划自动建仓与退出，理解其仅为模拟。</label><button class="full" onclick="authorizePlan()">'+(sig?'确认模拟跟投 · 当前信号':'确认授权 · 等待信号')+'</button><button class="alt full" onclick="go(\'我的策略\')">我的策略</button></div>'}
function autoLevel(n){if(!allowedLevels.includes(n)||n>S.cap)return;followLevel=n;$('follow-amount').value=Number(S.levels[n-1]||0).toFixed(2);document.querySelectorAll('.levels button').forEach((b,i)=>b.className=allowedLevels[i]===n?'':'alt')}
async function authorizePlan(){if(busy)return;busy=true;try{await api('plan',{id:activeTrainer,amount:$('follow-amount').value,level:followLevel,stop:$('plan-stop').value,target:$('plan-target').value,code:$('follow-code').value,consent:$('plan-consent').checked,...(activeSignal?.id===activeTrainer?{signalKey:activeSignal.key,quotedBuy:activeSignal.buy}:{})});const immediate=!!activeSignal;activeSignal=null;S=await api('state');go('我的策略');toast(immediate?'模拟信号跟投已成交':'授权成功，等待模拟信号')}catch(e){toast(e.message)}finally{busy=false}}
function shareStrategy(id){
 const t=S.trainers.find(x=>x.id===id&&x.kind==='strategy');if(!t)return;
 const g=S.goods.find(x=>x.code===t.code),url=location.origin+'/?strategy='+encodeURIComponent(id);
 const title=(g?.name||t.code)+' · '+t.name;
 const mode=t.auto?'授权后自动模拟执行':'手动模拟练习';
 const body='【模拟策略卡片】\n'+title+'（'+t.id+'）\n策略类别：'+t.group+'\n策略简介：'+t.description+'\n执行方式：'+mode+'\n练习风险：'+t.risk+'\n仅虚拟积分，无真实资金，不保证收益。\n点击进入专属策略：';
 const d=$('modal');d.className='sheet';d.innerHTML='<div class="row"><h2>分享策略卡片</h2><button class="alt" onclick="closeSheet()">×</button></div><div style="border:1px solid #caa968;border-radius:14px;padding:20px;background:#102742;color:#fff"><div style="color:#e1be74;font-size:12px;letter-spacing:2px">STRATEGY CARD · '+esc(t.id)+'</div><h2 style="margin:14px 0">'+esc(title)+'</h2><p style="color:#d3e4f3">'+esc(t.group)+' · '+esc(mode)+'</p><p>'+esc(t.description)+'</p><p style="color:#e1be74">练习风险：'+esc(t.risk)+'</p><p style="font-size:12px;color:#d3e4f3">虚拟积分 · 模拟练习 · 非真实资金</p><a style="display:block;background:#e1be74;color:#102742;text-align:center;padding:12px;border-radius:8px;text-decoration:none;font-weight:bold" href="'+esc(url)+'">进入专属策略 ›</a></div><label>专属策略链接</label><input id="share-link" readonly value="'+esc(url)+'"><button id="share-native" class="full">发送策略卡片</button><button id="share-copy" class="alt full">复制卡片文案与链接</button><button id="share-image" class="alt full">保存策略卡片图片</button><p class="muted">支持链接预览的聊天软件可自动显示卡片；若聊天软件不生成预览，请发送卡片图片及下方复制的链接。图片本身不能点击跳转。</p>';
 $('share-native').onclick=async()=>{if(navigator.share){try{await navigator.share({title:'模拟策略卡片｜'+title,text:body,url})}catch(e){if(e.name!=='AbortError')copyCard(body+'\n'+url)}}else copyCard(body+'\n'+url)};
 $('share-copy').onclick=()=>copyCard(body+'\n'+url);
 $('share-image').onclick=()=>saveStrategyImage(t,title,mode,url);
 d.showModal();
}
function copyCard(text){if(navigator.clipboard)navigator.clipboard.writeText(text).then(()=>toast('已复制策略卡片文案和链接')).catch(()=>prompt('复制卡片内容',text));else prompt('复制卡片内容',text)}
function saveStrategyImage(t,title,mode,url){
 const c=document.createElement('canvas');c.width=1080;c.height=880;const x=c.getContext('2d');if(!x)return toast('当前浏览器不支持图片导出');
 x.fillStyle='#102742';x.fillRect(0,0,1080,880);x.strokeStyle='#e1be74';x.lineWidth=3;x.strokeRect(24,24,1032,832);
 function line(v,px,py,size,color,bold=false){x.fillStyle=color;x.font=(bold?'bold ':'')+size+'px system-ui, sans-serif';x.fillText(v,px,py)}
 function wrap(v,y,size,color){x.font=size+'px system-ui, sans-serif';let text='';for(const char of Array.from(v)){if(x.measureText(text+char).width>930){line(text,74,y,size,color);y+=size+15;text=char}else text+=char}if(text){line(text,74,y,size,color);y+=size+15}return y}
 line('STRATEGY CARD  ·  '+t.id,74,100,30,'#e1be74',true);
 let y=wrap(title,192,56,'#ffffff');y=wrap(t.group+' · '+mode,y+26,34,'#b9d5ed');y=wrap(t.description,y+26,36,'#ffffff');y=wrap('练习风险：'+t.risk,y+26,32,'#e1be74');
 x.fillStyle='#e1be74';x.fillRect(74,620,932,74);line('点击配套链接进入专属策略',145,670,38,'#102742',true);
 wrap(url,745,25,'#ffffff');line('虚拟积分 · 模拟练习 · 不涉及真实资金',74,828,27,'#b9d5ed');
 c.toBlob(blob=>{if(!blob)return toast('图片导出失败');const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='模拟策略卡-'+t.id+'.png';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)},'image/png')
}
function plansPage(){const labels={waiting:'等待信号',active:'执行中',finished:'已结束',expired:'已到期',cancelled:'已取消'};return backHead('我的策略','跟投')+'<div class="notice">虚拟积分自动模拟；等待计划预留仓位，取消即释放。运行中终止将按当前模拟卖价平仓。服务重启会清除内存练习记录。</div>'+((S.plans||[]).slice().reverse().map(p=>'<div class="card"><div class="row"><b>'+esc(p.name)+'</b><span class="pill">'+esc(labels[p.status]||p.status)+'</span></div><p>授权 '+money(p.amount)+' 积分 · '+p.level+'成仓</p><p>止损 '+p.stop+'% · 止盈 '+p.target+'%</p><p class="muted">'+esc(p.reason)+' · 到期 '+esc(new Date(p.expires*1000).toLocaleString())+'</p>'+(p.realized==null?'':'<p>已实现模拟盈亏 '+money(p.realized)+'</p>')+(['waiting','active'].includes(p.status)?'<button class="alt full" onclick="stopPlan(\''+p.id+'\')">终止计划</button>':'')+'</div>').join('')||'<div class="card">暂无策略授权</div>')}
function stopPlan(id){if(confirm('终止模拟计划？如已建仓，将按当前模拟卖价平仓。'))act('plan-stop',{id})}
function chooseLevel(v){if(!allowedLevels.includes(v)||v>S.cap)return;followLevel=v;const old=$('follow-code').value;render();$('follow-code').value=old;$('follow-amount').value=Number(S.levels[v-1]||0).toFixed(2);followSummary()}
function maxFollow(){followLevel=S.cap;const old=$('follow-code').value;render();$('follow-code').value=old;$('follow-amount').value=Number(S.followMax||0).toFixed(2);followSummary()}
function followSummary(){const n=Number($('follow-amount').value)||0;$('follow-summary').textContent='跟单金额 '+money(n)+' = 虚拟本金 '+money(n)+' + 代金券 0.00'}
async function submitFollow(){if(busy)return;busy=true;try{await api('follow',{id:activeTrainer,amount:$('follow-amount').value,level:followLevel,code:$('follow-code').value});S=await api('state');render();const d=$('modal');d.className='sheet';d.innerHTML='<div class="row"><span></span><button class="alt" onclick="closeSheet()">×</button></div><div class="success-icon">✓</div><h2 style="text-align:center">模拟跟单成功</h2><p class="muted" style="text-align:center">已生成本次模拟跟单订单</p><button class="full" onclick="closeSheet();go(\'首页\')">返回首页</button><button class="alt full" onclick="closeSheet();go(\'持仓\')">查看跟单详情</button>';d.showModal()}catch(e){toast(e.message)}finally{busy=false}}
function memberCaps(){return '<div class="card"><h3>会员模拟仓位上限</h3><p class="muted">默认2成；只修改教学账户可跟投比例，不能修改个人盈亏。</p><input id="cap-search" placeholder="搜索会员练习账号 UID" oninput="showMembers()"><div id="cap-members"></div></div>'}
function showMembers(){const q=($('cap-search').value||'').trim().toUpperCase();$('cap-members').innerHTML=(S.members||[]).filter(m=>m.uid.includes(q)).slice(0,100).map(m=>'<div class="quote row"><div><b>'+esc(m.uid)+'</b><div class="muted">当前 '+m.cap+'成仓</div></div><select style="width:100px" id="cap-'+esc(m.uid)+'">'+allowedLevels.map(n=>'<option value="'+n+'" '+(n===m.cap?'selected':'')+'>'+n+'成</option>').join('')+'</select><button onclick="saveCap(\''+m.uid+'\')">保存</button></div>').join('')||'<p class="muted">没有匹配的练习账号</p>'}
function saveCap(uid){act('cap',{uid,cap:Number($('cap-'+uid).value)})}

let tickerLastSync=0,tickerIndex=0,tickerSignature='',tickerCurrent=null,tickerError=false,tickerRefreshing=false;
function tickerLayout(){const h=document.querySelector('header');if(h)document.documentElement.style.setProperty('--ticker-offset',Math.ceil(h.getBoundingClientRect().height)+'px')}
function updateTicker(){const host=$('signal-ticker');if(!host)return;host.hidden=!!admin;if(admin)return;const home=$('home-ticker-slot');if(page==='首页'&&home){if(host.parentNode!==home)home.appendChild(host);host.classList.add('home-ticker')}else{if(host.parentNode!==document.body)document.body.insertBefore(host,$('app'));host.classList.remove('home-ticker')}tickerLayout();tickerCurrent=null;$('ticker-message').textContent='自动策略信号监测未开放';$('ticker-meta').textContent='公开行情展示已开放';$('ticker-action').textContent='策略资料';$('ticker-action').disabled=!S.trainers;$('ticker-next').hidden=true}
function tickerSync(){tickerLastSync=Date.now();tickerError=false;updateTicker()}
$('ticker-action').onclick=()=>{const x=tickerCurrent;if(x&&Date.now()/1000<x.expires&&!tickerError&&Date.now()-tickerLastSync<=25000)followSignal(x.id,x.key);else if(S?.trainers){activeSignal=null;go('跟投')}};
$('ticker-next').onclick=()=>{tickerIndex++;updateTicker()};
window.addEventListener('resize',tickerLayout);
setInterval(()=>{if(admin||document.hidden)return;tickerIndex++;updateTicker()},12000);
function signalPanel(){
 const signals=S.signals||[];
 return '<div class="card" style="border-top:3px solid #cfac6b"><div class="section-kicker">STRATEGY MONITOR</div><div class="row"><h3>策略信号提醒（模拟）</h3><span class="pill">'+signals.length+' 条有效</span></div><p class="muted">扫描4种已量化策略的对应商品，基于教学模拟报价，不代表真实市场信号。每10秒刷新；需有连续收盘数据。</p>'+(signals.map(x=>'<div style="padding:13px 0;border-top:1px solid #dce5ee"><div class="row"><b>'+esc(x.product)+' · '+esc(x.name)+'</b><span class="pill">条件满足</span></div><p>模拟买价 '+fmt(x.buy)+' 积分/单位</p><p class="muted">信号收盘：'+esc(new Date((x.bar+300)*1000).toLocaleString())+'<br>有效至：'+esc(new Date(x.expires*1000).toLocaleString())+'</p><button class="full" onclick="followSignal(\''+x.id+'\',\''+x.key+'\')">查看仓位 · 确认模拟跟投</button></div>').join('')||'<div class="status-cell"><strong>暂无有效模拟信号</strong><small>等待条件满足或补足连续模拟报价，不强制生成提醒。</small></div>')+'</div>'
}
function readinessPanel(){return '<div class="card"><div class="section-kicker">SERVICE STATUS</div><h3>服务状态</h3><div class="status-grid"><div class="status-cell"><span>商品参考行情</span><strong>'+S.goods.length+'种商品</strong><small>普通商品外部参考，周末商品官方链接</small></div><div class="status-cell"><span>策略服务</span><strong>'+S.trainers.filter(t=>t.kind==='strategy').length+'种模拟策略</strong><small>'+S.trainers.filter(t=>t.auto).length+'种支持自动模拟执行</small></div><div class="status-cell"><span>真实交易通道</span><strong>未开放</strong><small>尚未连接持牌交易商</small></div><div class="status-cell"><span>账户模式</span><strong>虚拟积分</strong><small>非现金资产；记录可能随重启清除</small></div></div></div>'}
function orderTicket(g){return '<div class="card"><div class="row"><h3>交易报价</h3><span class="pill">交易通道未开放</span></div><div class="grid"><div class="status-cell"><span>买入价</span><strong>--</strong></div><div class="status-cell"><span>卖出价</span><strong>--</strong></div></div><p class="muted">未连接交易商，暂无可执行报价。</p></div><div class="card"><h3>订单委托</h3><div class="grid"><button disabled style="background:#16875d;opacity:.55">买入</button><button disabled style="background:#c54646;opacity:.55">卖出</button></div><label>委托类型</label><select disabled><option>市价</option><option>限价</option></select><label>委托价格</label><input disabled placeholder="--"><label>委托数量</label><input disabled placeholder="--"><div class="row" style="margin:12px 0"><span class="muted">可用资金</span><b>--</b></div><button disabled class="full">交易未开放</button></div>'}
function neeqMarket(){return '<div class="banner"><h2>新三板 · 全国股转系统</h2><p>挂牌公司股票及市场指数 · 官方行情入口</p></div><div class="card"><h3>市场行情</h3><div class="grid"><a href="https://www.neeq.com.cn/market_data/market_data_overview.html" target="_blank" rel="noopener noreferrer">市场数据总览 ›</a><a href="https://www.neeq.com.cn/m/nq/quotation.html" target="_blank" rel="noopener noreferrer">挂牌股票行情查询 ›</a><a href="https://www.neeq.com.cn/index/sbcz.html" target="_blank" rel="noopener noreferrer">三板成指走势 ›</a><a href="https://www.neeq.com.cn/market_data/neeq_indices/neeq_activity.html" target="_blank" rel="noopener noreferrer">三板活跃指数 ›</a></div></div><div class="card"><h3>大盘K线</h3><p class="muted">自动行情接口未开放。可查看外部公开日K；内部测试报价不会生成市场K线。</p><div class="grid"><a href="https://www.neeq.com.cn/index/sbcz.html" target="_blank" rel="noopener noreferrer">三板成指 899001 · 官方走势 ›</a><a href="https://xinsanban.eastmoney.com/F10/MarketQuotation/F10TradeStatistics/899001.html" target="_blank" rel="noopener noreferrer">三板成指 · 日K及历史行情 ›</a><a href="https://xinsanban.eastmoney.com/QuoteCenter/899002.html" target="_blank" rel="noopener noreferrer">三板做市 899002 · K线 ›</a><a href="/internal-test">管理员历史K线工作台 ›</a></div></div><div class="card"><h3>股票交易</h3><div class="grid"><div>买入价 <b>--</b></div><div>卖出价 <b>--</b></div><button disabled>买入</button><button disabled>卖出</button></div><p class="muted">真实证券交易未开放。管理员可使用无现金价值的独立测试环境。</p></div>'}
function render(){stopMinis();updateTicker();const a=$('app');$('nav').innerHTML=['首页','行情','新三板','交易','跟投','持仓','我的'].map((p,i)=>'<button class="'+(page===p?'active':'')+'" onclick="go(\''+p+'\')"><b>'+['⌂','▥','▤','⇄','◇','▣','◎'][i]+'</b>'+(p==='跟投'?'一键跟投':p)+'</button>').join('');
let h='';if(page==='首页'){h='<div class="hero"><div>账户资产</div><h1>--</h1><p>账户与交易服务未开放</p></div><div id="home-ticker-slot"></div><div class="card quick"><button disabled>充值未开放</button><button disabled>提现未开放</button><button disabled>订单未开放</button><button onclick="go(\'跟投\')">策略资料</button></div><div class="banner"><h2>全球商品市场</h2><p>公开行情 · 外部参考报价</p></div><div class="card"><h3>大宗商品行情</h3><p class="muted">TradingView 外部参考报价，可能延迟；周末市场见 IG 官方入口。</p>'+tabs()+quotes(4)+'</div>'+weekendHome()+'<div class="card"><div class="row"><div><h3>新三板</h3><p class="muted">全国股转系统 · 股票行情与指数</p></div><button onclick="go(\'新三板\')">查看 ›</button></div></div><div class="card"><div class="row"><div><h3>一键跟投</h3><p class="muted">可浏览策略资料，交易未开放</p></div><button onclick="go(\'跟投\')">查看 ›</button></div></div>'}
else if(page==='新三板'){h=neeqMarket()}
else if(page==='行情'){h='<div class="banner"><h2>大宗商品行情</h2><p>外部报价商参考行情（现货/CFD），可能延迟；点击查看完整蜡烛K线。</p></div><input placeholder="搜索商品 / 代码" value="'+esc(q)+'" oninput="searchQuotes(this.value)">'+tabs()+'<div class="card" id="quotes">'+quotes()+'</div>'}
else if(page==='交易'){const g=S.goods.find(g=>g.code===selected)||S.goods[0];h='<h2>商品交易</h2><label>选择商品</label><select onchange="selected=this.value;manualStrategyId=\'\';render()">'+S.goods.map(g=>'<option value="'+g.code+'" '+(g.code===selected?'selected':'')+'>'+esc(g.name)+' '+esc(g.code)+'</option>').join('')+'</select><div class="card"><h3>'+esc(g.name)+'</h3>'+externalChart(g)+'</div>'+ownStrategyContext(g)+orderTicket(g)}
else if(page==='跟投'){h=followHub()}
else if(page==='持仓'){h='<h2>持仓与订单</h2><div class="card">未开放</div><div class="card"><button class="alt full" onclick="go(\'账变记录\')">查看账变记录 ›</button></div>'}
else if(page==='账变记录'){h=backHead('账变记录')+ledgerPanel()}
else if(page==='单日跟单')h=followPage();
else if(page!=='我的'){h=backHead(page)+'<div class="card">未开放</div>'}
else h=myPage();const ticker=$('signal-ticker');if(ticker&&a.contains(ticker))document.body.insertBefore(ticker,a);a.innerHTML=h;updateTicker();if(page==='交易')mountExternalChart();if(page==='首页'||page==='行情')mountMarketMinis()}
function buy(){toast('交易未开放')}
function closePos(id){if(confirm('按当前公开模拟卖价卖出此持仓？'))act('sell',{id})}
function reset(){if(confirm('清空本练习账户的全部持仓和订单，并恢复初始虚拟积分？'))act('reset',{})}
function follow(id){activeSignal=null;activeTrainer=id;followLevel=1;go('单日跟单')}
function followSignal(id,key){const sig=(S.signals||[]).find(x=>x.id===id&&x.key===key);if(!sig||Date.now()/1000>=sig.expires)return toast('信号已失效，请刷新');activeSignal={...sig};activeTrainer=id;followLevel=1;go('单日跟单')}
function renderLogin(){$('nav').style.display='none';$('app').innerHTML='<div class="card"><h2>运营管理中心</h2><label>管理员口令</label><input id="password" type="password" autocomplete="current-password"><button class="full" onclick="login()">登录</button><p><a href="/">返回前台</a></p></div>'}
async function login(){try{await api('login',{password:$('password').value});await refresh()}catch(e){toast(e.message)}}
function opsDashboard(){
 const r=S.report;if(!r)return '<div class="notice">统计数据暂不可用</div>';
 const m=r.metrics,items=[['当前模拟账户数',m.accounts,false],['今日新建模拟账户',m.todayAccounts,false],['今日模拟跟投人数',m.todayFollowers,false],['保留记录跟投金额',m.followCost,true],['今日跟投金额',m.todayFollowCost,true],['当前模拟持仓成本',m.positionCost,true],['今日模拟充值',m.todayIncoming,true],['今日模拟提款',m.todayOutgoing,true],['模拟可用余额合计',m.balance,true],['模拟资产价值合计',m.equity,true],['保留记录已实现盈亏',m.realized,true],['保留充值提款差额',m.net,true],['人工真实入账','未接入',false],['平台自有真实资金','未接入',false]];
 return '<div class="card"><div class="row"><h3>数据展示板 · 模拟环境</h3><button class="alt" onclick="refresh()">刷新统计</button></div><p class="muted">'+esc(r.scope)+'</p><div class="status-grid">'+items.map(([name,v,c])=>'<div class="status-cell"><span>'+esc(name)+'</span><strong style="font-size:19px">'+(c?money(v)+' 积分':esc(v))+'</strong></div>').join('')+'</div><p class="muted">统计时间 '+esc(r.asOf)+' · 非资金对账报表</p></div><div class="card"><h3>会员明细 · 匿名模拟账户</h3><p class="muted">本系统不采集真实姓名及上级信息。历史金额仅统计当前保留记录。</p><input id="ops-search" placeholder="搜索模拟会员账号" oninput="renderOpsMembers()"><div id="ops-members"></div></div>';
}
function renderOpsMembers(){
 const box=$('ops-members');if(!box)return;
 const q=($('ops-search')?.value||'').trim().toUpperCase();
 const rows=(S.report?.members||[]).filter(x=>x.uid.includes(q));
 box.innerHTML='<div class="muted">共 '+rows.length+' 个模拟账户</div>'+rows.map(x=>'<details class="card" style="box-shadow:none"><summary><b>'+esc(x.uid)+'</b> · '+x.cap+'成仓</summary><div class="status-grid" style="margin-top:10px">'+[['创建时间',x.created||'未记录'],['会员姓名','未采集'],['上级','未采集'],['模拟充值',money(x.incoming)],['模拟提款',money(x.outgoing)],['虚拟余额',money(x.balance)],['模拟资产',money(x.equity)],['跟投金额',money(x.followCost)],['模拟持仓成本',money(x.positionCost)],['已实现模拟盈亏',money(x.realized)],['保留成交数',x.orderCount],['保留计划数',x.planCount]].map(([k,v])=>'<div class="status-cell"><span>'+esc(k)+'</span><strong>'+esc(v)+'</strong></div>').join('')+'</div></details>').join('');
}
function renderAdmin(){$('nav').style.display='none';$('app').className='admin';$('app').innerHTML='<div class="row"><h2>运营管理中心</h2><a href="/internal-test">内部测试交易及账变 ›</a><a href="/">返回前台</a></div><div class="notice">仅公开行情服务已开放；真实会员、资金、交易和信号接口均未开放。历史测试记录与真实业务分开。</div><div class="card"><h3>服务状态</h3><div class="status-grid">'+['会员注册','充值','提现','真实订单','跟单执行','自动信号监测','平台资金对账','会员收益','账变服务'].map(k=>'<div class="status-cell"><span>'+k+'</span><strong>未开放</strong></div>').join('')+'</div></div><div class="card"><h3>商品行情入口</h3>'+S.goods.map(g=>'<p>'+esc(g.name)+' · '+(g.weekend?'IG 官方入口':'TradingView 外部参考')+'</p>').join('')+'</div>'+ledgerPanel(true)+'<details><summary>历史测试环境记录（非真实业务数据）</summary>'+opsDashboard()+'</details><button class="alt" onclick="act(\'logout\',{})">退出后台</button>';renderOpsMembers()}
function adminFields(){let g=S.goods.find(g=>g.code===$('adcode').value);$('adprice').value=g.price;$('adbuy').value=g.buy;$('adsell').value=g.sell}
function saveQuote(){act('quote',{code:$('adcode').value,price:$('adprice').value,buy:$('adbuy').value,sell:$('adsell').value,reason:$('reason').value})}
async function pollSignals(){
 if(admin||busy||document.hidden||tickerRefreshing)return;
 tickerRefreshing=true;
 try{
  const next=await api('state');const prev=S||{};
  const changed=JSON.stringify(next.signals)!==JSON.stringify(prev.signals);
  const fresh=(next.signals||[]).some(x=>!(prev.signals||[]).some(y=>y.key===x.key));
  const stateChanged=JSON.stringify(next.goods)!==JSON.stringify(prev.goods)||next.cap!==prev.cap||JSON.stringify(next.plans)!==JSON.stringify(prev.plans)||next.balance!==prev.balance;
  S=next;tickerSync();
  if(changed&&$('signals-live'))$('signals-live').innerHTML=signalPanel();
  if(fresh&&!$('modal').open)toast('有新的模拟策略信号，请查看顶部播报');
  if(stateChanged&&!$('modal').open){
   if(page==='交易'){const g=S.goods.find(g=>g.code===selected);if(g&&$('sim-buy')&&$('sim-sell')){$('sim-buy').textContent=fmt(g.buy);$('sim-sell').textContent=fmt(g.sell)}}
   else if(page==='持仓'||page==='我的'||page==='我的策略'){render()}
  }
 }catch(e){tickerError=true;updateTicker();if($('signals-live'))$('signals-live').innerHTML='<div class="notice">模拟信号连接暂不可用，请稍后刷新。</div>'}
 finally{tickerRefreshing=false}
}
refresh().catch(e=>{tickerError=true;updateTicker();toast(e.message)});
setInterval(pollSignals,10000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden){updateTicker();pollSignals()}});
</script></body></html>"""

# Private, administrator-only paper trading sandbox; never a brokerage or public cash ledger.
TEST_Q={g['code']:Decimal(str(g['base'])) for g in goods.values()}
NEEQ_TEST='NEEQ-TEST'
NEEQ_BOOK={'buy':Decimal('10.10'),'sell':Decimal('9.90')}
def test_product(code):
 return '新三板虚构测试标的' if code==NEEQ_TEST else goods[code]['name']
TEST_ACCOUNT={'balance':10000000,'positions':[],'ledger':[],'requests':{}}
def test_decimal(value,scale,maximum=Decimal('100000000')):
 try:
  n=Decimal(str(value))
  if not n.is_finite() or n<=0 or n>maximum:raise ValueError('请输入有效正数')
  if n!=n.quantize(scale):raise ValueError('小数位超出允许范围')
  return n.quantize(scale)
 except (InvalidOperation,TypeError):raise ValueError('数值无效')
def test_cents(n):
 return int((n*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def test_display(c):
 return str((Decimal(c)/100).quantize(Decimal('.01')))
def test_price(code,side):
 if code==NEEQ_TEST:return NEEQ_BOOK['buy' if side=='买入' else 'sell']
 return (TEST_Q[code]*(Decimal('1.001') if side=='买入' else Decimal('.999'))).quantize(Decimal('.0001'),rounding=ROUND_HALF_UP)
def test_ledger(side,code,qty,price,amount,source,pos_id,reason='',realized=None):
 a=TEST_ACCOUNT
 if len(a['ledger'])>=5000:raise ValueError('测试流水容量已满；请先导出记录')
 before=a['balance'];after=before+amount
 if after<0:raise ValueError('测试资金不足')
 order_id='T-'+secrets.token_hex(10).upper()
 row=dict(id='L-'+secrets.token_hex(10).upper(),order=order_id,time=stamp(),member='OWNER-TEST',code=code,product=test_product(code),side=side,quantity=str(qty),price=str(price),amount=test_display(amount),before=test_display(before),after=test_display(after),fee='0.00',currency='TEST',source=source,position=pos_id,reason=reason,realized=None if realized is None else test_display(realized))
 a['balance']=after;a['ledger'].insert(0,row)
 return row
def test_buy(code,quantity,limit=None,source='自主测试',target=None,stop=None):
 a=TEST_ACCOUNT
 if len(a['positions'])>=100:raise ValueError('测试持仓上限100笔')
 price=test_price(code,'买入')
 if limit is not None and price>limit:raise ValueError('限价条件不满足，本次未成交、未扣款')
 cost=test_cents(price*quantity)
 if cost<=0 or cost>a['balance']:raise ValueError('测试资金不足或金额过小')
 pos_id='P-'+secrets.token_hex(10).upper()
 row=test_ledger('买入',code,quantity,price,-cost,source,pos_id)
 a['positions'].append(dict(id=pos_id,code=code,quantity=str(quantity),price=str(price),cost=cost,source=source,time=row['time'],target=None if target is None else str(target),stop=None if stop is None else str(stop)))
 return row
def test_sell(pos,limit=None,reason='手动卖出'):
 a=TEST_ACCOUNT
 price=test_price(pos['code'],'卖出')
 if limit is not None and price<limit:raise ValueError('限价条件不满足，本次未成交')
 qty=Decimal(pos['quantity']);proceeds=test_cents(price*qty)
 row=test_ledger('卖出',pos['code'],qty,price,proceeds,pos['source'],pos['id'],reason,proceeds-pos['cost'])
 a['positions'].remove(pos)
 return row
def test_check_stops(code):
 for pos in list(TEST_ACCOUNT['positions']):
  if pos['code']!=code:continue
  ret=(test_price(code,'卖出')/Decimal(pos['price'])-1)*100
  if pos['stop'] is not None and ret<=-Decimal(pos['stop']):test_sell(pos,reason='测试止损')
  elif pos['target'] is not None and ret>=Decimal(pos['target']):test_sell(pos,reason='测试止盈')
def test_snapshot():
 a=TEST_ACCOUNT;positions=[];value=0
 for p in a['positions']:
  mark=test_price(p['code'],'卖出');v=test_cents(mark*Decimal(p['quantity']));value+=v
  positions.append(dict(p,product=test_product(p['code']),mark=str(mark),pnl=test_display(v-p['cost']),cost=test_display(p['cost'])))
 return dict(balance=test_display(a['balance']),equity=test_display(a['balance']+value),positions=positions,ledger=a['ledger'],quotes=[dict(code=k,name=goods[k]['name'],scenario=str(v),buy=str(test_price(k,'买入')),sell=str(test_price(k,'卖出'))) for k,v in TEST_Q.items()],neeq=dict(code=NEEQ_TEST,name=test_product(NEEQ_TEST),buy=str(NEEQ_BOOK['buy']),sell=str(NEEQ_BOOK['sell'])),strategies=public_strategies(),mode='owner_paper_test',realFunds=False)
def test_action(d):
 request=d.get('request')
 if not isinstance(request,str) or not 8<=len(request)<=80:raise ValueError('缺少请求编号')
 a=TEST_ACCOUNT
 if request in a['requests']:return test_snapshot()
 if len(a['requests'])>=10000:raise ValueError('测试请求容量已满')
 action=d.get('action');code=d.get('code')
 if action=='neeq_quote':
  buy=test_decimal(d.get('buy'),Decimal('.01'))
  sell=test_decimal(d.get('sell'),Decimal('.01'))
  if buy<sell:raise ValueError('测试买入价不能低于测试卖出价')
  if len(a['ledger'])+len(a['positions'])>=5000:raise ValueError('流水容量不足')
  NEEQ_BOOK.update(buy=buy,sell=sell)
  test_check_stops(NEEQ_TEST)
 elif action=='quote':
  if code not in TEST_Q:raise ValueError('商品不存在')
  q=test_decimal(d.get('price'),Decimal('.0001'))
  if q<Decimal('.01'):raise ValueError('测试价格不得低于0.01')
  if len(a['ledger'])+len(a['positions'])>=5000:raise ValueError('流水容量不足')
  TEST_Q[code]=q;test_check_stops(code)
 elif action in ('buy','follow'):
  if action=='follow':
   strategy=next((t for t in strategies if t['id']==d.get('strategy')),None)
   if not strategy:raise ValueError('策略不存在')
   code=strategy['code']
  if code not in TEST_Q and code!=NEEQ_TEST:raise ValueError('商品不存在')
  if d.get('confirm') is not True:raise ValueError('请确认测试委托')
  target=test_decimal(d['target'],Decimal('.01'),Decimal('50')) if d.get('target') not in (None,'') else None
  stop=test_decimal(d['stop'],Decimal('.01'),Decimal('20')) if d.get('stop') not in (None,'') else None
  if action=='follow':
   level=d.get('level')
   if type(level) is not int or level not in ALLOWED_LEVELS:raise ValueError('仓位不正确')
   budget=Decimal(a['balance'])/100*level/10
   qty=(budget/test_price(code,'买入')).quantize(Decimal('.000001'),rounding=ROUND_DOWN)
   if qty<=0:raise ValueError('测试资金不足')
   test_buy(code,qty,source='策略测试 '+strategy['id']+' '+strategy['name'],target=target,stop=stop)
  else:
   qty=test_decimal(d.get('quantity'),Decimal('1') if code==NEEQ_TEST else Decimal('.000001'))
   limit=test_decimal(d['limit'],Decimal('.0001')) if d.get('limit') not in (None,'') else None
   test_buy(code,qty,limit=limit,target=target,stop=stop)
 elif action=='sell':
  if d.get('confirm') is not True:raise ValueError('请确认测试卖出')
  pos=next((p for p in a['positions'] if p['id']==d.get('position')),None)
  if not pos:raise ValueError('持仓不存在')
  limit=test_decimal(d['limit'],Decimal('.0001')) if d.get('limit') not in (None,'') else None
  test_sell(pos,limit)
 else:raise ValueError('未知测试操作')
 a['requests'][request]=True
 return test_snapshot()

TEST_HTML=r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>内部测试环境 · 全球商品策略中心</title><style>
*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#18324d;font:15px system-ui,sans-serif}header{background:#132a46;color:white;padding:20px}header div{max-width:1120px;margin:auto}a{color:#245d9b}header a{color:#d5e5fc}main{max-width:1120px;margin:auto;padding:14px}.notice{padding:12px;background:#fff3d9;border:1px solid #e2c17f;border-radius:9px;margin-bottom:14px}.card{background:white;border:1px solid #dce5ee;border-radius:12px;padding:16px;margin-bottom:14px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px}.row{display:flex;flex-wrap:wrap;align-items:center;gap:8px;justify-content:space-between}h2,h3{margin:0 0 12px}label{display:block;font-size:12px;color:#607489;margin:10px 0 4px}input,select,button{font:inherit;padding:10px;border:1px solid #cbd5e1;border-radius:7px;max-width:100%}input,select{width:100%}button{cursor:pointer;color:white;background:#1c4167;border:0}button:disabled{opacity:.5;cursor:not-allowed}.buy{background:#16875d}.sell{background:#bd4545}.muted{font-size:12px;color:#607489}.big{font-size:25px;font-weight:700}.up{color:#16875d}.down{color:#bd4545}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}td,th{padding:10px;border-bottom:1px solid #e4eaf1;text-align:left}th{background:#f4f7fa}.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.tabs button{background:#dce7f3;color:#173759}.tabs button.active{background:#173759;color:white}#msg{min-height:22px;color:#a33;font-weight:600}
</style></head><body><header><div class="row"><strong>全球商品策略中心 · 内部测试环境</strong><a href="/admin">运营后台</a><a href="/">公开行情</a></div></header><main><div class="notice"><b>仅管理员可访问 · TEST 测试资金，无现金价值</b><div>成交只发生在内部测试账本，订单不上市场，不购买真实商品，不接受充值提现。外部行情仅供参考，未接入实时定价 API；下方报价为独立测试场景，可手动调整。数据仅保存在服务器内存，重启会清空。</div></div><div id="msg" role="status"></div><div class="card grid"><div><div class="muted">测试可用资金 (TEST)</div><div class="big" id="balance">--</div></div><div><div class="muted">测试总资产 (TEST)</div><div class="big" id="equity">--</div></div><div><div class="muted">测试持仓笔数</div><div class="big" id="count">--</div></div></div>
<div class="tabs"><button onclick="tab('trade')" id="trade-tab">交易</button><button onclick="tab('neeq')" id="neeq-tab">新三板</button><button onclick="tab('follow')" id="follow-tab">一键跟投</button><button onclick="tab('positions')" id="positions-tab">持仓</button><button onclick="tab('ledger')" id="ledger-tab">账变记录</button></div>
<section id="trade" class="card"><h2>商品交易</h2><label>选择商品</label><select id="product" onchange="quoteView()"></select><div class="grid" style="margin:12px 0"><div><div class="muted">测试买入价</div><div id="bid" class="big up">--</div></div><div><div class="muted">测试卖出价</div><div id="ask" class="big down">--</div></div></div><p><a href="/" target="_blank" rel="noopener">查看外部参考行情与K线（另开页面）</a></p><div class="card"><h3>测试报价场景</h3><label>独立测试中间价（非实时市场报价）</label><input id="scenario" type="number" min=".01" step=".0001"><button style="margin-top:10px" onclick="setQuote()">更新测试场景</button><p class="muted">更新价格后重新计算测试盈亏，并检查已授权止盈止损。</p></div><h3>买入委托</h3><div class="grid"><div><label>委托类型</label><select id="type" onchange="document.getElementById('limit').disabled=this.value==='market'"><option value="market">市价</option><option value="limit">限价（仅即时符合条件时成交）</option></select></div><div><label>委托数量（测试单位）</label><input type="number" id="qty" value="1" min=".000001" step=".000001"></div><div><label>最高买入价</label><input id="limit" type="number" step=".0001" disabled></div><div><label>止盈百分比（可选）</label><input id="target" type="number" min=".01" max="50" step=".01"></div><div><label>止损百分比（可选）</label><input id="stop" type="number" min=".01" max="20" step=".01"></div></div><div class="row" style="margin-top:12px"><button class="buy" onclick="buy()">买入</button><button class="sell" onclick="tab('positions')">卖出 / 平仓</button></div></section>
<section id="neeq" class="card" hidden><h2>新三板 · 内部测试</h2><div class="notice">独立虚构测试标的 NEEQ-TEST，不对应任何真实挂牌股票。下方内部报价不进入全国股转系统，TEST 资金无现金价值。</div><div class="card"><h3>新三板 · 历史市场K线</h3><p class="muted">自动行情接口未开放。此图仅绘制你导入的获准使用的日线 OHLC 数据，不连接内部报价、不自动刷新、不代表已核验实时行情。文件仅在当前浏览器读取，不上传服务器。</p><p><a href="https://www.neeq.com.cn/m/nq/quotation.html" target="_blank" rel="noopener noreferrer">挂牌股票官方行情 ›</a>　<a href="https://www.neeq.com.cn/index/sbcz.html" target="_blank" rel="noopener noreferrer">三板成指 ›</a>　<a href="https://xinsanban.eastmoney.com/F10/MarketQuotation/F10TradeStatistics/899001.html" target="_blank" rel="noopener noreferrer">899001 历史日K ›</a>　<a href="https://xinsanban.eastmoney.com/QuoteCenter/899002.html" target="_blank" rel="noopener noreferrer">899002 三板做市K线 ›</a></p><div class="grid"><div><label>指数或股票代码（6位）</label><input id="market-code" value="899001" maxlength="6" inputmode="numeric"></div><div><label>数据来源（自行填写）</label><input id="market-source" maxlength="100" placeholder="已获许可的行情提供方"></div></div><label>导入 CSV 日线（date,open,high,low,close）</label><input id="market-file" type="file" accept=".csv,text/csv"><div class="row" style="margin-top:10px"><label style="margin:0"><input type="checkbox" id="market-rights" style="width:auto"> 我确认有权使用该行情数据</label><button onclick="importMarket()">读取并绘图</button></div><div id="market-note" class="muted" role="status" style="margin:12px 0">尚未导入行情数据</div><div class="tabs"><button onclick="marketPeriod('day')" id="mp-day" class="active">日K</button><button onclick="marketPeriod('week')" id="mp-week">周K</button><button onclick="marketPeriod('month')" id="mp-month">月K</button></div><div id="market-chart" style="min-height:240px;border:1px solid #dce5ee;border-radius:8px;display:flex;align-items:center;justify-content:center;overflow:hidden"><span class="muted">暂无行情 · 不生成虚构走势</span></div><p class="muted">CSV 第一行必须为 date,open,high,low,close，日期格式 YYYY-MM-DD；按交易日导入，周K、月K由日线聚合。</p></div><div class="card"><h3>独立内部测试报价（TEST/股）</h3><div class="grid"><div><label>测试买入价</label><div class="big up" id="neeq-buy">--</div><input id="neeq-buy-edit" type="number" min=".01" step=".01"></div><div><label>测试卖出价</label><div class="big down" id="neeq-sell">--</div><input id="neeq-sell-edit" type="number" min=".01" step=".01"></div></div><button style="margin-top:12px" onclick="neeqQuote()">更新独立测试报价</button></div><h3>测试订单委托</h3><div class="grid"><div><label>买入数量（整数股）</label><input id="neeq-qty" type="number" step="1" min="1" value="100"></div><div><label>最高限价（留空为市价）</label><input id="neeq-limit" type="number" min=".01" step=".01"></div><div><label>止盈 %（选填）</label><input id="neeq-target" type="number" min=".01" max="50" step=".01"></div><div><label>止损 %（选填）</label><input id="neeq-stop" type="number" min=".01" max="20" step=".01"></div></div><div class="row" style="margin-top:12px"><button class="buy" onclick="neeqBuy()">买入</button><button class="sell" onclick="tab('positions')">卖出 / 平仓</button><button onclick="tab('ledger')">查看账变</button></div></section>
<section id="follow" class="card" hidden><h2>策略跟投测试</h2><p class="muted">选择策略后，按确认的仓位立即进行测试买入；不是自动大盘信号。</p><label>策略</label><select id="strategy"></select><div class="grid"><div><label>可用测试资金仓位</label><select id="level"><option value="1">1成</option><option value="2">2成</option><option value="3">3成</option><option value="5">5成</option><option value="7">7成</option><option value="9">9成</option></select></div><div><label>止盈 (%)</label><input id="ftarget" value="4" type="number" step=".01"></div><div><label>止损 (%)</label><input id="fstop" value="2" type="number" step=".01"></div></div><button class="buy" style="margin-top:12px" onclick="follow()">确认测试跟投</button></section>
<section id="positions" class="card" hidden><h2>当前测试持仓</h2><p class="muted">卖出按当前测试卖价全部平仓，限价不满足则不成交。</p><label>最低卖出价（留空为市价）</label><input id="sellLimit" type="number" step=".0001"><div id="poslist" class="scroll"></div></section>
<section id="ledger" class="card" hidden><div class="row"><h2>账变记录 · 测试流水</h2><button onclick="exportCSV()">导出 CSV</button></div><div class="grid"><div><label>流水号 / 订单号 / 商品</label><input id="search" oninput="ledgerView()"></div><div><label>账变类型</label><select id="side" onchange="ledgerView()"><option value="">全部</option><option>买入</option><option>卖出</option></select></div><div><label>开始日期（UTC）</label><input type="date" id="start" onchange="ledgerView()"></div><div><label>结束日期（UTC）</label><input type="date" id="end" onchange="ledgerView()"></div></div><div id="ledgerlist" class="scroll"></div><p class="muted">每笔测试成交生成独立流水与订单编号、成交数量及价格、变动前后余额和手续费。测试手续费为0，不产生真实资金结算。</p></section></main><script>
const $=id=>document.getElementById(id),esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));let S=null,busy=false,active='trade';
function tab(t){active=t;for(const k of ['trade','neeq','follow','positions','ledger']){$(k).hidden=k!==t;$(k+'-tab').className=k===t?'active':''}if(S){if(t==='ledger')ledgerView();if(t==='positions')posView()}}
async function request(data){const r=await fetch('/api/internal-test',{method:data?'POST':'GET',headers:{'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,cache:'no-store'});if(r.status===401||r.status===403){location.href='/admin';throw Error('请登录管理员账号')}const j=await r.json();if(!r.ok)throw Error(j.error||'请求失败');return j}
function render(){if(!$('product').options.length){$('product').innerHTML=S.quotes.map(q=>'<option value="'+esc(q.code)+'">'+esc(q.name)+' '+esc(q.code)+'</option>').join('');$('strategy').innerHTML=S.strategies.map(t=>'<option value="'+esc(t.id)+'">'+esc(t.id+' '+t.name+' · '+t.code)+'</option>').join('')} $('balance').textContent=S.balance;$('equity').textContent=S.equity;$('count').textContent=S.positions.length;quoteView();neeqView();posView();ledgerView()}
let marketRows=[],marketMeta=null,marketFreq='day';
function marketPeriod(period){marketFreq=period;for(const p of ['day','week','month'])$('mp-'+p).className=p===period?'active':'';renderMarketChart()}
function parseMarket(raw){const lines=raw.replace(/^\uFEFF/,'').trim().split(/\r?\n/);if(lines.length<2||lines.length>5001)throw Error('需要1至5000条日线数据');const fields=lines[0].split(',').map(x=>x.trim().toLowerCase());if(fields.join(',')!=='date,open,high,low,close')throw Error('CSV 表头须为 date,open,high,low,close');const seen=new Set();return lines.slice(1).map((l,i)=>{const c=l.split(',').map(x=>x.trim());if(c.length!==5||!/^\d{4}-\d{2}-\d{2}$/.test(c[0]))throw Error('第'+(i+2)+'行日期或列数有误');const ts=Date.parse(c[0]+'T00:00:00Z');if(!Number.isFinite(ts)||new Date(ts).toISOString().slice(0,10)!==c[0]||ts>Date.now()||seen.has(c[0]))throw Error('第'+(i+2)+'行日期无效、重复或为未来日期');seen.add(c[0]);const v=c.slice(1).map(x=>x===''?NaN:Number(x));if(!v.every(n=>Number.isFinite(n)&&n>0&&n<=1e12)||v[1]<Math.max(v[0],v[2],v[3])||v[2]>Math.min(v[0],v[1],v[3]))throw Error('第'+(i+2)+'行 OHLC 数值无效');return {date:c[0],open:v[0],high:v[1],low:v[2],close:v[3]}}).sort((a,b)=>a.date.localeCompare(b.date))}
async function importMarket(){try{if(!$('market-rights').checked)throw Error('请确认数据使用权');const code=$('market-code').value.trim(),source=$('market-source').value.trim(),file=$('market-file').files[0];if(!/^\d{6}$/.test(code)||!source)throw Error('请输入6位证券代码及数据来源');if(!file||file.size>1048576)throw Error('请选择不超过1MB的 CSV 文件');const rows=parseMarket(await file.text());marketRows=rows;marketMeta={code,source};renderMarketChart()}catch(e){$('market-note').textContent=e.message+'；未替换已有数据'}}
function marketBars(rows,period){if(period==='day')return rows;const groups=new Map();for(const r of rows){const d=new Date(r.date+'T00:00:00Z');d.setUTCDate(d.getUTCDate()-((d.getUTCDay()+6)%7));const k=period==='week'?d.toISOString().slice(0,10):r.date.slice(0,7);const prev=groups.get(k);if(prev){prev.high=Math.max(prev.high,r.high);prev.low=Math.min(prev.low,r.low);prev.close=r.close;prev.date=r.date}else groups.set(k,{...r})}return [...groups.values()]}
function renderMarketChart(){if(!marketRows.length)return;const all=marketBars(marketRows,marketFreq),bars=all.slice(-100),last=bars[bars.length-1];$('market-note').textContent=marketMeta.code+' · 来源（用户提供，未核验）：'+marketMeta.source+' · 数据截至 '+marketRows[marketRows.length-1].date+' · 非实时 · 当前 '+bars.length+' 根K线';const W=840,H=320,L=20,R=90,T=20,B=44,lo=Math.min(...bars.map(b=>b.low)),hi=Math.max(...bars.map(b=>b.high)),pad=Math.max((hi-lo)*.08,hi*.001),bottom=lo-pad,top=hi+pad,plot=W-L-R,dy=H-T-B,step=plot/bars.length,y=v=>T+(top-v)/(top-bottom)*dy,fmt=v=>Number(v.toPrecision(7)).toString();let svg='<svg viewBox="0 0 '+W+' '+H+'" width="100%" role="img" aria-label="用户导入历史行情K线图"><rect width="'+W+'" height="'+H+'" fill="#fff"/>';for(let i=0;i<=4;i++){const v=top-(top-bottom)*i/4,py=y(v);svg+='<line x1="'+L+'" y1="'+py+'" x2="'+(W-R)+'" y2="'+py+'" stroke="#e2e8f0"/><text x="'+(W-R+7)+'" y="'+(py+4)+'" font-size="11" fill="#607489">'+esc(fmt(v))+'</text>'}bars.forEach((b,i)=>{const x=L+step*(i+.5),c=b.close>=b.open?'#cf4141':'#16875d',yy=Math.min(y(b.open),y(b.close)),height=Math.max(1,Math.abs(y(b.open)-y(b.close))),w=Math.max(1,step*.62);svg+='<g><title>'+esc(b.date+' 开 '+b.open+' 高 '+b.high+' 低 '+b.low+' 收 '+b.close)+'</title><line x1="'+x+'" y1="'+y(b.high)+'" x2="'+x+'" y2="'+y(b.low)+'" stroke="'+c+'"/><rect x="'+(x-w/2)+'" y="'+yy+'" width="'+w+'" height="'+height+'" fill="'+c+'"/></g>';if(i===0||i===bars.length-1||i%Math.max(1,Math.ceil(bars.length/5))===0){svg+='<text x="'+x+'" y="'+(H-17)+'" text-anchor="'+(i===0?'start':i===bars.length-1?'end':'middle')+'" font-size="10" fill="#607489">'+esc(b.date.slice(5))+'</text>'}});$('market-chart').innerHTML=svg+'</svg>'}
function neeqView(){if(!S||!S.neeq)return;$('neeq-buy').textContent=S.neeq.buy;$('neeq-sell').textContent=S.neeq.sell;$('neeq-buy-edit').value=S.neeq.buy;$('neeq-sell-edit').value=S.neeq.sell}
function neeqQuote(){if(confirm('确认更新独立测试报价？不会改变官方市场行情。'))action({action:'neeq_quote',buy:$('neeq-buy-edit').value,sell:$('neeq-sell-edit').value})}
function neeqBuy(){if(confirm('确认使用无现金价值的测试资金购买虚构测试标的？'))action({action:'buy',code:S.neeq.code,quantity:$('neeq-qty').value,limit:$('neeq-limit').value,target:$('neeq-target').value,stop:$('neeq-stop').value,confirm:true})}
function quoteView(){if(!S)return;const q=S.quotes.find(q=>q.code===$('product').value);if(!q)return;$('bid').textContent=q.buy;$('ask').textContent=q.sell;$('scenario').value=q.scenario}
async function action(d){if(busy)return;busy=true;$('msg').textContent='';try{d.request=crypto.randomUUID();S=await request(d);render();$('msg').textContent='测试操作已完成'}catch(e){$('msg').textContent=e.message}finally{busy=false}}
function setQuote(){if(confirm('仅更新内部测试报价，不影响公开参考行情。确认？'))action({action:'quote',code:$('product').value,price:$('scenario').value})}
function buy(){if($('type').value==='limit'&&!$('limit').value){$('msg').textContent='请输入限价';return}if(confirm('确认使用无现金价值的测试资金买入？'))action({action:'buy',code:$('product').value,quantity:$('qty').value,limit:$('type').value==='limit'?$('limit').value:null,target:$('target').value,stop:$('stop').value,confirm:true})}
function follow(){if(confirm('确认按选定仓位执行测试买入？不会提交市场订单。'))action({action:'follow',strategy:$('strategy').value,level:Number($('level').value),target:$('ftarget').value,stop:$('fstop').value,confirm:true})}
function sell(id){if(confirm('确认按测试报价卖出全部该笔持仓？'))action({action:'sell',position:id,limit:$('sellLimit').value,confirm:true})}
function table(headers,rows){return '<table><thead><tr>'+headers.map(k=>'<th>'+esc(k)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table>'}
function posView(){const rows=S.positions.map(p=>'<tr>'+[p.product,p.quantity,p.price,p.mark,p.cost].map(x=>'<td>'+esc(x)+'</td>').join('')+'<td class="'+(Number(p.pnl)>=0?'up':'down')+'">'+esc(p.pnl)+'</td><td>'+esc(p.source)+'</td><td>'+esc(p.target??'--')+' / '+esc(p.stop??'--')+'</td><td><button class="sell" onclick="sell(\''+esc(p.id)+'\')">卖出</button></td></tr>');$('poslist').innerHTML=rows.length?table(['商品','数量','买入价','测试卖价','成本','浮动盈亏','来源','止盈/止损%','操作'],rows):'<p class="muted">暂无测试持仓</p>'}
const keys=['id','time','member','product','side','price','quantity','amount','before','after','fee','order','source','reason','realized','currency'];const headers=['流水编号','时间 UTC','测试账号','商品','类型','成交价','数量','账变金额','变动前','变动后','手续费','关联订单','来源','原因','已实现盈亏','单位'];
function filtered(){const q=$('search').value.trim().toLowerCase(),side=$('side').value,start=$('start').value,end=$('end').value;return S.ledger.filter(r=>(!q||[r.id,r.order,r.product,r.source].join(' ').toLowerCase().includes(q))&&(!side||r.side===side)&&(!start||r.time.slice(0,10)>=start)&&(!end||r.time.slice(0,10)<=end))}
function ledgerView(){const rows=filtered().map(r=>'<tr>'+keys.map(k=>'<td'+(k==='amount'?' class="'+(Number(r[k])>=0?'up':'down')+'"':'')+'>'+esc(r[k]??'--')+'</td>').join('')+'</tr>');$('ledgerlist').innerHTML=rows.length?table(headers,rows):'<p class="muted">暂无测试流水</p>'}
function exportCSV(){const quote=v=>'"'+String(v??'').replace(/"/g,'""')+'"';const rows=[headers,...filtered().map(r=>keys.map(k=>r[k]))];const b=new Blob(['\uFEFF'+rows.map(r=>r.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});const u=URL.createObjectURL(b);const a=document.createElement('a');a.href=u;a.download='内部测试账变记录.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
request().then(j=>{S=j;render();tab('trade')}).catch(e=>$('msg').textContent=e.message);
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
    return self.send_json(public_state())
   if path=='/api/internal-test':
    if not self.authorized():return self.send_json({'error':'请登录管理员'},401)
    return self.send_json(test_snapshot())
   if path=='/internal-test':
    if not self.authorized():
     self.send_response(303);self.send_header('Location','/admin');self.send_header('Cache-Control','no-store');self.end_headers();return
    data=TEST_HTML.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
   if path=='/api/admin':
    if not self.authorized():return self.send_json({'error':'请登录'},401)
    return self.send_json(dict(goods=list(goods.values()),trainers=trainers,accounts=len(sessions),members=[dict(uid=a['uid'],cap=a['cap']) for a in sessions.values()],report=admin_report(),orderCount=sum(len(a['orders']) for a in sessions.values()),audit=audit))
  if path.startswith('/strategy-card/') and path.endswith('.png'):
   sid=path[len('/strategy-card/'):-4]
   if not any(t['id']==sid for t in strategies):return self.send_json({'error':'Not found'},404)
   data=share_png(sid);self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Cache-Control','public, max-age=86400');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
  if path not in ('/','/admin'):return self.send_json({'error':'Not found'},404)
  sid=parse_qs(urlparse(self.path).query).get('strategy',[''])[0] if path=='/' else ''
  t=next((t for t in strategies if t['id']==sid),None)
  data=(HTML.replace('<title>全球商品策略中心｜公开行情</title>',share_metadata(t),1) if t else HTML).encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def do_POST(self):
  path=urlparse(self.path).path
  try:
   if 'application/json' not in self.headers.get('Content-Type',''):return self.send_json({'error':'JSON required'},415)
   length=int(self.headers.get('Content-Length','0'))
   if length>10000 or length<0:return self.send_json({'error':'请求过大'},413)
   d=json.loads(self.rfile.read(length));assert isinstance(d,dict)
   with lock:
    if path=='/api/internal-test':
     if not self.authorized():return self.send_json({'error':'请登录管理员'},401)
     return self.send_json(test_action(d))
    if path not in ('/api/login','/api/logout'):return self.send_json({'error':'该功能未开放'},403)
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
     if member is None or type(cap) is not int or cap not in ALLOWED_LEVELS:raise ValueError('请选择有效练习账号与1、2、3、5、7、9成仓上限')
     member['cap']=cap
     return self.send_json({'ok':True})
    if path not in ('/api/buy','/api/sell','/api/follow','/api/reset','/api/practice-funds','/api/practice-settings','/api/practice-exit','/api/plan','/api/plan-stop'):return self.send_json({'error':'Not found'},404)
    a,c=self.session()
    run_plans(a)
    if path=='/api/plan':
     t=next(t for t in strategies if t['id']==d.get('id'))
     if not t['auto']:raise ValueError('该策略尚未开放自动执行，请手动练习')
     amount=round(num(d['amount']),2);level=d.get('level');stop=num(d['stop']);target=num(d['target'])
     if type(level) is not int or level not in ALLOWED_LEVELS or level>a['cap']:raise ValueError('超出账号模拟仓位权限')
     if str(d.get('code',''))!='000000' or d.get('consent') is not True:raise ValueError('请确认授权并输入公开演练码')
     if not .1<=stop<=20 or not .1<=target<=50:raise ValueError('模拟止损范围0.1–20%，止盈范围0.1–50%')
     if amount<.01 or amount>follow_amount(a,level)+1e-8:raise ValueError('可用仓位不足')
     plans=a.setdefault('plans',[])
     if sum(p['status'] in ('waiting','active') for p in plans)>=10:raise ValueError('最多10个运行中的模拟计划')
     if any(p['strategy']==t['id'] and p['status'] in ('waiting','active') for p in plans):raise ValueError('此策略已有运行中的计划')
     now=time.time();sig=None
     if d.get('signalKey') is not None:
      sig=current_signal(t,now)
      if not sig or sig['key']!=d['signalKey']:raise ValueError('模拟信号已失效，请返回刷新后重新选择')
      if any(p.get('signalKey')==sig['key'] for p in plans):raise ValueError('此模拟信号已执行，请勿重复提交')
      if num(d.get('quotedBuy'))!=sig['buy']:raise ValueError('模拟买价已变动，请返回刷新并确认新报价')
      if sig['sell']/sig['buy']-1<=-stop/100:raise ValueError('当前模拟价差已达到止损限制')
      if len(a['positions'])>=100:raise ValueError('持仓数量已达练习上限')
     plans[:]=[p for p in plans if p['status'] in ('waiting','active')]+[p for p in plans if p['status'] not in ('waiting','active')][-89:]
     plan=dict(id=secrets.token_hex(8),strategy=t['id'],name=t['name'],code=t['code'],level=level,amount=amount,stop=stop,target=target,status='waiting',created=now,expires=now+86400,reason='等待授权后的新收盘信号')
     if sig:
      price=sig['buy'];qty=amount/price
      pos=dict(id=secrets.token_hex(8),code=t['code'],price=price,qty=qty,source=t['name'],time=stamp(),follow=True,plan=plan['id'])
      a['balance']-=amount;a['positions'].append(pos);a['orders'].insert(0,dict(pos,side='买入'));del a['orders'][200:]
      flow(a,'模拟信号跟单建仓',-amount);plan.update(status='active',position=pos['id'],line=sig['line'],lastBar=sig['bar'],signalKey=sig['key'],entered=stamp(),reason='本人确认有效模拟信号')
     plans.append(plan)
     return self.send_json({'ok':True},cookie=c)
    if path=='/api/plan-stop':
     p=next(p for p in a.get('plans',[]) if p['id']==d.get('id'))
     if p['status']=='waiting':p.update(status='cancelled',reason='本人取消',ended=stamp())
     elif p['status']=='active':
      pos=next(x for x in a['positions'] if x['id']==p['position']);plan_close(a,p,pos,'本人终止计划')
     else:raise ValueError('计划已经结束')
     return self.send_json({'ok':True},cookie=c)
    if path=='/api/reset':
     uid,cap,created=a['uid'],a['cap'],a.get('created');a.clear();a.update(new_account(uid,cap));a['created']=created or a['created'];return self.send_json({'ok':True},cookie=c)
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
      if amount>available(a):raise ValueError('可用模拟积分不足（已扣除策略预留）')
      a['balance']-=amount;flow(a,'模拟出金 · '+method,-amount)
     else:raise ValueError('无效方向')
     return self.send_json({'ok':True},cookie=c)
    if path=='/api/sell':
     p=next((p for p in a['positions'] if p['id']==d.get('id')),None)
     if not p:raise ValueError('持仓不存在')
     price=goods[p['code']]['sell'];a['balance']+=price*p['qty'];a['positions'].remove(p);order=dict(p,price=price,side='卖出',time=stamp(),realized=round((price-p['price'])*p['qty'],2));flow(a,'模拟卖出',price*p['qty'])
     for plan in a.get('plans',[]):
      if plan.get('position')==p['id'] and plan['status']=='active':plan.update(status='finished',reason='本人手动平仓',realized=order['realized'],ended=stamp())
    else:
     if len(a['positions'])>=100:raise ValueError('持仓数量已达练习上限')
     source='自主练习';is_follow=False
     if path=='/api/follow':
      t=next(t for t in trainers if t['id']==d['id']);g=goods[t['code']]
      amount=round(num(d['amount']),2);level=d.get('level')
      if type(level) is not int or (level not in ALLOWED_LEVELS or level>a['cap']):raise ValueError('超出账号模拟仓位权限')
      if str(d.get('code',''))!='000000':raise ValueError('请输入页面公开演练码000000')
      if amount>follow_amount(a,level)+1e-8:raise ValueError('超出当前可跟投积分')
      qty=amount/g['buy'];source=t['name'];is_follow=True
     else:
      g=goods[d['code']];qty=num(d['qty'])
      if d.get('limit') is not None and num(d['limit'])<g['buy']:raise ValueError('限价低于当前买价，本次未成交')
     price=g['buy'];cost=price*qty
     if cost>available(a)+1e-8 or cost<0.01:raise ValueError('虚拟积分不足或订单金额太小')
     a['balance']-=cost;p=dict(id=secrets.token_hex(8),code=g['code'],price=price,qty=qty,source=source,time=stamp(),follow=is_follow);a['positions'].append(p);order=dict(p,side='买入');flow(a,'模拟跟投' if is_follow else '模拟买入',-cost)
    a['orders'].insert(0,order);del a['orders'][200:]
    return self.send_json({'ok':True},cookie=c)
  except (ValueError,KeyError,TypeError,AssertionError,StopIteration,OverflowError) as e:return self.send_json({'error':str(e) if isinstance(e,ValueError) else '参数无效'},400)
if __name__=='__main__':
 ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
