import json
from datetime import datetime,timezone
import pytest
from fxdashboard import economic_data as E
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
def test_missing_bls_values_do_not_kill_series():
    raw=json.dumps({"status":"REQUEST_SUCCEEDED","Results":{"series":[{"seriesID":"CUUR0000SA0","data":[{"year":"2026","period":"M09","value":"320"},{"year":"2026","period":"M10","value":"-"}]}]}}).encode()
    assert len(E.parse_bls(raw,NOW))==1
def test_fred_unemployment():
    r=E.parse_fred(b"observation_date,LRHUTTTTGBM156S\n2026-09-01,4.5\n2026-10-01,.\n",NOW,"GBP_UNEMPLOYMENT")
    assert len(r)==1 and r[0]["currency"]=="GBP" and r[0]["value"]==4.5
def test_fallback_is_explicit(monkeypatch):
    def get(url,params=None):
        if url.startswith(E.BLS_URL):raise ValueError("fixture")
        sid=params["id"]
        # Completed recent month/quarter, independent of CI execution date.
        from datetime import timedelta
        day=(datetime.now(timezone.utc).date().replace(day=1)-timedelta(days=1)).replace(day=1)
        if sid==E.GDP_ID or any(v[1]==sid and v[4]=="Q" for v in E.FRED_SERIES.values()):
            first=day.replace(month=((day.month-1)//3)*3+1)
            if first.month+2>day.month:
                prev=first-timedelta(days=1)
                first=prev.replace(month=((prev.month-1)//3)*3+1,day=1)
            day=first
        return ("observation_date,"+sid+"\n"+day.isoformat()+",4.0\n").encode()
    monkeypatch.setattr(E,"get",get)
    rows,audit=E.collect(include_official=False)
    assert len(rows)==25
    assert {r["series"] for r in rows}==set(E.FRED_SERIES)|{"US_REAL_GDP"}
    assert len(audit)==25
    assert next(a for a in audit if a["series"]=="US_CPI")["status"]=="RECEIVED_FALLBACK"
    assert next(a for a in audit if a["series"]=="JPY_UNEMPLOYMENT")["status"]=="RECEIVED"
def test_invalid_unemployment():
    with pytest.raises(ValueError):E.parse_fred(b"observation_date,UNRATE\n2026-09-01,101\n",NOW,"US_UNEMPLOYMENT")
