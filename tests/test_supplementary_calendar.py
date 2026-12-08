import json
from datetime import datetime,timezone
import pytest
from fxdashboard import supplementary_calendar as S
NOW=datetime(2026,12,8,20,19,38,tzinfo=timezone.utc)
def raw(**changes):
    e={"ts":1796842800,"time":"2026-12-09T19:00:00Z","currency":"USD","impact":"high","title":"Fed Interest Rate Decision","id":"fed-1","status":"scheduled","confidence":"official"}
    e.update(changes)
    return json.dumps({"generated_at":"2026-12-08T20:19:38Z","from":"2026-12-08T14:19:38Z","to":"2027-01-07T20:19:38Z","count":1,"events":[e]}).encode()
def test_live_schema_fixture():
    rows,_=S.parse(raw(),NOW)
    assert rows[0]["berlin_time"]=="2026-12-09T20:00:00+01:00"
    assert rows[0]["status"]=="PROVISIONAL"
def test_cancelled_excluded():
    assert not S.parse(raw(status="cancelled"),NOW)[0]
def test_mismatched_epoch_rejected():
    with pytest.raises(ValueError):S.parse(raw(ts=0),NOW)
def test_stale_snapshot_rejected():
    with pytest.raises(ValueError):S.parse(raw().replace(b"2026-12-08T20:19:38Z",b"2026-12-08T18:19:38Z"),NOW)
def test_duplicate_ids_rejected():
    d=json.loads(raw());d["events"]*=2;d["count"]=2
    with pytest.raises(ValueError):S.parse(json.dumps(d).encode(),NOW)
