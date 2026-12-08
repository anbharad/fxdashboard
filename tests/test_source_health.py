from datetime import datetime,timezone,timedelta
from fxdashboard.source_health import build
NOW=datetime(2026,12,8,20,30,tzinfo=timezone.utc)
def test_empty_state_not_collected():
    rows,counts=build({},NOW)
    assert len(rows)==7 and counts=={"NOT_COLLECTED":7}
def test_fresh_provisional_not_available():
    rows,_=build({"supplementary_calendar":([],{"status":"RECEIVED_PROVISIONAL"}),"supplementary_calendar_collected_utc":NOW.isoformat()},NOW)
    assert next(r for r in rows if r["group"]=="Supplementary calendar")["health"]=="PARTIAL_OR_FALLBACK"
def test_old_snapshot_requires_refresh():
    rows,_=build({"official_news":([], [{"status":"RECEIVED"}]),"official_news_collected_utc":(NOW-timedelta(hours=2)).isoformat()},NOW)
    assert rows[0]["health"]=="REFRESH_REQUIRED"
def test_missing_clock_not_fresh():
    rows,_=build({"official_news":([], [{"status":"RECEIVED"}])},NOW)
    assert rows[0]["health"]=="AGE_UNKNOWN"
