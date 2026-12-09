from fxdashboard.release_acceptance import assess,broker_probe
from fxsignal.params import P
import pytest
import pandas as pd

def test_missing_evidence_never_passes():
    r=assess([],False,False)
    assert r["checks"]["demo_quotes"]=="UNVERIFIED"
    assert r["production_acceptance"]=="NOT_ESTABLISHED"

def test_partial_evidence_never_authorizes():
    rows=[{"pair":p,"environment":"DEMO","checks":{"quote":"PASS","market_status":"PASS"}} for p in P["universe_execute"]]
    r=assess(rows,True,True)
    assert r["checks"]["demo_quotes"]=="PASS"
    assert r["checks"]["broker_size_equivalence"]=="UNVERIFIED"
    assert r["execution_permission"]=="NOT_GRANTED"

def test_live_probe_without_permission_rejected():
    with pytest.raises(ValueError):
        broker_probe({"api_key":"x","identifier":"x","password":"x","demo":False,"allow_live_readonly":False},None,None)

def test_release_ui_smoke():
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    a=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    a.sidebar.radio(key="workspace").set_value("Release Acceptance").run()
    assert not a.exception
    assert any("Release Acceptance" in h.value for h in a.header)

@pytest.mark.parametrize("demo",[True,False])
def test_probe_environment_separation(demo):
    now=pd.Timestamp("2026-12-09T15:00:00Z")
    class Client:
        def __init__(self,*args,**kwargs):assert kwargs["demo"] is demo
        def login(self,encrypted=False):assert encrypted is True
        def market(self,pair):
            return {"snapshot":{"bid":1.1,"offer":1.2,"marketStatus":"TRADEABLE","updateTimeUTC":now.isoformat()}}
    rows=broker_probe({"api_key":"x","identifier":"x","password":"x","demo":demo,"allow_live_readonly":True,"encrypted":True},Client,lambda:now)
    assert len(rows)==len(P["universe_execute"])
    r=assess(rows,True,False)
    assert r["checks"]["demo_quotes"]==("PASS" if demo else "UNVERIFIED")
    assert r["checks"]["live_readonly_quotes"]==("UNVERIFIED" if demo else "PASS")
    assert r["execution_permission"]=="NOT_GRANTED"
    assert r["checks"]["broker_size_equivalence"]=="UNVERIFIED"

def test_unlabelled_rows_cannot_pass_environment_checks():
    rows=[{"pair":p,"checks":{"quote":"PASS","market_status":"PASS"}} for p in P["universe_execute"]]
    r=assess(rows,True,True)
    assert r["checks"]["demo_quotes"]==r["checks"]["live_readonly_quotes"]=="UNVERIFIED"
