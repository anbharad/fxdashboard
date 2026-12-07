import json
from datetime import datetime,timezone
from fxdashboard.ons_calendar import parse
NOW=datetime(2026,12,7,tzinfo=timezone.utc)
def test_confirmed_ons_only():
    d={"title":"Consumer price inflation, UK: November 2026","release_date":"2026-12-16T07:00:00Z","finalised":True,"published":False,"cancelled":False}
    raw=json.dumps({"releases":[{"description":d},{"description":{**d,"finalised":False}},{"description":{**d,"postponed":True}}]}).encode()
    r=parse(raw,NOW)
    assert len(r)==1 and r[0]["currency"]=="GBP" and r[0]["berlin_time"]=="2026-12-16T08:00:00+01:00"
