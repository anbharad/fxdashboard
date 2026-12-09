"""Operational acceptance: explicit read-only checks, never authorizes orders or deployment."""
import pandas as pd
from fxdashboard.broker import validate_credentials,safe_broker_error
from fxdashboard.broker_metadata import inspect_market
from fxsignal.params import P

def broker_probe(config,client_factory,clock):
    c=validate_credentials(config)
    demo=c.get("demo",True)
    environment="DEMO" if demo else "LIVE_READ_ONLY"
    client=client_factory(c["api_key"],c["identifier"],c["password"],demo=demo)
    client.login(encrypted=c.get("encrypted",False))
    rows=[]
    for pair in P["universe_execute"]:
        try:
            # Assess after receipt, so network latency cannot make a newer quote look future-dated.
            market=client.market(pair)
            class SnapshotClient:
                def market(self,p):return market
            row=inspect_market(SnapshotClient(),pair,clock())
            row["environment"]=environment
            rows.append(row)
        except Exception as exc:rows.append({"pair":pair,"environment":environment,"status":"UNAVAILABLE","error":safe_broker_error(exc)})
    from fxdashboard.capital_stream import collect,apply_quotes
    missing=[r["pair"] for r in rows if r.get("checks",{}).get("quote")!="PASS" and r.get("epic")]
    if missing:
        try:apply_quotes(rows,collect(client,missing,clock),clock())
        except Exception as exc:
            for r in rows:
                if r["pair"] in missing:r["streaming_status"]="UNAVAILABLE: "+type(exc).__name__
    from fxdashboard.broker_constraints import constraints
    for row in rows:row["quantity_review"]=constraints(row)
    return rows

def assess(broker_rows,storage,macro_present):
    def quote_status(environment):
        rows=[r for r in broker_rows if r.get("environment")==environment]
        passed={r.get("pair") for r in rows if r.get("checks",{}).get("quote")=="PASS" and r.get("checks",{}).get("market_status")=="PASS"}
        return "PASS" if passed==set(P["universe_execute"]) else "UNVERIFIED"
    checks={"demo_quotes":quote_status("DEMO"),
            "live_readonly_quotes":quote_status("LIVE_READ_ONLY"),
            "hosted_archive_read":"PASS" if storage is True else "UNVERIFIED",
            "current_cutoff_archive":"PASS" if macro_present is True else "UNVERIFIED",
            "broker_size_equivalence":"UNVERIFIED",
            "publication_vintages":"UNVERIFIED",
            "calendar_completeness":"UNVERIFIED",
            "forward_paper_validation":"UNVERIFIED"}
    return {"status":"RESEARCH_ONLY","checks":checks,"execution_permission":"NOT_GRANTED","production_acceptance":"NOT_ESTABLISHED"}
