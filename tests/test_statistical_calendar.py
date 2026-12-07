from datetime import datetime,timezone
from fxdashboard import statistical_calendar as T
NOW=datetime(2026,12,7,tzinfo=timezone.utc)
def test_bls_timezone_and_cancelled():
    raw=b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:a\r\nDTSTART;TZID=America/New_York:20261210T083000\r\nSUMMARY:Consumer Price Index for November 2026\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nUID:b\r\nDTSTART;VALUE=DATE:20261211\r\nSUMMARY:Employment Situation\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
    r=T.parse_bls(raw,NOW)
    assert len(r)==1 and r[0]["berlin_time"]=="2026-12-10T14:30:00+01:00"
def test_bea_date_and_time():
    raw=b"<table><tr><td>December 23 8:30 AM</td><td>News</td><td>GDP (Third Estimate), 3rd Quarter 2026</td></tr></table>"
    r=T.parse_bea(raw,NOW,2026,T.BEA)
    assert len(r)==1 and r[0]["release_utc"]=="2026-12-23T13:30:00+00:00"

def test_bls_monthly_list():
    raw=b"<table><tr><td>Thursday, December 10, 2026</td><td>08:30 AM</td><td>Consumer Price Index for November 2026</td></tr></table>"
    assert T.parse_bls_list(raw,NOW,"fixture")[0]["berlin_time"]=="2026-12-10T14:30:00+01:00"
