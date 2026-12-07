from datetime import datetime,timezone
from fxdashboard import scheduled as S
from fxdashboard.operations import report_health
NOW=datetime(2026,12,7,15,tzinfo=timezone.utc)
def test_missing_report_not_fabricated():
    class Empty:
        def scheduled_read(self,id):return None
    r=report_health(Empty(),NOW,1)
    assert len(r)==2 and all(x["status"]=="MISSING" for x in r)
def test_late_us_completion():
    s=next(x for x in S.expected_slots(NOW,1) if x["slot"]=="us_premarket")
    assert S.timing_status(s,"2026-12-07T14:29:00+00:00")=="ON_TIME"
    assert S.timing_status(s,"2026-12-07T14:30:00+00:00")=="LATE"
