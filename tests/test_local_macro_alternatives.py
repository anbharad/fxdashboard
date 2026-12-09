import pandas as pd
import pytest
from fxdashboard.pair_restrictions import pair_restrictions
from fxdashboard.local_macro_store import save,list_evidence
from fxdashboard.macro_snapshot import Snapshot
from fxdashboard.entry_workflow import synthetic_macro
T=pd.Timestamp("2026-02-10T05:40:00Z")

def test_chf_restriction_is_pair_local():
    rows=pair_restrictions({"status":"RESEARCH_ONLY","currency_blockers":{"CHF":["yield"]}})
    assert {r["pair"] for r in rows if r["status"]=="BLOCKED"}=={"EUR/CHF","USD/CHF"}
    assert all(r["execution_permission"]=="NOT_GRANTED" for r in rows)

def test_global_block_applies_to_all():
    assert all(r["status"]=="BLOCKED" for r in pair_restrictions({"status":"BLOCKED"}))

def test_local_archive_idempotent(tmp_path):
    p=tmp_path/"macro.sqlite"
    s=Snapshot(T,T+pd.Timedelta(minutes=2),synthetic_macro(),[])
    assert save(p,s)==save(p,s)
    assert len(list_evidence(p))==1 and list_evidence(p)[0]["integrity"]=="MATCH"

def test_late_archive_rejected(tmp_path):
    with pytest.raises(ValueError):save(tmp_path/"macro.sqlite",Snapshot(T,T+pd.Timedelta(minutes=6),synthetic_macro(),[]))
