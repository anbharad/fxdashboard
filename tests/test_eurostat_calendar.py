from datetime import datetime, timezone
from fxdashboard import eurostat_calendar as E

NOW = datetime(2026, 12, 7, tzinfo=timezone.utc)

def fixture(*events):
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Test//EN\r\n" + "".join("BEGIN:VEVENT\r\n" + e + "\r\nEND:VEVENT\r\n" for e in events) + "END:VCALENDAR\r\n").encode()

def test_explicit_time_and_duplicate():
    e = "UID:a\r\nDTSTART;TZID=Europe/Luxembourg:20261210T110000\r\nSUMMARY:Inflation\r\nSTATUS:CONFIRMED"
    rows = E.parse(fixture(e, e.replace("UID:a", "UID:b")), NOW, E.SOURCE_PAGE)
    assert len(rows) == 1
    assert rows[0]["currency"] == "EUR"
    assert rows[0]["release_utc"] == "2026-12-10T10:00:00+00:00"
    assert rows[0]["berlin_time"] == "2026-12-10T11:00:00+01:00"

def test_reject_ambiguous_cancelled_and_unrelated():
    rows = E.parse(fixture(
        "UID:a\r\nDTSTART;VALUE=DATE:20261210\r\nSUMMARY:Inflation",
        "UID:b\r\nDTSTART:20261210T110000\r\nSUMMARY:GDP",
        "UID:c\r\nDTSTART:20261210T110000Z\r\nSUMMARY:GDP\r\nSTATUS:CANCELLED",
        "UID:d\r\nDTSTART:20261210T110000Z\r\nSUMMARY:Building permits",
        "UID:e\r\nDTSTART:20261210T110000Z\r\nSUMMARY:GDP\r\nSTATUS:TENTATIVE",
        "UID:f\r\nDTSTART:20261206T110000Z\r\nSUMMARY:GDP"), NOW, E.SOURCE_PAGE)
    assert rows == []

def test_unconfigured_and_invalid_source():
    assert E.collect(NOW)[1]["status"] == "NOT_CONNECTED"
    assert E.collect(NOW, url="https://example.com/feed")[1]["status"] == "UNAVAILABLE"

def test_network_failure(monkeypatch):
    def fail(url):
        raise TimeoutError()
    monkeypatch.setattr(E, "get", fail)
    rows, audit = E.collect(NOW, url=E.SOURCE_PAGE)
    assert rows == [] and audit["status"] == "UNAVAILABLE"

def test_configured_feed(monkeypatch):
    monkeypatch.setattr(E, "get", lambda url: fixture("UID:a\r\nDTSTART:20261210T100000Z\r\nSUMMARY:GDP\r\nSTATUS:CONFIRMED"))
    rows, audit = E.collect(NOW, url=E.SOURCE_PAGE)
    assert len(rows) == 1 and audit["status"] == "RECEIVED"


def test_missing_status_is_not_confirmation():
    assert E.parse(fixture("UID:a\r\nDTSTART:20261210T100000Z\r\nSUMMARY:GDP"), NOW, E.SOURCE_PAGE) == []
