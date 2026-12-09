import pandas as pd
import pytest
from fxdashboard.calendar_inputs import warnings
from fxdashboard.research_journal import persist
from fxdashboard.storage import Store
T=pd.Timestamp("2026-12-09T14:00Z")
def row(**kw):
    return {"currency":"CHF","event":"Consumer Price Index","status":"PROVISIONAL","release_utc":T.isoformat(),"retrieved_utc":T.isoformat(),**kw}
def test_provisional_adds_warning():
    events,unknown=warnings([row(),row()],T)
    assert len(events)==1 and events[0].kind=="CPI" and not unknown
def test_stale_not_evidence():
    assert warnings([row(retrieved_utc=(T-pd.Timedelta(minutes=31)).isoformat())],T)==((),[])
def test_unclassified_high_impact():
    assert warnings([row(event="Unclassified announcement",impact="high")],T)[1][0]["currency"]=="CHF"
def test_journal(tmp_path):
    db=Store.sqlite(tmp_path/"journal.db");db.init()
    result={"status":"RESEARCH_ONLY","execution_permission":"NOT_GRANTED","plans":[],"signals":[],"balance":1500}
    try:
        ident,inserted=persist(db,T,result,T)
        assert inserted and persist(db,T,result,T)==(ident,False)
        assert "balance" not in db.read(ident)
        with pytest.raises(ValueError):persist(db,T,result,T+pd.Timedelta(seconds=61))
    finally:db.close()
