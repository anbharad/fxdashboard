from datetime import datetime,timezone
from fxdashboard.reliability import preferred
NOW=datetime(2026,12,7,tzinfo=timezone.utc)
def row(code,period,value):
    return {"series":code,"currency":"JPY","period":period,"value":value,"units":"percent YoY","indicator":code,"source":"fixture","sha256":"0"*64}
def test_prefers_fresh_alternative():
    p=preferred([row("JPY_OECD2018_CPI_YOY","2026-10",2.4),row("JPY_OECD_CPI_YOY","2021-06",1)],NOW)
    r=next(r for r in p if r["currency"]=="JPY" and r["indicator"]=="inflation")
    assert len(p)==24 and r["value"]==2.4 and r["status"]=="RECEIVED"
def test_missing_and_stale_explicit():
    p=preferred([row("JPY_OECD_CPI_YOY","2021-06",1)],NOW)
    assert next(r for r in p if r["currency"]=="JPY" and r["indicator"]=="inflation")["status"]=="STALE"
    assert sum(r["status"]=="UNAVAILABLE" for r in p)==23
