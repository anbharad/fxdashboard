from datetime import datetime,timezone
import pytest
from fxdashboard import japan_calendar as J
NOW=datetime(2026,12,8,tzinfo=timezone.utc)
TIMING=b"<p>Japan CPI 8:30 A.M. Ku-area of Tokyo</p>"
RAW=b"""<table><tr><th>Japan</th><th>Ku-area of Tokyo</th><th>Survey month</th><th>Date of release</th></tr>
<tr><td>October</td><td>November 20, 2026</td><td>November</td><td>November 27, 2026</td><td></td></tr>
<tr><td>November</td><td>December 18</td><td>December</td><td>December 25</td><td></td></tr>
<tr><td>December</td><td>January 22, 2027</td><td>January</td><td>January 29, 2027</td><td></td></tr></table>"""
def test_cpi_dates_and_timezone():
    rows=J.parse(RAW,TIMING,NOW)
    assert len(rows)==4
    assert rows[0]["berlin_time"]=="2026-12-18T00:30:00+01:00"
    assert all(r["status"]=="PROVISIONAL" for r in rows)
def test_missing_timing_rejected():
    with pytest.raises(ValueError):J.parse(RAW,b"unknown",NOW)
def test_unanchored_year_rejected():
    assert not J.parse(RAW.replace(b", 2026",b"").replace(b", 2027",b""),TIMING,NOW)
