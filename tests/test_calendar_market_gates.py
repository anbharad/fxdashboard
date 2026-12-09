import pandas as pd
import pytest
from fxdashboard.calendar_coverage import restrictions
from fxdashboard.manual_execution_review import CalendarEvidence
from fxdashboard.entry_market import validate_universe
T=pd.Timestamp("2026-12-09T14:00Z")
def calendar(currencies,age=0):
    return CalendarEvidence(T-pd.Timedelta(minutes=age),T+pd.Timedelta(hours=3),currencies,("https://example.com",),True,(),frozenset(),False,True)
def test_partial_calendar_pair_local():
    rows=restrictions(calendar(("EUR","USD","GBP","JPY","AUD")),T)
    assert {r["pair"] for r in rows if r["status"]=="BLOCKED"}=={"EUR/CHF","USD/CHF"}
def test_stale_calendar_blocks_all():
    assert all(r["status"]=="BLOCKED" for r in restrictions(calendar(("EUR","USD"),31),T))
def test_no_market_data():
    with pytest.raises(ValueError):validate_universe({},T)
