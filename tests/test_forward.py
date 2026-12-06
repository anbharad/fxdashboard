from datetime import datetime,timezone
import pandas as pd
import pytest
from fxdashboard import forward as F
from fxdashboard.storage import Store
from fxsignal.intelligence import CCY
def fixture():
    return {"report_id":"2026-12-04:eu_morning","slot":{"slot":"eu_morning"},"completed_utc":"2026-12-04T06:10:00Z",
            "currency":{"snapshot_utc":"2026-12-04T06:05:00Z","price_date":"2026-12-03",
                        "scores":[{"currency":c,"CB":None,"2Y":0,"INF":0,"GRO":0,"PRICE":i/10,"RSK":0,"POS":0} for i,c in enumerate(CCY)]}}
def test_models_missing():
    p=F.predictions(fixture())
    assert len(p)==3
    for x in p:
        assert all(v is not None for v in x["scores"].values()) if x["model"].startswith("M03") else all(v is None for v in x["scores"].values())
    assert F.predictions({**fixture(),"slot":{"slot":"test"}})==[]
def test_future_anchor_and_horizons():
    p={**F.predictions(fixture())[0],"recorded_utc":"2026-12-04T06:15:00Z"}
    idx=pd.bdate_range("2026-12-03",periods=25)
    d=pd.DataFrame({c:[i*j/1000 for j in range(len(idx))] for i,c in enumerate(CCY)},index=idx)
    result=F.outcomes(p,d,"2027-01-15T17:00:00Z")
    assert [x["horizon"] for x in result]==[1,5,20]
    assert all(x["anchor_date"]=="2026-12-07" for x in result)
    assert abs(sum(result[0]["relative_log_returns"].values()))<1e-10
    assert F.outcomes(p,d.iloc[10:],"2027-01-15T17:00:00Z")==[]
def test_journal_idempotence(tmp_path):
    db=Store.sqlite(tmp_path/"journal.db");db.init()
    p=F.predictions(fixture())[0]
    assert db.prediction_put(p)
    assert not db.prediction_put(p)
    actual=db.prediction_list()[0]
    assert actual["report_completed_utc"]==p["report_completed_utc"]
    with pytest.raises(ValueError):db.prediction_put(actual)
    with pytest.raises(ValueError):db.outcome_put({"prediction_id":p["prediction_id"],"horizon":1,"anchor_date":"2026-12-04","end_date":"2026-12-05","retrieved_utc":"2026-12-05T17:00:00Z"})
    db.close()
