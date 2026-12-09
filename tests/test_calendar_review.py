from datetime import datetime,timezone,timedelta
from fxdashboard.calendar_review import review_snapshot
NOW=datetime(2026,12,8,20,23,tzinfo=timezone.utc)
ROW={"currency":"CHF","event":"Swiss CPI","reference_period":"2026-11","release_utc":"2026-12-09T08:30:00+00:00","generated_utc":NOW.isoformat()}
OFF=dict(ROW,retrieved_utc=NOW.isoformat())
def test_matching_does_not_promote_or_mutate():
    rows,a=review_snapshot([dict(ROW,status="PROVISIONAL")],[OFF],NOW)
    assert rows[0]["comparison"]=="EXACT_TIME_MATCH" and rows[0]["status"]=="PROVISIONAL"
    assert "comparison" not in OFF
def test_conflicting_time_visible():
    rows,_=review_snapshot([ROW],[dict(OFF,release_utc="2026-12-09T09:30:00+00:00")],NOW)
    assert rows[0]["comparison"]=="TIMING_CONFLICT"
def test_missing_period_not_matched():
    rows,_=review_snapshot([ROW],[dict(OFF,reference_period="")],NOW)
    assert rows[0]["comparison"]=="UNMATCHED"
def test_stale_snapshot_hidden():
    rows,a=review_snapshot([ROW],[OFF],NOW+timedelta(minutes=31))
    assert not rows and a["status"]=="STALE"
def test_stale_official_not_matched():
    rows,_=review_snapshot([ROW],[dict(OFF,retrieved_utc=(NOW-timedelta(days=1)).isoformat())],NOW)
    assert rows[0]["comparison"]=="UNMATCHED"
