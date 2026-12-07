from fxdashboard.scheduled import report_usable,slots
from fxsignal.intelligence import CCY
from datetime import datetime,timezone
def test_core_gate():
    report={"currency":{"price_date":"2026-12-04","scores":[{"currency":c} for c in CCY]}}
    assert report_usable(report)
    report["currency"]["scores"][-1]={"currency":CCY[0]}
    assert not report_usable(report)
    assert not report_usable({})
def test_us_dst_and_cutoff():
    assert slots(datetime(2026,3,16,13,7,tzinfo=timezone.utc))[0]["slot"]=="us_premarket"
    assert not slots(datetime(2026,3,16,13,30,tzinfo=timezone.utc))
    assert slots(datetime(2026,12,7,14,7,tzinfo=timezone.utc))[0]["slot"]=="us_premarket"
    assert not slots(datetime(2026,12,7,14,30,tzinfo=timezone.utc))
