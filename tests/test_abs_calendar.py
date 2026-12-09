from datetime import datetime, timezone
from fxdashboard import abs_calendar as A

NOW = datetime(2026,12,8,tzinfo=timezone.utc)

def card(title="Labour Force, Australia", stamp="2026-12-17T00:30:00Z", display="Thursday 17 December 2026 11:30am AEDT"):
    return f'<article><div><time datetime="{stamp}">{display}</time></div><div><h3>{title}</h3></div></article>'

def test_abs_timestamp_and_provisional():
    rows = A.parse((card()+card()).encode(), NOW)
    assert len(rows)==1
    assert rows[0]["berlin_time"]=="2026-12-17T01:30:00+01:00"
    assert rows[0]["status"]=="PROVISIONAL"

def test_abs_reject_mismatch_and_unrelated():
    raw=card(display="Thursday 17 December 2026 12:30pm AEDT")+card(title="Life expectancy")
    assert A.parse(raw.encode(), NOW)==[]

def test_abs_ambiguous_card():
    raw='<article><time datetime="2026-12-17T00:30:00Z">Thursday 17 December 2026 11:30am AEDT</time><h3>Labour Force, Australia</h3><h3>Consumer Price Index</h3></article>'
    assert A.parse(raw.encode(), NOW)==[]

def test_abs_failure(monkeypatch):
    def fail(url): raise TimeoutError()
    monkeypatch.setattr(A,"get",fail)
    rows,audit=A.collect(NOW)
    assert not rows and audit["status"]=="UNAVAILABLE"
