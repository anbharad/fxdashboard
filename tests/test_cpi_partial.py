import json
from datetime import datetime,timezone,timedelta
from fxdashboard import economic_data as E
def test_retains_valid_bls_when_fallback_fails(monkeypatch):
    day=datetime.now(timezone.utc).date().replace(day=1)-timedelta(days=1)
    def get(url,params=None):
        if url==E.BLS_URL+"CUUR0000SA0":
            return json.dumps({"status":"REQUEST_SUCCEEDED","Results":{"series":[{"seriesID":"CUUR0000SA0","data":[{"year":str(day.year),"period":f"M{day.month:02d}","value":"320"}]}]}}).encode()
        raise RuntimeError("HTTP 404")
    monkeypatch.setattr(E,"get",get)
    rows,audit=E.collect(include_official=False)
    assert len(rows)==1 and rows[0]["series"]=="US_CPI"
    assert next(a for a in audit if a["series"]=="US_CPI")["status"]=="PARTIAL"
    assert E.growth_rates(rows,datetime.now(timezone.utc))[0]["yoy_pct"] is None
