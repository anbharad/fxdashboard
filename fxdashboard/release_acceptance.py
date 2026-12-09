"""Operational acceptance: explicit read-only checks, never authorizes orders or deployment."""
import pandas as pd
from fxdashboard.broker import validate_credentials
from fxdashboard.broker_metadata import inspect_market
from fxsignal.params import P

def broker_probe(config,client_factory,clock):
    c=validate_credentials(config)
    if c.get("demo",True) is not True:raise ValueError("Demo only")
    client=client_factory(c["api_key"],c["identifier"],c["password"],demo=True)
    client.login(encrypted=c.get("encrypted",False))
    rows=[]
    for pair in P["universe_execute"]:
        try:
            # Assess after receipt, so network latency cannot make a newer quote look future-dated.
            market=client.market(pair)
            class SnapshotClient:
                def market(self,p):return market
            row=inspect_market(SnapshotClient(),pair,clock())
            rows.append(row)
        except Exception as exc:rows.append({"pair":pair,"status":"UNAVAILABLE","error":type(exc).__name__})
    return rows

def assess(broker_rows,storage,macro_present):
    checks={"demo_quotes":"PASS" if {r.get("pair") for r in broker_rows if r.get("checks",{}).get("quote")=="PASS" and r.get("checks",{}).get("market_status")=="PASS"}==set(P["universe_execute"]) else "UNVERIFIED",
            "hosted_archive_read":"PASS" if storage is True else "UNVERIFIED",
            "current_cutoff_archive":"PASS" if macro_present is True else "UNVERIFIED",
            "broker_size_equivalence":"UNVERIFIED",
            "publication_vintages":"UNVERIFIED",
            "calendar_completeness":"UNVERIFIED",
            "forward_paper_validation":"UNVERIFIED"}
    return {"status":"RESEARCH_ONLY","checks":checks,"execution_permission":"NOT_GRANTED","production_acceptance":"NOT_ESTABLISHED"}
