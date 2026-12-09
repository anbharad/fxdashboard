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


def test_collector_includes_abs_provisional(monkeypatch):
    from fxdashboard import abs_calendar, ons_calendar, eurostat_calendar, japan_calendar, swiss_calendar
    def fail(url):
        raise TimeoutError()
    monkeypatch.setattr(T,"get",fail)
    monkeypatch.setattr(T,"bls_fallback",lambda now,days:([],[]))
    monkeypatch.setattr(ons_calendar,"collect",lambda *a,**k:([],{"currency":"GBP","status":"UNAVAILABLE"}))
    monkeypatch.setattr(eurostat_calendar,"collect",lambda *a,**k:([],{"currency":"EUR","status":"NOT_CONNECTED"}))
    row={"currency":"AUD","event":"Labour Force, Australia","release_utc":"2026-12-17T00:30:00+00:00","status":"PROVISIONAL"}
    monkeypatch.setattr(abs_calendar,"collect",lambda *a,**k:([row],{"publisher":"ABS","currency":"AUD","status":"RECEIVED_PROVISIONAL","count":1}))
    monkeypatch.setattr(japan_calendar,"collect",lambda *a,**k:([],{"currency":"JPY","status":"UNAVAILABLE"}))
    monkeypatch.setattr(swiss_calendar,"collect",lambda *a,**k:([],{"currency":"CHF","status":"UNAVAILABLE"}))
    rows,audit=T.collect(NOW)
    assert rows==[row]
    assert [a["status"] for a in audit if a.get("currency")=="AUD"]==["RECEIVED_PROVISIONAL"]

def test_unique_keeps_distinct_currencies():
    common={"event":"GDP","release_utc":"2026-12-17T00:30:00+00:00"}
    assert len(T.unique([dict(common,currency="AUD"),dict(common,currency="USD")]))==2


def test_collector_includes_japan_provisional(monkeypatch):
    from fxdashboard import abs_calendar, ons_calendar, eurostat_calendar, japan_calendar, swiss_calendar
    def fail(url): raise TimeoutError()
    monkeypatch.setattr(T,"get",fail)
    monkeypatch.setattr(T,"bls_fallback",lambda *a:([],[]))
    for module,ccy in [(abs_calendar,"AUD"),(ons_calendar,"GBP"),(eurostat_calendar,"EUR")]:
        monkeypatch.setattr(module,"collect",lambda *a,ccy=ccy,**k:([],{"currency":ccy,"status":"UNAVAILABLE"}))
    row={"currency":"JPY","event":"Japan national CPI","release_utc":"2026-12-17T23:30:00+00:00","status":"PROVISIONAL"}
    monkeypatch.setattr(japan_calendar,"collect",lambda *a,**k:([row],{"publisher":"Japan Statistics Bureau","currency":"JPY","status":"RECEIVED_PROVISIONAL","count":1}))
    monkeypatch.setattr(swiss_calendar,"collect",lambda *a,**k:([],{"currency":"CHF","status":"UNAVAILABLE"}))
    rows,audit=T.collect(NOW)
    assert rows==[row]
    assert [a["status"] for a in audit if a.get("currency")=="JPY"]==["RECEIVED_PROVISIONAL"]


def test_collector_includes_swiss_provisional(monkeypatch):
    from fxdashboard import abs_calendar, ons_calendar, eurostat_calendar, japan_calendar, swiss_calendar
    def fail(url): raise TimeoutError()
    monkeypatch.setattr(T,"get",fail)
    monkeypatch.setattr(T,"bls_fallback",lambda *a:([],[]))
    for module,ccy in [(abs_calendar,"AUD"),(ons_calendar,"GBP"),(eurostat_calendar,"EUR"),(japan_calendar,"JPY")]:
        monkeypatch.setattr(module,"collect",lambda *a,ccy=ccy,**k:([],{"currency":ccy,"status":"UNAVAILABLE"}))
    row={"currency":"CHF","event":"Swiss CPI","release_utc":"2027-01-05T07:30:00+00:00","status":"PROVISIONAL"}
    monkeypatch.setattr(swiss_calendar,"collect",lambda *a,**k:([row],{"publisher":"Swiss FSO","currency":"CHF","status":"RECEIVED_PROVISIONAL","count":1}))
    rows,audit=T.collect(NOW)
    assert rows==[row]
    assert [a["status"] for a in audit if a.get("currency")=="CHF"]==["RECEIVED_PROVISIONAL"]
