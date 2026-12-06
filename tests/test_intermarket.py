from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from fxdashboard import intermarket as M

NOW=pd.Timestamp("2026-12-06T14:00:00Z")
def test_parse_yield_missing_future():
    raw=b"observation_date,DGS2\n2026-12-03,3.8\n2026-12-04,.\n2026-12-05,3.9\n2026-12-07,4.0\n"
    s,a=M.parse(raw,"US2Y",NOW)
    assert len(s)==2 and a["units"]=="percent"
    assert M.changes(s,"yield_change_bp").iloc[-1]==pytest.approx(10)
def test_stale_and_duplicate():
    s,a=M.parse(b"observation_date,SP500\n2026-11-20,6000\n","SP500",NOW)
    assert a["status"]=="STALE"
    with pytest.raises(ValueError):M.parse(b"observation_date,SP500\n2026-12-04,6000\n2026-12-04,6001\n","SP500",NOW)
def test_oil_nonpositive_log_returns():
    s=pd.Series([10.,-5.,8.,9.])
    r=M.changes(s,"log_return")
    assert r.iloc[1:3].isna().all() and pd.notna(r.iloc[3])
def test_matched_endpoints_and_insufficient_sample():
    idx=pd.bdate_range("2026-10-01",periods=35)
    increments=np.linspace(.001,.02,len(idx))
    lv=pd.Series(np.cumsum(increments),index=idx)
    asset=np.exp(lv)*100
    c=M.aligned_correlation(asset.drop(idx[5]),lv,"log_return")
    assert c["correlation"]==pytest.approx(1) and c["n"]>=20
    assert M.aligned_correlation(asset.iloc[:10],lv,"log_return")["correlation"] is None
def test_constant_fx_and_stale():
    idx=pd.bdate_range("2026-10-01",periods=35)
    asset=pd.Series(np.arange(35)+10.,index=idx)
    fx=pd.DataFrame({c:np.arange(35)*0.01 for c in M.CCY},index=idx)
    assert all(r["correlation"] is None for r in M.correlations({"SP500":asset},fx,[{"series":"SP500","status":"RECEIVED"},{"series":"FX","status":"RECEIVED"}]))
    assert M.correlations({"SP500":asset},fx,[{"series":"SP500","status":"STALE"},{"series":"FX","status":"RECEIVED"}])==[]
def test_curve_same_date():
    idx=pd.date_range("2026-12-01",periods=3)
    r=M.context({"US2Y":pd.Series([3.,3.1],index=idx[:2],name="US2Y"),
                 "US10Y":pd.Series([4.,4.2],index=idx[1:],name="US10Y")})
    assert r[-1]["level"]==pytest.approx(90) and r[-1]["latest_date"]=="2026-12-02"
def test_workspace():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    app.sidebar.radio[0].set_value("Intermarket intelligence").run()
    assert not app.exception
    assert any("Intermarket intelligence" in h.value for h in app.header)
