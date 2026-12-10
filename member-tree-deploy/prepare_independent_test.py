"""Build the independent V22 demo from the original deploy archive.
The original production branch, database and services are not touched."""
from pathlib import Path
import re, subprocess, shutil, py_compile

root = Path("member-tree")
html = root / "static/index.html"
js = root / "static/app.js"
server = root / "app.py"
s = html.read_text(encoding="utf-8")
for view in ("academy", "list", "table"):
    s, n = re.subn(r'<button\b[^>]*\bdata-view="' + view + r'"[^>]*>.*?</button>', "", s, flags=re.S)
    assert n == 1, (view, n)
s = s.replace("会员树状系统 · V21实时报表与树状图", "会员树状统计系统 · V22独立测试版")
s = s.replace("会员树状统计系统 · 数据报表V22版", "会员树状统计系统 · V22独立测试版")
s = s.replace("8位管理员独立登录 · 共享会员数据库", "独立测试账户 · 100条虚构会员数据")
s = s.replace("8位管理员使用各自原有账号及密码登录。", "本系统仅用于功能测试，会员姓名、账号及金额均为虚构。")
s = s.replace("8位管理员独立登录 · 后端共享数据 · 支持精准定位", "独立测试环境 · 模拟数据 · 支持精准定位")
s = s.replace("数据来自当前服务后端；请定期下载加密备份。", "TEST · 所有初始记录均为模拟数据，不与正式站同步。")
s = s.replace("导出全部正式数据和日志", "导出独立测试数据和日志")
s = s.replace('<div class="app hidden"', '<div class="app hidden"')
assert "独立测试版" in s and all('data-view="'+v+'"' not in s for v in ("academy", "list", "table"))
html.write_text(s, encoding="utf-8")

j = js.read_text(encoding="utf-8")
needle = "function render(){"
assert j.count(needle) == 1
j = j.replace(needle, needle + "if(['academy','list','table'].includes(view))view='tree';", 1)
# Remove the removed screens from the view routing without changing retained screens.
for clause in ("view==='academy'?renderAcademy():", "view==='list'?renderList():", "view==='table'?renderDataTable():"):
    assert clause in j, clause
    j = j.replace(clause, "", 1)
j = j.replace("list:'会员列表',", "").replace("table:'表格数据',", "").replace("academy:'磐石AI学院',", "")
js.write_text(j, encoding="utf-8")

p = server.read_text(encoding="utf-8")
assert "from academy import register_academy" in p and "register_academy(app,engine,require,utc_now)" in p
p = p.replace("from academy import register_academy", "# Academy disabled in independent test")
p = p.replace("register_academy(app,engine,require,utc_now)", "# Academy routes disabled")
server.write_text(p, encoding="utf-8")
(root / "academy.py").unlink(missing_ok=True)
py_compile.compile(str(server), doraise=True)
if shutil.which("node"):
    subprocess.run(["node", "--check", str(js)], check=True)
print("V22 test patch: removed 3 navigation modules, disabled removed routes, retained original tree code.")


# V22 independent test: custom percentage alert, no meal/loan rosters.
s = html.read_text(encoding="utf-8")
s, n = re.subn(r'<button\b[^>]*\bid="mealTreeBtn"[^>]*>.*?</button>', '', s, flags=re.S)
assert n == 1, ("mealTreeBtn", n)
old = 'title="仓位告警：5000仓位超过7500；10000仓位超过15000；点击查看建议放款及到期天数"'
assert old in s
s = s.replace(old, 'title="按本人建仓资金百分比告警，余额严格超过告警线时标记"')
button = r'(<button\b[^>]*\bid="positionAlarmBtn"[^>]*>.*?</button>)'
field = '<label id="positionRatioWrap" class="position-ratio-wrap hidden">告警线 <input id="positionRatioInput" type="number" min="0.01" max="10000" step="0.01" value="120" inputmode="decimal" aria-label="仓位告警线百分比">%</label>'
s,n = re.subn(button, lambda m: m.group(1)+field, s, flags=re.S)
assert n == 1
html.write_text(s,encoding="utf-8")
style = root / "static/style.css"
with style.open("a",encoding="utf-8") as f:
    f.write("\n.position-ratio-wrap{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;font-weight:600;border:1px solid #cbd5e1;border-radius:8px;padding:4px 9px;background:#fff;color:#334155;font-size:13px}.position-ratio-wrap.hidden{display:none!important}.position-ratio-wrap input{width:78px;min-width:0;border:1px solid #cbd5e1;border-radius:5px;padding:5px 6px;font-size:14px;color:#0f172a;background:#fff}.v22-loan-trigger,.v12-meal-open,.v12-meal-switch{display:none!important}\n")

j = js.read_text(encoding="utf-8")
j = j.replace("if(['academy','list','table'].includes(view))view='tree';","if(['academy','list','table','meal'].includes(view))view='tree';")
j = j.replace("view==='meal'?v12MealRenderPage():","").replace("meal:'加餐名单',","")
j = j.replace("updateOverviewReport();v12MealSyncTop();","updateOverviewReport();")
j = j.replace("if(v12MealMarkersOn)v12MealDecorateCard(card,x);","").replace("if(v12MealMarkersOn)v12MealDecorateSvg(group,m,cardW,cardH);","")
old = "el('mealTreeBtn').classList.toggle('hidden',!['tree','branch'].includes(view));el('mealTreeBtn').textContent=v12MealMarkersOn?'关闭加餐标记':'🍱 显示加餐标记';el('mealTreeBtn').setAttribute('aria-pressed',String(v12MealMarkersOn));"
assert old in j
j = j.replace(old, "")
old = "el('mealTreeBtn').onclick=()=>{v12MealMarkersOn=!v12MealMarkersOn;render()};"
assert old in j
j = j.replace(old,"")
old = "b.append(label,newer,withdraw,week,month,dormant,loan,meal,follow,prev,pick,next,yesterday,today,info,details,note);"
assert old in j
j = j.replace(old,"b.append(label,newer,withdraw,week,month,dormant,follow,prev,pick,next,yesterday,today,info,details,note);")
# Keep no-op guards for internal code references; removed rosters cannot open.
for name in ("v12MealOpen", "v22LoanOpen"):
    old = "function "+name+"(){"
    assert old in j
    j = j.replace(old,old+"return;")
# Percentage is a per-browser display preference, not a modification of any member's capital.
pos = """let positionAlarmRatio=120;
try{const v=Number(localStorage.getItem('v22-demo-position-ratio'));if(Number.isFinite(v)&&v>=0.01&&v<=10000)positionAlarmRatio=v}catch(e){}
function v29Position(m){
 const stake=Number(m.stake_cents||0),balance=Number(m.balance_cents||0);
 const bp=Math.round(positionAlarmRatio*100);
 const trigger=stake>0&&Number.isFinite(stake)?Math.floor(stake*bp/10000):0;
 const active=stake>0&&Number.isFinite(stake)&&Number.isFinite(balance)&&balance>trigger;
 return {active,cents:active?balance-trigger:0,threshold:trigger,trigger,clear:trigger,started_on:'',overdue_days:0,remaining_days:0};
}
function applyPositionAlarmRatio(){
 const elRatio=el('positionRatioInput'),value=Number(elRatio.value);
 if(!Number.isFinite(value)||value<0.01||value>10000){
  elRatio.value=positionAlarmRatio;showToast('请输入0.01至10000之间的百分比');return;
 }
 positionAlarmRatio=Math.round(value*100)/100;elRatio.value=positionAlarmRatio;
 try{localStorage.setItem('v22-demo-position-ratio',String(positionAlarmRatio))}catch(e){}
 positionAlarmOn=true;hideCompactTooltip();render();
 showToast('仓位告警线已设为建仓资金的 '+positionAlarmRatio+'%');
}
function togglePositionAlarm(){
 positionAlarmOn=!positionAlarmOn;hideCompactTooltip();render();
 showToast(positionAlarmOn?'仓位告警已开启：超过建仓资金的 '+positionAlarmRatio+'% 时告警':'仓位告警已关闭');
}
"""
j,n = re.subn(r'function v29Position\(m\)\{.*?(?=function v29TeamStats\(m\))',lambda _:pos,j,flags=re.S)
assert n == 1
old = "el('positionAlarmBtn').setAttribute('aria-pressed',String(positionAlarmOn));"
assert old in j
j = j.replace(old,old+"el('positionRatioWrap').classList.toggle('hidden',!['tree','branch'].includes(view));if(document.activeElement!==el('positionRatioInput'))el('positionRatioInput').value=positionAlarmRatio;")
old = "el('positionAlarmBtn').onclick=togglePositionAlarm;"
assert old in j
j = j.replace(old,old+"el('positionRatioInput').onchange=applyPositionAlarmRatio;el('positionRatioInput').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();e.currentTarget.blur();}};")
# Replace old alert deadline/suggested-disbursement UI with the actual threshold.
j = j.replace("'建议放款 '+money(notice.cents,true)","'超告警线 '+money(notice.cents,true)")
j = j.replace("'建议放款 '+money(warn.cents,true)","'超告警线 '+money(warn.cents,true)")
j = j.replace("'告警后3天内处理；余额降至解除线自动移出。列表只供核对，不自动放款。'","'告警线：本人建仓资金 × '+positionAlarmRatio+'%；余额严格超过时标记，降至告警线及以下自动解除。'")
j = j.replace("'建议放款 '+money(w.cents,true)","'超告警线 '+money(w.cents,true)")
j,n = re.subn(r"btn\.append\(mk\('small','v33-alarm-time'\+\(over\?' overdue':''\),\s*over\?'已超期'\+w\.overdue_days\+'天':\('剩余'\+w\.remaining_days\+'天 · 告警日 '\+\(w\.started_on\|\|'今日'\)\)\)\);", "btn.append(mk('small','v33-alarm-time','告警线 '+money(w.trigger,true)));",j)
assert n == 1, ("old alert countdown",n)
assert "balance>trigger" in j and "positionRatioInput" in j
assert "dormant,loan,meal,follow" not in j
js.write_text(j,encoding="utf-8")

# Execute the real threshold function with boundary values in Node.
if shutil.which("node"):
    subprocess.run(["node","--check",str(js)],check=True)
    f = re.search(r"function v29Position\(m\)\{.*?\n\}",j,re.S).group(0)
    check = "const assert=require('node:assert/strict');let positionAlarmRatio=120;\n"+f+"""
const alarm=(s,b)=>v29Position({stake_cents:s*100,balance_cents:b*100});
assert.equal(alarm(10000,12000).active,false);
assert.equal(alarm(10000,12000.01).active,true);
assert.equal(alarm(5000,6000).active,false);
assert.equal(alarm(5000,6000.01).active,true);
assert.equal(alarm(5000,5999).active,false);
assert.equal(alarm(0,1000).active,false);
positionAlarmRatio=130;
assert.equal(alarm(10000,13000).active,false);
assert.equal(alarm(10000,13001).active,true);
assert.equal(alarm(6800,8841).active,true);
assert.equal(alarm(6800,8840).active,false);
console.log('VERIFIED custom percentage alerts: 10 boundary tests passed; 120% and 130% and arbitrary positive stake.');
"""
    subprocess.run(["node","-e",check],check=True)
print("VERIFIED roster buttons removed; editable percentage threshold and tree/branch highlighting integrated.")
