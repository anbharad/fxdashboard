from datetime import datetime,timezone
from fxdashboard import scheduled as S
from fxdashboard.storage import Store
def dt(s):return datetime.fromisoformat(s)
def test_berlin_dst():
    assert S.slots(dt("2026-12-07T06:00:00+00:00"))[0]["slot"]=="eu_morning"
    assert S.slots(dt("2026-07-07T05:00:00+00:00"))[0]["slot"]=="eu_morning"
def test_us_dst_and_holiday():
    assert S.slots(dt("2026-12-07T14:00:00+00:00"))[0]["slot"]=="us_premarket"
    assert S.slots(dt("2026-03-16T13:00:00+00:00"))[0]["slot"]=="us_premarket"
    assert S.slots(dt("2026-12-25T14:00:00+00:00"))==[]
    assert S.slots(dt("2026-12-07T14:30:00+00:00"))==[]
    assert S.slots(dt("2026-12-06T06:00:00+00:00"))==[]
def test_idempotent_slots(tmp_path):
    db=Store.sqlite(tmp_path/"s.db");db.init()
    p={"report_id":"2026-12-04:eu_morning","completed_utc":"2026-12-04T06:05:00+00:00"}
    assert db.scheduled_put(p["report_id"],p)
    assert not db.scheduled_put(p["report_id"],{**p,"other":1})
    assert db.scheduled_read(p["report_id"])==p
    assert len(db.scheduled_list())==1
    db.close()
def test_compare_missing():
    a={"slot":{"slot":"eu_morning","local_date":"2026-12-04"},"application_version":"x","currency":{"effective_weights":{"PRICE":1},"scores":[{"currency":"EUR","Combined":None}]}}
    b={"slot":{"slot":"us_premarket","local_date":"2026-12-04"},"application_version":"x","currency":{"effective_weights":{"PRICE":1},"scores":[{"currency":"EUR","Combined":1}]}}
    assert S.compare(a,b)[0]["change"] is None
