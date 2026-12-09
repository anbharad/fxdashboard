"""Offline acceptance of actual workflow code with explicitly synthetic inputs."""
import pandas as pd
import pytest
from fxdashboard.integrated_review import workflow
from fxdashboard.macro_snapshot import Snapshot
from fxdashboard.entry_workflow import synthetic_macro
from fxdashboard.manual_execution_review import CalendarEvidence
from fxsignal.synth import demo_data
from fxsignal.signal import PairData
from fxsignal.risk import Account
from fxsignal.params import CURRENCIES
from fxsignal.candles import DUR

NOW=pd.Timestamp("2026-02-10T14:00:30Z")
START=pd.Timestamp("2026-02-10T05:10:00Z")

@pytest.fixture(scope="module")
def evidence():
    audit=[{"ccy":c,"factor":f,"use":True} for c in CURRENCIES for f in ("F-CB","F-2Y","F-INF","F-GRO","F-POS")]
    snap=Snapshot(START,START+pd.Timedelta(minutes=2),synthetic_macro(),audit)
    data={}
    for pair,p in demo_data().items():
        frames=[]
        for tf in ("M5","M15","H1"):
            f=getattr(p,tf.lower())
            frames.append(f[f.index<=NOW] if tf=="M5" else f[f.index+DUR[tf]<=NOW])
        data[pair]=PairData(*frames)
    cal=CalendarEvidence(NOW,NOW+pd.Timedelta(hours=3),tuple(c for c in CURRENCIES if c!="CHF"),("https://example.com",),True,(),frozenset(),False,True)
    return snap,data,cal

def test_full_research_path(evidence):
    snap,data,cal=evidence
    r=workflow(snap,data,Account(),NOW,cal,NOW)
    assert r["status"]=="RESEARCH_ONLY",r
    assert len(r["plans"])==9
    assert all(not p["eligible"] for p in r["plans"] if "CHF" in p["pair"])
    assert r["execution_permission"]=="NOT_GRANTED"
    assert all(s["execution_permission"]=="NOT_GRANTED" for s in r["signals"])

def test_pending_candidate_blocks(evidence):
    snap,data,cal=evidence
    assert workflow(snap,data,Account(),NOW,cal,NOW,True)["reasons"]==["OTHER_CANDIDATE_PENDING"]

def test_stale_account_blocks(evidence):
    snap,data,cal=evidence
    assert workflow(snap,data,Account(),NOW-pd.Timedelta(seconds=61),cal,NOW)["reasons"]==["ACCOUNT_EVIDENCE_STALE"]

def test_market_data_missing_blocks(evidence):
    snap,data,cal=evidence
    partial=dict(data);partial.pop("USD/CHF")
    assert workflow(snap,partial,Account(),NOW,cal,NOW)["reasons"]==["MARKET_UNIVERSE_INCOMPLETE"]
