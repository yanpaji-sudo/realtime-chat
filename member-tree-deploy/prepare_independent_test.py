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
