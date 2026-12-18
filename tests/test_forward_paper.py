import pandas as pd
import pytest
from fxsignal.params import P
from fxdashboard.forward_paper import validated_observation,summarize
T=pd.Timestamp("2026-12-10T14:00Z")
def fixture():
    return {"status":"RESEARCH_ONLY","parameter_hash":P["_hash"],"execution_permission":"NOT_GRANTED","signals":[{"pair":"EUR/USD","technical_status":"EXECUTABLE","review_status":"REVIEW_CHECKS_PASSED","valid_until":(T+pd.Timedelta(minutes=1)).isoformat(),"research_levels":{"direction":"LONG","entry_ref":1.1,"sl":1.099,"tp":1.103}}]}
def run(review=None,entry=1.1,et=T,xt=T+pd.Timedelta(minutes=5),cost=1):
    return validated_observation(review or fixture(),T-pd.Timedelta(seconds=1),"EUR/USD","LONG",entry,1.102,et,xt,xt,cost)
def test_r_and_costs():
    r=run();r["review_id"]="a"
    assert r["net_r"]==pytest.approx(1.9)
    assert summarize([r])["expectancy_r"]==pytest.approx(1.9)
    assert summarize([r,r])["sample"]==0
def test_reject_expiry_chase_and_missing_review():
    with pytest.raises(ValueError):run(et=T+pd.Timedelta(minutes=2))
    with pytest.raises(ValueError):run(entry=1.1001)
    r=fixture();r["signals"][0]["review_status"]="BLOCKED"
    with pytest.raises(ValueError):run(r)
    with pytest.raises(ValueError):run(cost=-1)
def test_legacy_not_performance():
    assert summarize([{"format":1}])["sample"]==0
