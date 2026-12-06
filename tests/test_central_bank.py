from datetime import date,datetime,timezone
import pandas as pd
import pytest
from fxdashboard import central_bank as C
from fxsignal.macro import CurrencyInputs

def doc():
    return C.Statement("USD","Fed","2026-10-28","https://www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm","FOMC statement",
        "The Committee maintained the target range. Inflation remains elevated. Further tightening may be appropriate. Growth is resilient. The vote was unanimous.",
        "fixture-sha","2026-12-06T09:00:00+00:00","discovered")
def raw():
    return {"decision":"hold","rate_after":"4%","decision_evidence":"The Committee maintained the target range.",
            "summary":"Fixture","factors":{
            "guidance":{"direction":"tightening","evidence":"Further tightening may be appropriate."},
            "inflation":{"direction":"tightening","evidence":"Inflation remains elevated."},
            "growth":{"direction":"tightening","evidence":"Growth is resilient."},
            "votes":{"direction":"neutral","evidence":"The vote was unanimous."},
            "change":{"direction":"unknown","evidence":""}}}

def test_allowlisted_hosts_and_discovery():
    listing=C.BANKS["USD"][2].format(year=2026)
    html=b'<a href="/newsevents/pressreleases/monetary20261028a.htm">Federal Reserve issues FOMC statement</a><a href="https://evil.example/monetary20261029a.htm">FOMC statement</a><a href="/newsevents/pressreleases/monetary20261209a.htm">Federal Reserve issues FOMC statement</a>'
    rows=C.discover("USD",html,listing,date(2026,12,6))
    assert len(rows)==1 and rows[0][1]==date(2026,10,28)
    with pytest.raises(ValueError):C.official_url("USD","https://www.federalreserve.gov.evil.example/a")
def test_evidence_and_deterministic_score():
    p=C.validate_proposal(doc(),raw())
    assert p["score"]==1 and p["coverage"]==.9
    x=raw();x["decision_evidence"]="Fabricated decision quotation"
    with pytest.raises(ValueError):C.validate_proposal(doc(),x)
def test_unknown_not_neutral():
    x=raw()
    for k in C.WEIGHTS:x["factors"][k]={"direction":"unknown","evidence":""}
    assert C.validate_proposal(doc(),x)["score"] is None
def test_overlay_approval_and_snapshot_time():
    d=doc();p=C.validate_proposal(d,raw())
    old={"USD":CurrencyInputs(cb_decision="hold",cb_hold_bias=0)}
    a=pd.DataFrame([{"ccy":"USD","factor":"F-CB","obs":"2026-10-28"}])
    approved={"USD":{"document":d,"proposal":p,"approved_utc":"2026-12-06T10:00:00+00:00"}}
    early,_=C.apply_approved(old,a,approved,pd.Timestamp("2026-12-06T09:59:00Z"))
    assert early["USD"].cb_hold_bias==0
    new,audit=C.apply_approved(old,a,approved,pd.Timestamp("2026-12-06T10:01:00Z"))
    assert new["USD"].cb_hold_bias==1 and old["USD"].cb_hold_bias==0
    assert audit.iloc[-1].status=="REVIEWED_AI"
def test_cb_workspace_smoke():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    assert not app.exception
    app.sidebar.radio[0].set_value("Central bank intelligence").run()
    assert not app.exception
    assert any("Central bank intelligence" in x.value for x in app.header)
