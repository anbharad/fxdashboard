from datetime import datetime,timezone
from fxdashboard import economic_data as E,news as N
def test_chf_quarterly():
    raw=b"observation_date,LRHUTTTTCHQ156S\n2026-04-01,4.2\n2026-07-01,4.4\n2026-10-01,4.6\n"
    rows=E.parse_fred(raw,datetime(2026,12,6,tzinfo=timezone.utc),"CHF_UNEMPLOYMENT")
    assert [r["period"] for r in rows]==["2026Q2","2026Q3"]
    assert rows[-1]["value"]==4.4
def test_rba_archive_date_only():
    raw=b'<ul><li><a href="/media-releases/2026/mr-26-32.html">Policy release</a><p>19 November 2026 Media Release 2026-32</p></li></ul>'
    rows=N.parse_rba_archive(raw,datetime(2026,12,6,tzinfo=timezone.utc))
    assert len(rows)==1 and rows[0]["published_utc"] is None
    assert rows[0]["published_date"]=="2026-11-19"
    assert not N.parse_rba_archive(raw,datetime(2026,11,19,1,tzinfo=timezone.utc))
