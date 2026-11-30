"""Test Beijing-date manual topup aggregation, exclusions, undo and no-double-count.

Runs only against a temporary local SQLite test database.
"""
import json
import os
import pathlib
import sys
import tempfile
from sqlalchemy import text

with tempfile.TemporaryDirectory() as tmp:
    os.environ["DATABASE_URL"]="sqlite:///"+str(pathlib.Path(tmp)/"today-topups.db")
    os.environ["ENABLE_MIDNIGHT_WORKER"]="0"
    os.environ["SESSION_SECRET"]="temporary-test-secret"
    sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
    import app
    app.db_init()
    members=[
        ("old","OLDER","2026-09-01",700000),
        ("new","TODAY","2026-11-30",300000),
        ("deleted","GONE","2026-09-01",500000),
    ]
    with app.engine.begin() as db:
        for mid,account,joined,stake in members:
            db.execute(text("""INSERT INTO members(id,account,joined_on,stake_cents,
                     created_at,updated_at,deleted)
                     VALUES (:id,:account,:day,:stake,:day,:day,:deleted)"""),
                {"id":mid,"account":account,"day":joined,"stake":stake,
                 "deleted":int(mid=="deleted")})
        def add(action_id,member_id,amount,ts,undone=0):
            change=[{"id":member_id,"account":member_id,
                     "before":{"topup_cents":0},
                     "after":{"topup_cents":amount}}]
            db.execute(text("""INSERT INTO undo_actions
                    (id,operator,event,label,changes_json,created_at,undone)
                    VALUES (:id,'test','topup','add',:payload,:created,:undone)"""),
                {"id":action_id,"payload":json.dumps(change),
                 "created":ts,"undone":undone})
        # Previous Beijing day, should be excluded.
        add("previous","old",100000,"2026-11-29T15:59:59.000000+00:00")
        # 00:05 Beijing on Nov 30, should be included.
        add("early","old",500000,"2026-11-29T16:05:00.000000+00:00")
        add("later","old",200000,"2026-11-30T06:20:00.000000+00:00")
        # New member's topup counted separately from their 3000 initial stake.
        add("newer","new",500000,"2026-11-30T07:21:00.000000+00:00")
        # Undo must not inflate inflow.
        add("reversed","old",750000,"2026-11-30T08:00:00.000000+00:00",1)
        # Soft-deleted member cannot appear in the active chart.
        add("gone","deleted",900000,"2026-11-30T09:00:00.000000+00:00")
        add("last","old",300000,"2026-11-30T15:59:59.000000+00:00")
        # Exactly midnight Beijing Dec 1 belongs only to Dec 1.
        add("tomorrow","old",400000,"2026-11-30T16:00:00.000000+00:00")

    with app.engine.connect() as db:
        rows=app.active_rows(db)
        amounts=app.current_day_topups(db,"2026-11-30",(row["id"] for row in rows))
    assert amounts=={"old":1000000,"new":500000},amounts
    # New member started with 3000 and added 5000: 8000 in total, not 13000.
    derived,_=app.sums(rows)
    original_new=sum(r["base_stake_cents"] for r in derived if r["joined_on"]=="2026-11-30")
    daily_topup=sum(amounts.values())
    assert original_new==300000
    assert daily_topup==1500000
    assert original_new+daily_topup==1800000
    with app.engine.connect() as db:
        forday=app.current_day_topups(db,"2026-12-01",("old","new"))
    assert forday=={"old":400000},forday
    print("DAILY TOPUP TESTS PASS: Beijing day, multiple deposits, reversed transactions, new member, deleted member, no duplicate sum")
