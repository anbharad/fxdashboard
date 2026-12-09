import pandas as pd
import pytest
from fxdashboard.storage import Store
from fxdashboard.paper_observation import record
from fxsignal.params import P

def test_paper_link_and_chronology(tmp_path):
    db=Store.sqlite(tmp_path/"p.db");db.init()
    now=pd.Timestamp.now(tz="UTC")
    t=now-pd.Timedelta(minutes=2)
    try:
        ident,_=db.put("entry_research_review",t.isoformat(),{"status":"RESEARCH_ONLY","parameter_hash":P["_hash"],
            "signals":[{"pair":"EUR/USD","technical_status":"EXECUTABLE","research_levels":{"direction":"LONG"}}]})
        saved=pd.Timestamp(db.list("entry_research_review")[0]["recorded_utc"])
        with pytest.raises(ValueError):record(db,ident,"EUR/USD","LONG",1.1,1.2,t,now,now)
        # Fixture advances logical observation clock without forging DB recorded time.
        start=saved+pd.Timedelta(seconds=1);end=start+pd.Timedelta(seconds=1)
        # Store itself rejects future observations; use a fixture store for the prospective calculation.
        class Fixture:
            def list(self,*args):return [{"id":ident,"recorded_utc":saved.isoformat()}]
            def read(self,*args):return db.read(ident)
            def put(self,kind,asof,body):
                assert kind=="paper_trade_observation" and body["actual_fill"] is False
                assert body["gross_price_change_pct"]==pytest.approx(9.09090909)
                return "fixture",True
        assert record(Fixture(),ident,"EUR/USD","LONG",1.1,1.2,start,end,end)==("fixture",True)
        with pytest.raises(ValueError):record(Fixture(),ident,"EUR/USD","SHORT",1.1,1.2,start,end,end)
    finally:db.close()
