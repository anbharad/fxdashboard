import pandas as pd
import pytest
from fxdashboard.macro_archive import persist
from fxdashboard.macro_snapshot import Snapshot
from fxdashboard.entry_workflow import synthetic_macro
from fxdashboard.storage import Store
from fxdashboard.broker_metadata import inspect_market
T=pd.Timestamp("2026-02-10T05:40:00Z")
def test_existing_store_archive(tmp_path):
    db=Store.sqlite(tmp_path/"test.sqlite");db.init()
    try:
        s=Snapshot(T,T+pd.Timedelta(minutes=2),synthetic_macro(),[])
        ident,inserted=persist(db,s)
        assert inserted and persist(db,s)==(ident,False)
        assert db.read(ident)["publication_vintage_verified"] is False
    finally:db.close()
def test_late_capture_not_persisted(tmp_path):
    db=Store.sqlite(tmp_path/"test.sqlite");db.init()
    try:
        with pytest.raises(ValueError):persist(db,Snapshot(T,T+pd.Timedelta(minutes=6),synthetic_macro(),[]))
    finally:db.close()
def test_metadata_no_size_assumption():
    class Client:
        def market(self,p):
            return {"snapshot":{"bid":1.1,"offer":1.2,"updateTimeUTC":T.isoformat(),"marketStatus":"TRADEABLE"},"dealingRules":{"minDealSize":{"value":1,"unit":"POINTS"}}}
    r=inspect_market(Client(),"EUR/USD",T)
    assert r["checks"]["quote"]=="PASS" and r["checks"]["size_mapping"]=="UNVERIFIED"
    assert r["execution_permission"]=="NOT_GRANTED"
