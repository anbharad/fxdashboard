from datetime import datetime,timezone
from pathlib import Path
import pytest
from fxdashboard import news as N
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
def test_feed_provenance_and_dates():
    raw=b'''<rss><channel>
    <item><title>Inflation and monetary policy</title><link>https://www.federalreserve.gov/example</link><pubDate>Fri, 04 Dec 2026 10:00:00 GMT</pubDate></item>
    <item><title>Bad URL</title><link>https://www.federalreserve.gov.evil.example/a</link><pubDate>Fri, 04 Dec 2026 10:00:00 GMT</pubDate></item>
    <item><title>Future</title><link>https://www.federalreserve.gov/future</link><pubDate>Mon, 07 Dec 2026 10:00:00 GMT</pubDate></item>
    <item><title>Old</title><link>https://www.federalreserve.gov/old</link><pubDate>Fri, 02 Oct 2026 10:00:00 GMT</pubDate></item>
    </channel></rss>'''
    rows=N.parse("Fed",raw,NOW)
    assert len(rows)==1 and rows[0]["currency_scope"]=="USD"
    assert rows[0]["topics"]=="Monetary policy; Inflation"
    assert len(N.dedup(rows+rows))==1
def test_url_guard():
    with pytest.raises(ValueError):N.safe_url("Fed","https://www.federalreserve.gov@evil.example/a")
def test_atom_metadata():
    raw=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Financial stability</title><link href="https://www.ecb.europa.eu/example"/><published>2026-12-05T10:00:00Z</published></entry></feed>'
    assert N.parse("ECB",raw,NOW)[0]["topics"]=="Financial stability"
def test_news_workspace():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    app.sidebar.radio[0].set_value("Official news intelligence").run()
    assert not app.exception
    assert any("Official news intelligence" in h.value for h in app.header)


def test_boj_archive_date_precision_and_host():
    raw=b'''<ul><li>Dec. 4, 2026 Monetary Policy <a href="/en/mopo/example.htm">Monetary policy</a></li>
    <li>Dec. 4, 2026 <a href="https://evil.example/x">External</a></li>
    <li>Dec. 7, 2026 <a href="/en/future.htm">Future</a></li>
    <li>Oct. 1, 2026 <a href="/en/old.htm">Old</a></li></ul>'''
    rows=N.parse_boj_archive(raw,NOW)
    assert len(rows)==1 and rows[0]["published_utc"] is None
    assert rows[0]["published_date"]=="2026-12-04"
    assert rows[0]["sort_utc"]=="2026-12-04T15:00:00+00:00"
    assert rows[0]["currency_scope"]=="JPY"

def test_fsb_official_feed():
    raw=b'<rss><channel><item><title>Financial stability</title><link>https://www.fsb.org/example/</link><pubDate>Fri, 04 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>'
    assert N.parse("FSB",raw,NOW)[0]["currency_scope"]=="GLOBAL"
