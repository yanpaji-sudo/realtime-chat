"""Standalone test service: a private SQLite DB seeded with 100 fictional members."""
import os, sys, secrets, json, random, uuid
from pathlib import Path
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parent
VERIFY = "--verify" in sys.argv
DB = ROOT / ("v22-verify-only.db" if VERIFY else "v22-demo-only.db")
if VERIFY:
    DB.unlink(missing_ok=True)
os.environ["DATABASE_URL"] = "sqlite:///" + str(DB)
os.environ["SESSION_SECRET"] = secrets.token_urlsafe(48)
os.environ["ADMIN04_PASSWORD_HASH"] = ""
os.environ["ADMIN_PASSWORD_HASH"] = ""
os.environ["ADMIN_USERS_JSON"] = json.dumps({"testadmin":os.environ.get("TEST_ADMIN_HASH","")})
os.environ["VIEWER_PASSWORD_HASH"] = os.environ.get("TEST_VIEWER_HASH","")
if VERIFY:
    os.environ["ENABLE_MIDNIGHT_WORKER"] = "0"

import app as module
from sqlalchemy import text

app = module.app
module.db_init()

surnames = "王 李 张 刘 陈 杨 黄 赵 吴 周 徐 孙 马 朱 胡 林 郭 何 高 罗 郑 梁 谢 宋 唐 许 韩 邓 曹 彭 曾 萧 田 董 袁 潘 于 蒋 蔡 余 苏 叶 吕 魏 程 丁 沈 姚 卢 姜".split()
given = "明远 嘉宁 思雨 子轩 文杰 静怡 浩然 佳慧 俊宇 晓琳 宇航 欣妍 志诚 诗涵 佳明 梦琪 凯文 雅婷 泽宇 晓彤 瑞雪 昊天 欣怡 雨桐 亦辰 嘉伟 舒婷 俊杰 子涵 明哲 佳颖 志强 雅雯 思远 梓晨 若宁 天宇 文静 佳乐 浩宇 美玲 绍文 俊峰 芷晴 欣然 旭东 晓峰 雨薇 宏达 安琪".split()
prefixes = "wang li zhang liu chen yang huang zhao wu zhou xu sun ma zhu hu lin guo he gao luo zheng liang xie song tang xu han deng cao peng zeng xiao tian dong yuan pan yu jiang cai yu su ye lv wei cheng ding shen yao lu jiang".split()
assert len(surnames)==len(prefixes)
rng = random.Random(221210)
pairs = rng.sample([(i, g) for i in range(len(surnames)) for g in given], 100)
ids = [str(uuid.uuid5(uuid.NAMESPACE_URL, "isolated-v22-demo-20261210:"+str(i))) for i in range(100)]
accounts = [f"T{prefixes[ix]}{rng.randrange(10000,99999)}" for ix, _ in pairs]
# Guarantee unique account values, even in a collision.
seen = set()
for i,a in enumerate(accounts):
    while a in seen: a = f"T{prefixes[pairs[i][0]]}{rng.randrange(10000,99999)}"
    accounts[i] = a
    seen.add(a)
today = date.fromisoformat(module.current_day())
with module.engine.begin() as db:
    total = db.execute(text("SELECT COUNT(*) FROM members")).scalar()
    if total == 0:
        for i,(ix,g) in enumerate(pairs):
            parent = None if i==0 else ids[(i-1)//5]
            joined = (today - timedelta(days=185 - (i*185)//99)).isoformat()
            balance = rng.randint(45,22000)*100 if i%13 else 0
            stake = rng.choice([3000,5000,6800,10000,15000,20000])*100
            withdrawn = rng.randint(0,8500)*100
            daily = rng.choice([0,0,0,0,50,120,300,500])*100 if balance else 0
            db.execute(text("""INSERT INTO members
              (id,account,joined_on,parent_id,balance_cents,total_withdraw_cents,daily_withdraw_cents,
               stake_cents,topup_cents,daily_withdraw_on,remark,created_at,updated_at)
              VALUES (:id,:a,:j,:p,:b,:w,:d,:s,0,:day,:r,:t,:t)"""),
              {"id":ids[i],"a":accounts[i],"j":joined,"p":parent,"b":balance,"w":withdrawn+daily,
               "d":daily,"s":stake,"day":today.isoformat(),"r":surnames[ix]+g,"t":module.utc_now()})
        total = db.execute(text("SELECT COUNT(*) FROM members")).scalar()
        assert total == 100

if VERIFY:
    from fastapi.testclient import TestClient
    pwd = secrets.token_urlsafe(20)
    module.ADMIN_USERS = {"testadmin": module.hash_pw(pwd)}
    module.VIEWER_HASH = module.hash_pw(secrets.token_urlsafe(20))
    with TestClient(app,base_url="https://testserver") as client:
        login = client.post("/api/login",json={"role":"admin","username":"testadmin","password":pwd})
        assert login.status_code==200, login.text[:150]
        response = client.get("/api/tree")
        assert response.status_code==200, response.text[:200]
        rows = response.json()["members"]
        assert len(rows)==100, len(rows)
        assert len({r["account"] for r in rows})==100
        assert len({r["remark"] for r in rows})==100
        rowids = {r["id"] for r in rows}
        assert sum(r["parent_id"] is None for r in rows)==1
        assert all(r["parent_id"] is None or r["parent_id"] in rowids for r in rows)
        page = client.get("/")
        assert page.status_code==200
        assert all('data-view="'+v+'"' not in page.text for v in ("academy","list","table"))
        assert all('data-view="'+v+'"' in page.text for v in ("tree","branch","ranking","report"))
        assert "独立测试版" in page.text
        assert client.get("/api/academy/stats").status_code==404
        assert client.get("/static/app.js").status_code==200
    module.engine.dispose()
    DB.unlink(missing_ok=True)
    print("VERIFIED: 100 unique fictional names/accounts; parent links valid; test login/tree HTTP 200; academy/list/table absent; retained tree/branch/ranking/report navigation.")
