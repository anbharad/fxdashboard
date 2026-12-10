import pandas as pd
from fxdashboard.final_evidence import candidate_constraints,policy_day_restrictions,provenance_summary
from types import SimpleNamespace
T=pd.Timestamp("2026-12-10T12:00Z")
def test_mapping_never_assumed():
    row={"pair":"EUR/USD","epic":"EURUSD","instrument_type":"CURRENCIES","contract_size":1,"checks":{"market_status":"PASS"},"metadata_observed_utc":T.isoformat(),"minDealSize":{"unit":"POINTS","value":100},"maxDealSize":{"unit":"POINTS","value":100000}}
    out=candidate_constraints({"pair":"EUR/USD","units":1000,"entry_ref":1.1,"sl":1.09},{"EUR/USD":row},T)
    assert out["status"]=="BLOCKED" and out["illustrative_only"]["quantity_mapping"]=="UNVERIFIED"
    assert "BROKER_METADATA_STALE" in candidate_constraints({"pair":"EUR/USD"},{"EUR/USD":row},T+pd.Timedelta(seconds=61))["reasons"]
def test_policy_date_blocks_without_inventing_time():
    row={"currency":"CHF","date":"2026-12-10","retrieved_utc":T.isoformat()}
    assert policy_day_restrictions([row],T)==["CHF"]
    assert policy_day_restrictions([row],T+pd.Timedelta(minutes=31))==[]
def test_hash_does_not_prove_vintage():
    assert provenance_summary(SimpleNamespace(audit=[{"sha256":"abc","released":"2026-12-09"}]))[0]["vintage_status"]=="UNVERIFIED"
