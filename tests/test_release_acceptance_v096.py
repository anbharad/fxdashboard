from fxdashboard.release_acceptance import assess,broker_probe
from fxsignal.params import P
import pytest
import pandas as pd

def test_missing_evidence_never_passes():
    r=assess([],False,False)
    assert r["checks"]["demo_quotes"]=="UNVERIFIED"
    assert r["production_acceptance"]=="NOT_ESTABLISHED"

def test_partial_evidence_never_authorizes():
    rows=[{"pair":p,"checks":{"quote":"PASS","market_status":"PASS"}} for p in P["universe_execute"]]
    r=assess(rows,True,True)
    assert r["checks"]["demo_quotes"]=="PASS"
    assert r["checks"]["broker_size_equivalence"]=="UNVERIFIED"
    assert r["execution_permission"]=="NOT_GRANTED"

def test_live_probe_rejected():
    with pytest.raises(ValueError):
        broker_probe({"api_key":"x","identifier":"x","password":"x","demo":False,"allow_live_readonly":True},None,None)

def test_release_ui_smoke():
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    a=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    a.sidebar.radio(key="workspace").set_value("Release Acceptance").run()
    assert not a.exception
    assert any("Release Acceptance" in h.value for h in a.header)
