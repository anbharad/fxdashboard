from fxdashboard.broker_constraints import constraints,check_candidate
from fxdashboard.archive_write_probe import write_probe
from fxdashboard.storage import Store
import pytest

ROW={"pair":"EUR/USD","epic":"EURUSD","instrument_type":"CURRENCIES","contract_size":1,
     "minDealSize":{"value":100,"unit":"POINTS"},"maxDealSize":{"value":45000000,"unit":"POINTS"},
     "minStopOrProfitDistance":{"value":5,"unit":"POINTS"},
     "maxStopOrProfitDistance":{"value":100,"unit":"PERCENTAGE"}}

def test_metadata_not_mapping():
    r=constraints(ROW)
    assert r["quantity_metadata"]=="AVAILABLE" and r["quantity_mapping"]=="UNVERIFIED"

def test_no_assumption_pass():
    r=check_candidate(ROW,100,1.1,1.099)
    assert r["status"]=="BLOCKED" and "QUANTITY_INCREMENT_UNVERIFIED" in r["reasons"]

def test_bounds():
    r=check_candidate(ROW,99,1.1,1.0999,quantity_step=1,price_per_point=.0001)
    assert "QUANTITY_BOUNDS" in r["reasons"] and "minStopOrProfitDistance_BOUND" in r["reasons"]

def test_illustrative_only():
    r=check_candidate(ROW,100,1.1,1.099,quantity_step=1,price_per_point=.0001)
    assert r["status"]=="ILLUSTRATIVE_CHECKS_PASSED" and r["execution_permission"]=="NOT_GRANTED"

def test_write_probe_rollback(tmp_path):
    db=Store.sqlite(tmp_path/"fixture.db");db.init()
    try:
        r=write_probe(db)
        assert r["status"]=="PASS" and r["durable_commit_verified"] is False
        assert db.list("entry_macro_snapshot")==[]
    finally:db.close()
