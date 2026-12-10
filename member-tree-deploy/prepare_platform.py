"""Prepare original V22 frontend for read-only DB connection."""
from pathlib import Path
import re, shutil, subprocess
root=Path("member-tree")
html=root/"static/index.html"
js=root/"static/app.js"
h=html.read_text(encoding="utf-8")
h=h.replace("V22独立测试版","V22平台数据库对接版")
h=h.replace("独立测试账户 · 100条虚构会员数据","平台数据库 · 只读自动同步")
h=h.replace("本系统仅用于功能测试，会员姓名、账号及金额均为虚构。","本系统仅供授权人员查看，数据来自平台数据库。")
h=h.replace("独立测试环境 · 模拟数据 · 支持精准定位","平台数据库 · 自动同步 · 支持精准定位")
h=h.replace("TEST · 所有初始记录均为模拟数据，不与正式站同步。","平台数据只读，不允许通过树状图修改平台资金。")
h=h.replace("建仓资金","累计充值").replace("今日补仓","老会员今日充值")
# Remove navigation to manual import and hide all legacy admin data mutations.
h=re.sub(r'<button\b[^>]*\bdata-view="import"[^>]*>.*?</button>',"",h,flags=re.S)
h=h.replace("</head>",'<link rel="stylesheet" href="/static/platform-readonly.css"></head>')
html.write_text(h,encoding="utf-8")
(root/"static/platform-readonly.css").write_text("""
#addButton,#undoButton,#testRestoreBtn,#seedButton,[data-view="import"]{display:none!important}
""",encoding="utf-8")
j=js.read_text(encoding="utf-8")
old="sumNew=todays.reduce((s,r)=>s+Number(r.base_stake_cents??r.stake_cents??0),0)"
assert old in j
j=j.replace(old,"sumNew=todays.reduce((s,r)=>s+Number(r.today_deposit_cents||0),0)")
# Keep the former base_stake field for cumulative calculations, but use actual
# today_deposit_cents for new-member daily summaries.
j=j.replace("建仓资金","累计充值").replace("今日补仓","老会员今日充值")
# Disable manual import navigation and edits at the UI layer; the server also
# rejects all mutation routes.
j=j.replace("if(['academy','list','table','meal'].includes(view))view='tree';","if(['academy','list','table','meal','import'].includes(view))view='tree';")
j=j.replace("view==='import'?importPanel():","")
# Use a new browser preference namespace, preserving the 120% default.
j=j.replace("v22-demo-position-ratio","v22-platform-position-ratio")
js.write_text(j,encoding="utf-8")
if shutil.which("node"):
    subprocess.run(["node","--check",str(js)],check=True)
shutil.copyfile("member-tree-deploy/platform_db_launcher.py",root/"platform_db_launcher.py")
print("V22 DB integration: cumulative deposits as stake, read-only synchronization, no import menu.")
