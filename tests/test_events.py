import pandas as pd
import pytest
from fxdashboard import economic_calendar as E, release_surprises as S
def test_ecb_day2_only():
    html=b"<main>17/03/2027 Governing Council of the ECB: monetary policy meeting in Frankfurt (Day 1) 18/03/2027 Governing Council of the ECB: monetary policy meeting in Frankfurt (Day 2), followed by press conference</main>"
    rows=E.parse("EUR",html)
    assert len(rows)==1 and rows[0]["date"]=="2027-03-18" and rows[0]["local_time"]=="Not specified"
def test_rba_range():
    html="<table><caption>Board meeting schedule 2027</caption><tr><th>Month</th><th>Monetary Policy Board</th></tr><tr><td>March</td><td>22–23 March</td></tr></table>".encode()
    assert E.parse("AUD",html)[0]["date"]=="2027-03-23"
def test_boe_date_from_release_link():
    html=b'<table><tr><td>Thursday 4 February</td><td><a href="/monetary-policy-summary-and-minutes/2027/february-2027">MPC Summary and minutes</a></td></tr></table>'
    assert E.parse("GBP",html)[0]["date"]=="2027-02-04"
def test_surprise_validates_timing():
    frame=pd.DataFrame([dict(currency="USD",indicator="CPI",period="2026-10",units="percent YoY",release_utc="2026-11-10T13:30:00Z",consensus_asof_utc="2026-11-10T12:00:00Z",actual=3.,consensus=2.8,actual_source="fixture",consensus_source="fixture")])
    assert S.calculate(frame).surprise.iloc[0]==pytest.approx(.2)
    frame["consensus_asof_utc"]=frame.release_utc
    with pytest.raises(ValueError):S.calculate(frame)
