"""Isolated smoke test for V22 cumulative manual topups; never touches live storage."""
import os, sys, pathlib, tempfile
from fastapi import HTTPException
from sqlalchemy import text

with tempfile.TemporaryDirectory() as temp_dir:
    os.environ['DATABASE_URL']='sqlite:///'+str(pathlib.Path(temp_dir)/'test-v22-topup.db')
    os.environ['ENABLE_MIDNIGHT_WORKER']='0'
    os.environ['SESSION_SECRET']='local-unit-testing-only-secret'
    sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
    import app
    app.db_init()
    with app.engine.begin() as db:
        db.execute(text("""INSERT INTO members (id,account,joined_on,parent_id,stake_cents,
        total_withdraw_cents,remark,created_at,updated_at)
        VALUES ('root','TOPUPROOT','2026-11-01',NULL,1000000,0,'root','2026-11-01','2026-11-01')"""))
        db.execute(text("""INSERT INTO members (id,account,joined_on,parent_id,stake_cents,
        total_withdraw_cents,remark,created_at,updated_at)
        VALUES ('member','TOPUPUSER','2026-11-02','root',300000,100000,'test','2026-11-02','2026-11-02')"""))
    def view():
        with app.engine.connect() as db:
            rows,totals=app.sums(app.active_rows(db))
        return {r['id']:r for r in rows},totals

    before,totals=view()
    assert before['member']['base_stake_cents']==300000
    assert before['member']['stake_cents']==300000
    assert before['member']['profit_cents']==200000
    assert before['member']['topup_cents']==0
    assert totals['stake_cents']==1300000

    # An unauthenticated action cannot increment anything.
    class Anonymous:
        cookies={}
        headers={}
    try:
        app.add_member_topup('member',app.MemberTopupIn(amount='5000',expected_revision=1),Anonymous())
        raise AssertionError('Unauthorized topup was accepted')
    except HTTPException as error:
        assert error.status_code in (401,403)

    original_require=app.require
    original_capture=app.capture_current_report
    app.require=lambda req,role='viewer',mutation=False:({'username':'smoke-admin','role':'admin'} if role=='admin' and mutation else None)
    app.capture_current_report=lambda db:None
    try:
        result=app.add_member_topup('member',app.MemberTopupIn(amount='5000',expected_revision=1),None)
        assert result['topup_added_cents']==500000
        assert result['topup_total_cents']==500000
        assert result['stake_cents']==800000
        assert result['profit_cents']==700000
        after,totals=view()
        member=after['member'];root=after['root']
        assert member['base_stake_cents']==300000
        assert member['topup_cents']==500000
        assert member['stake_cents']==800000
        assert member['profit_cents']==700000
        assert root['subtree_stake_cents']==1800000
        assert root['subtree_profit_cents']==1700000
        assert root['subtree_topup_cents']==500000
        assert totals['stake_cents']==1800000
        assert totals['topup_cents']==500000
        with app.engine.connect() as db:
            raw=db.execute(text("SELECT stake_cents,topup_cents,total_withdraw_cents,revision FROM members WHERE id='member'")).mappings().one()
            assert raw['stake_cents']==300000, 'base stake changed unexpectedly'
            assert raw['topup_cents']==500000
            assert raw['total_withdraw_cents']==100000
            assert raw['revision']==2
            event=db.execute(text("SELECT event FROM audit_logs WHERE event='topup'")).scalar()
            assert event=='topup'
            undo=db.execute(text("SELECT event FROM undo_actions WHERE event='topup'")).scalar()
            assert undo=='topup'
        # Stale same-revision retry cannot add another 5000.
        try:
            app.add_member_topup('member',app.MemberTopupIn(amount='5000',expected_revision=1),None)
            raise AssertionError('duplicate topup should conflict')
        except HTTPException as error:
            assert error.status_code==409
        for value in ('-5000','0','2.001'):
            try:
                app.add_member_topup('member',app.MemberTopupIn(amount=value,expected_revision=2),None)
                raise AssertionError('bad topup amount '+value)
            except HTTPException as error:
                assert error.status_code==400
        with app.engine.connect() as db:
            assert db.execute(text("SELECT topup_cents FROM members WHERE id='member'")).scalar()==500000
        # Subsequent authorized topups accumulate only the incremental amount.
        again=app.add_member_topup('member',app.MemberTopupIn(amount='250',expected_revision=2),None)
        assert again['topup_total_cents']==525000
        assert again['stake_cents']==825000
        assert again['profit_cents']==725000
        # Editing the original base is independent of the already saved topup.
        with app.engine.begin() as db:
            db.execute(text("UPDATE members SET stake_cents=400000,revision=revision+1 WHERE id='member'"))
        changed,_=view()
        assert changed['member']['base_stake_cents']==400000
        assert changed['member']['topup_cents']==525000
        assert changed['member']['stake_cents']==925000
        assert changed['member']['profit_cents']==825000
    finally:
        app.require=original_require
        app.capture_current_report=original_capture
print('TOPUP TESTS PASS: auth, audit, snapshot, 3000+5000=8000, descendant totals, optimistic locking, no double count')
