import pandas as pd
import pytest
from fxsignal.params import P
from fxsignal.risk import Account,OpenPosition,Event
from fxdashboard.manual_execution_review import CalendarEvidence,review
from fxsignal.connectors.capital import CapitalClient
T=pd.Timestamp("2026-12-08T14:00:00Z")
C={"pair":"EUR/USD","direction":"LONG","status":"EXECUTABLE","valid_until":T+pd.Timedelta(seconds=60),"p_hash":P["_hash"],"checks":{"G0":"PASS"},"risk_pct":0.5}
CAL=CalendarEvidence(T,T+pd.Timedelta(hours=3),("EUR","USD"),("https://example.com",),True,(),frozenset(),False,True)
def test_missing_calendar_blocks():
    assert "CALENDAR_COVERAGE_UNVERIFIED" in review(C,Account(),T,None,T)["reasons"]
def test_pending_candidate_blocks():
    assert "OTHER_CANDIDATE_PENDING" in review(C,Account(),T,CAL,T,pending_candidate=True)["reasons"]
def test_exposure_recheck():
    a=Account(open_positions=[OpenPosition("EUR/CHF",1,0.5)])
    assert "AGGREGATE_RISK_LIMIT" in review(C,a,T,CAL,T)["reasons"]
def test_diagnostic_never_permission():
    assert "NOT_ELIGIBLE_SIGNAL" in review(dict(C,diagnostic=True),Account(),T,CAL,T)["reasons"]
def test_review_does_not_authorize():
    assert review(C,Account(),T,CAL,T)["execution_permission"]=="NOT_GRANTED"
def test_missing_quote_timestamp(monkeypatch):
    c=CapitalClient("k","u","p")
    monkeypatch.setattr(c,"market",lambda p:{"snapshot":{"bid":1,"offer":1.1}})
    with pytest.raises(ValueError):c.quote("EUR/USD")
def test_provider_quote_timestamp(monkeypatch):
    c=CapitalClient("k","u","p")
    monkeypatch.setattr(c,"market",lambda p:{"snapshot":{"bid":1,"offer":1.1,"updateTimeUTC":"2026-12-08T14:00:00"}})
    assert c.quote("EUR/USD")[2]==T
