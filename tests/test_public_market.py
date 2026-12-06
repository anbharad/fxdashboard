import numpy as np
import pandas as pd
import pytest
from fxdashboard import public_market as P
from fxdashboard import report as R
from fxsignal import intelligence as I

NOW=pd.Timestamp("2026-12-06T09:00:00Z")
def xml(rows):
    return ("<Envelope xmlns='http://www.ecb.int/vocabulary/2002-08-01/eurofxref'><Cube>"+
            "".join("<Cube time='"+d+"'>"+"".join(f"<Cube currency='{c}' rate='{v}'/>" for c,v in r.items())+"</Cube>" for d,r in rows)+
            "</Cube></Envelope>").encode()

RATES={"USD":1.1,"JPY":165,"GBP":.85,"CHF":.95,"AUD":1.65}

def test_reference_rates_conversion():
    d=P.parse_ecb(xml([("2026-12-04",RATES)]),NOW)
    assert d.columns.tolist()==I.CCY
    assert d.USD.iloc[0]==0
    assert np.isclose(np.exp(d.JPY.iloc[0]),1/150)
    assert np.isclose(np.exp(d.EUR.iloc[0]),1.1)

def test_future_and_incomplete_rows_excluded():
    d=P.parse_ecb(xml([("2026-12-04",RATES),("2026-12-05",{"USD":1.1}),("2026-12-07",RATES)]),NOW)
    assert len(d)==1 and str(d.index[-1].date())=="2026-12-04"

def test_no_complete_reference_rates():
    with pytest.raises(ValueError):
        P.parse_ecb(xml([("2026-12-04",{"USD":1.1})]),NOW)

def test_public_fetch_failures_are_independent(monkeypatch,tmp_path):
    def fail(*a,**k): raise RuntimeError("unavailable")
    monkeypatch.setattr(P,"fetch_ecb",fail)
    monkeypatch.setattr(P.macrodata,"build",fail)
    _,levels,cur,vc,vchg,audit=P.public_snapshot(tmp_path)
    assert levels.empty and not cur and vc is None and vchg is None
    assert set(audit.status)=={"SOURCE_ERROR"}
    assert R.observed_strength(levels).PRICE.isna().all()

def test_public_mode_smoke(monkeypatch):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    rows=[(str(x.date()),dict(RATES,USD=1.1+i*.001)) for i,x in enumerate(pd.bdate_range("2026-10-01","2026-12-04"))]
    levels=P.parse_ecb(xml(rows),NOW)
    audit=pd.DataFrame([{"ccy":"ALL","factor":"ECB","status":"RECEIVED"}])
    def snapshot(*a,**k): return NOW,levels,{},None,None,audit
    monkeypatch.setattr(P,"public_snapshot",snapshot)
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    next(r for r in app.sidebar.radio if r.label=="Data source").set_value("Official daily reference rates (ECB + macro)").run()
    app.sidebar.button[0].click().run()
    assert not app.exception
    assert any("Official ECB reference rates" in x.value for x in app.info)
