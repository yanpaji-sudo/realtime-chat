"""V22 platform integration. Read-only source; isolated local reporting cache.
Run after prepare_independent_test.py; never run on the production V22 database."""
import os, re, time, uuid, threading, logging, json
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo
from sqlalchemy import create_engine, text
from fastapi.responses import JSONResponse

ROOT = Path(__file__).resolve().parent
source_url = os.environ.get("PLATFORM_DATABASE_URL", "")
cache = Path(os.environ.get("V22_CACHE_FILE", str(ROOT / "platform-read-cache.db"))).resolve()
if not source_url:
    raise RuntimeError("PLATFORM_DATABASE_URL is required (read-only platform account)")
if not os.environ.get("SESSION_SECRET") or not os.environ.get("VIEWER_PASSWORD_HASH"):
    raise RuntimeError("Configure SESSION_SECRET and VIEWER_PASSWORD_HASH before startup")
os.environ["DATABASE_URL"] = "sqlite:///" + str(cache)
os.environ["ENABLE_MIDNIGHT_WORKER"] = "0"
import app as v22
app = v22.app
if source_url.startswith("postgres://"):
    source_url = "postgresql+psycopg://" + source_url[len("postgres://"):]
elif source_url.startswith("postgresql://"):
    source_url = source_url.replace("postgresql://", "postgresql+psycopg://", 1)
elif source_url.startswith("mysql://"):
    source_url = source_url.replace("mysql://", "mysql+pymysql://", 1)
if not source_url.startswith(("postgresql+psycopg://","mysql+pymysql://","sqlite:///")):
    raise RuntimeError("Supported source: PostgreSQL, MySQL, or SQLite read-only URI")
source = create_engine(source_url, pool_pre_ping=True, hide_parameters=True)
if source.dialect.name == "sqlite":
    from sqlalchemy import event
    @event.listens_for(source,"connect")
    def sqlite_readonly(conn, record):
        conn.execute("PRAGMA query_only=ON")
view = os.environ.get("PLATFORM_MEMBER_VIEW","v22_member_snapshot")
if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?",view):
    raise RuntimeError("Invalid PLATFORM_MEMBER_VIEW identifier")
interval = max(5, int(os.environ.get("PLATFORM_SYNC_SECONDS","10")))
fields = "account, real_name, parent_account, registered_at, balance, total_deposit, total_withdrawal, today_deposit, today_withdrawal"
state = {"last_success":None,"status":"not_synced","count":None}
lock = threading.Lock()
log = logging.getLogger("v22.platform")

def amount(value):
    if value is None:
        raise ValueError("Money field must not be null")
    d = Decimal(str(value))
    if not d.is_finite() or d < 0 or d > Decimal("9000000000000") or d*100 != (d*100).to_integral_value():
        raise ValueError("Invalid non-negative money amount or more than two decimal places")
    return int(d*100)

def day_of(value):
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(ZoneInfo("Asia/Shanghai"))
        return value.date().isoformat()
    return date.fromisoformat(str(value)[:10]).isoformat()

def validate(records):
    by = {}
    for raw in records:
        a = str(raw["account"] or "").strip()
        name = str(raw["real_name"] or "").strip()
        if not a or not name or a in by:
            raise ValueError("Blank account/name or duplicate account")
        parent = str(raw["parent_account"] or "").strip() or None
        row = {"a":a,"r":name,"parent":parent,"j":day_of(raw["registered_at"]),
               "b":amount(raw["balance"]),"s":amount(raw["total_deposit"]),
               "w":amount(raw["total_withdrawal"]),"td":amount(raw["today_deposit"]),
               "tw":amount(raw["today_withdrawal"])}
        if row["td"] > row["s"] or row["tw"] > row["w"]:
            raise ValueError("Daily amounts exceed their cumulative totals")
        by[a] = row
    done = set()
    for a in by:
        path = set()
        cur = a
        while cur and cur not in done:
            if cur not in by or cur in path:
                raise ValueError("Missing parent or cycle in snapshot")
            path.add(cur)
            cur = by[cur]["parent"]
        done.update(path)
    return by

def mid(a):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,"v22-platform-member:"+a))

def setup_cache():
    v22.db_init()
    with v22.engine.begin() as db:
        db.execute(text("""CREATE TABLE IF NOT EXISTS platform_daily_deposits (
          member_id TEXT NOT NULL, business_day TEXT NOT NULL, cents BIGINT NOT NULL,
          PRIMARY KEY(member_id,business_day))"""))
        db.execute(text("""CREATE TABLE IF NOT EXISTS platform_sync_meta (
          name TEXT PRIMARY KEY, value TEXT NOT NULL)"""))

def sync_once():
    with lock:
        day = v22.current_day()
        with source.connect() as connection:
            if source.dialect.name in ("postgresql","mysql"):
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            rows = connection.execute(text("SELECT "+fields+" FROM "+view)).mappings().all()
        data = validate(rows)
        if day != v22.current_day():
            raise ValueError("Snapshot crossed Beijing midnight; retry next cycle")
        if not data:
            raise ValueError("Empty source snapshot rejected; preserve last good cache")
        now = v22.utc_now()
        with v22.engine.begin() as db:
            # Source totals ALREADY include today's transactions. Never add today's amount again.
            existing = {r["account"]:r["id"] for r in db.execute(text("SELECT account,id FROM members")).mappings()}
            if existing and len(data) < len(existing)*0.5 and os.environ.get("ALLOW_LARGE_MEMBER_DROP")!="1":
                raise ValueError("Large member-count drop rejected; inspect source view")
            ids = {a:existing.get(a,mid(a)) for a in data}
            # Parent assignment is a second pass, so arbitrary source row order is safe.
            for a,r in data.items():
                values = {**r,"id":ids[a],"day":day,"now":now}
                db.execute(text("""INSERT INTO members
                  (id,account,joined_on,parent_id,balance_cents,total_withdraw_cents,
                   daily_withdraw_cents,stake_cents,topup_cents,daily_withdraw_on,remark,deleted,created_at,updated_at)
                  VALUES (:id,:a,:j,NULL,:b,:w,:tw,:s,0,:day,:r,0,:now,:now)
                  ON CONFLICT(account) DO UPDATE SET joined_on=excluded.joined_on,
                  balance_cents=excluded.balance_cents,total_withdraw_cents=excluded.total_withdraw_cents,
                  daily_withdraw_cents=excluded.daily_withdraw_cents,stake_cents=excluded.stake_cents,
                  topup_cents=0,daily_withdraw_on=excluded.daily_withdraw_on,remark=excluded.remark,
                  deleted=0,updated_at=excluded.updated_at"""),values)
            for a,r in data.items():
                member = ids[a]
                db.execute(text("UPDATE members SET parent_id=:p WHERE id=:m"),{"p":ids[r["parent"]] if r["parent"] else None,"m":member})
                v22.set_daily_ledger(db,member,day,r["tw"])
                # Mark the daily withdrawal as credited to avoid legacy midnight settlement double-counting.
                db.execute(text("""INSERT INTO daily_withdraw_credit(member_id,business_day,credited_cents,settled_at)
                  VALUES (:m,:d,:w,:t) ON CONFLICT(member_id,business_day)
                  DO UPDATE SET credited_cents=excluded.credited_cents,settled_at=excluded.settled_at"""),
                  {"m":member,"d":day,"w":r["tw"],"t":now})
                db.execute(text("""INSERT INTO platform_daily_deposits(member_id,business_day,cents)
                  VALUES (:m,:d,:v) ON CONFLICT(member_id,business_day) DO UPDATE SET cents=excluded.cents"""),
                  {"m":member,"d":day,"v":r["td"]})
            for a,member in existing.items():
                if a not in data:
                    db.execute(text("UPDATE members SET deleted=1 WHERE id=:m"),{"m":member})
            db.execute(text("""INSERT INTO daily_import_days(business_day,recorded_at) VALUES (:d,:t)
              ON CONFLICT(business_day) DO UPDATE SET recorded_at=excluded.recorded_at"""),{"d":day,"t":now})
            db.execute(text("""INSERT INTO platform_sync_meta(name,value) VALUES ('last_success',:t)
              ON CONFLICT(name) DO UPDATE SET value=excluded.value"""),{"t":now})
            v22.settle_past_days(db,day)
            v22.store_live_report_snapshots(db,v22.report_rows_today(db,day))
        state.update(last_success=now,status="ok",count=len(data))

original_active_rows = v22.active_rows
def active_rows(db):
    rows = original_active_rows(db)
    day = v22.current_day()
    deposits = {r["member_id"]:r["cents"] for r in db.execute(text(
        "SELECT member_id,cents FROM platform_daily_deposits WHERE business_day=:d"),{"d":day}).mappings()}
    for r in rows:
        r["today_deposit_cents"] = int(deposits.get(r["id"],0))
    return rows
v22.active_rows = active_rows

def current_day_topups(db,day,active_ids):
    # Legacy frontend's 'topup' slot is used only for today's deposits by existing members.
    allowed=set(active_ids)
    rows=db.execute(text("""SELECT d.member_id,d.cents FROM platform_daily_deposits d
      JOIN members m ON m.id=d.member_id WHERE d.business_day=:d AND m.joined_on<>:d"""),{"d":day}).mappings()
    return {r["member_id"]:int(r["cents"]) for r in rows if r["member_id"] in allowed}
v22.current_day_topups = current_day_topups

original_report = v22.report_rows_today
def report_rows_today(db,day):
    result=original_report(db,day)
    rows,_=v22.sums(active_rows(db))
    for r in result.values():
        r["new_stake_cents"]=0
    for r in rows:
        value=int(r.get("today_deposit_cents",0))
        group=r["group_account"]
        if group in result and group!=v22.REPORT_ALL:
            result[group]["new_stake_cents"]+=value
        result[v22.REPORT_ALL]["new_stake_cents"]+=value
    return result
v22.report_rows_today=report_rows_today

def worker():
    while True:
        try:
            sync_once()
        except Exception as e:
            state["status"]="stale"
            log.warning("Platform snapshot failed (%s); last valid data retained",type(e).__name__)
        time.sleep(interval)

@app.on_event("startup")
def start_sync():
    setup_cache()
    try:
        sync_once()
    except Exception as e:
        state["status"]="stale"
        log.warning("Initial platform sync failed (%s)",type(e).__name__)
    threading.Thread(target=worker,daemon=True,name="platform-read-sync").start()

@app.middleware("http")
async def platform_readonly(request,call_next):
    # No member edits, manual uploads, restores, or writebacks from this viewer.
    if request.method not in ("GET","HEAD","OPTIONS") and request.url.path not in ("/api/login","/api/logout"):
        return JSONResponse({"detail":"平台数据只读，由数据库自动同步"},status_code=403)
    if request.url.path in ("/api/tree","/api/reports") and state["last_success"] is None:
        return JSONResponse({"detail":"平台尚未成功同步，请检查数据库连接"},status_code=503)
    response=await call_next(request)
    response.headers["X-V22-Platform-Sync"]=state["status"]
    return response

@app.get("/api/platform-sync-status")
def sync_status(request: v22.Request):
    v22.require(request)
    return dict(state)
