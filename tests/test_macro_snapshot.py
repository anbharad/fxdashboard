import pandas as pd
from types import SimpleNamespace
from fxdashboard.macro_snapshot import capture,assess
from fxdashboard.entry_workflow import synthetic_macro
T=pd.Timestamp("2026-12-09T05:40:00Z")
DAY=T.tz_convert("Europe/Berlin").date()
def builder(*args):
    m=synthetic_macro()
    return SimpleNamespace(currencies=m.currencies,y2_change_5d_bp=m.y2_change_5d_bp,vix_close=m.vix_close,vix_5d_change=m.vix_5d_change,audit=[])
def snapshot(end):
    times=iter([T,end])
    return capture(builder,None,lambda:next(times))
def test_late_capture_blocked():
    s=snapshot(T+pd.Timedelta(minutes=6))
    assert "AFTER_DAILY_CUTOFF" in assess(s,DAY,T+pd.Timedelta(minutes=10))["reasons"]
def test_capture_before_cutoff_not_authorized():
    s=snapshot(T+pd.Timedelta(minutes=2))
    r=assess(s,DAY,T+pd.Timedelta(minutes=10))
    assert r["status"]=="RESEARCH_ONLY" and r["execution_permission"]=="NOT_GRANTED"
    assert len(r["currency_blockers"])==6
def test_previous_day_blocked():
    s=snapshot(T+pd.Timedelta(minutes=2))
    tomorrow=T+pd.Timedelta(days=1)
    assert "WRONG_CAPTURE_DAY" in assess(s,tomorrow.date(),tomorrow+pd.Timedelta(minutes=10))["reasons"]
