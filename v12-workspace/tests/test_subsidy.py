"""Smoke-test isolated subsidy date registration without touching any live data."""
import os
import pathlib
import sys
import tempfile
from fastapi import HTTPException
from sqlalchemy import text

tmp=tempfile.TemporaryDirectory()
os.environ['DATABASE_URL']='sqlite:///'+str(pathlib.Path(tmp.name)/'meal-test.db')
os.environ['ENABLE_MIDNIGHT_WORKER']='0'
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent))
import types
academy_stub=types.ModuleType('academy')
academy_stub.register_academy=lambda *args,**kwargs: None
sys.modules['academy']=academy_stub
import app

app.db_init()
with app.engine.begin() as db:
    db.execute(text("""INSERT INTO members (id,account,joined_on,remark,stake_cents,
        created_at,updated_at) VALUES ('member-1','TEST123','2026-10-01','before',100000,
        '2026-10-01','2026-10-01')"""))
with app.engine.connect() as db:
    baseline=dict(db.execute(text("SELECT account,stake_cents,remark,total_withdraw_cents FROM members WHERE id='member-1'")).mappings().one())

# Enforce auth: no login cookie must fail before any database write.
class Unauthenticated:
    cookies={}
    headers={}
try:
    app.update_meal_subsidy_date('member-1',app.MealSubsidyDateIn(subsidy_day='2026-11-28'),Unauthenticated())
    raise AssertionError('Unauthenticated writes must fail')
except HTTPException as e:
    assert e.status_code in (401,403)

real_require=app.require
app.require=lambda req,role='viewer',mutation=False:({'role':'admin','username':'test-admin'} if role=='admin' and mutation else None)
result=app.update_meal_subsidy_date('member-1',app.MealSubsidyDateIn(subsidy_day='2026-11-28'),None)
assert result['ok'] and result['subsidy_day']=='2026-11-28'
with app.engine.connect() as db:
    saved=db.execute(text("SELECT subsidy_day FROM meal_subsidy_dates WHERE member_id='member-1'")).scalar()
    actual=dict(db.execute(text("SELECT account,stake_cents,remark,total_withdraw_cents FROM members WHERE id='member-1'")).mappings().one())
assert saved=='2026-11-28'
assert actual==baseline, 'Separate date registry must never modify member records'
try:
    app.update_meal_subsidy_date('member-1',app.MealSubsidyDateIn(subsidy_day='2026-02-30'),None)
    raise AssertionError('Invalid calendar date must fail')
except HTTPException as e:
    assert e.status_code==400
result=app.update_meal_subsidy_date('member-1',app.MealSubsidyDateIn(subsidy_day=''),None)
assert result['subsidy_day']==''
with app.engine.connect() as db:
    assert db.execute(text("SELECT COUNT(*) FROM meal_subsidy_dates WHERE member_id='member-1'")).scalar()==0
app.require=real_require
print('Subsidy registry smoke test passed: access control, date persistence, calendar validation, financial isolation')
