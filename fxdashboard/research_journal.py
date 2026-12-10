"""Append-only prospective research decisions, not actual fills or trade outcomes."""
import pandas as pd
from fxsignal.params import P
from fxsignal.timeutil import berlin_date

def persist(db,observed,result,now):
    if any(not isinstance(t,pd.Timestamp) or pd.isna(t) or t.tzinfo is None for t in (observed,now)):
        raise ValueError("Invalid clock")
    if not pd.Timedelta(0)<=now-observed<=pd.Timedelta(seconds=60):
        raise ValueError("Research decision expired")
    if result.get("status")!="RESEARCH_ONLY" or result.get("execution_permission")!="NOT_GRANTED":
        raise ValueError("Only completed research assessments")
    # Explicit whitelist: no account balance, credentials, raw quotes or actual trades.
    plans=[{"pair":p["pair"],"tier":p.get("tier"),"direction":p.get("direction"),"eligible":p.get("eligible") is True} for p in result["plans"]]
    signals=[{"pair":p["pair"],"technical_status":p["technical_status"],"research_levels":p.get("research_levels",{}),"valid_until":p.get("valid_until"),
              "review_status":p.get("review",{}).get("status"),"broker_status":p.get("broker_review",{}).get("status"),
              "final_decision":p.get("final_decision")} for p in result["signals"]]
    body={"format":1,"day":str(berlin_date(observed)),"observed_utc":observed.isoformat(),"parameter_hash":P["_hash"],
          "primary":result.get("primary"),"backup":result.get("backup"),"plans":plans,"signals":signals,
          "status":"RESEARCH_ONLY","execution_permission":"NOT_GRANTED","actual_fill":False}
    return db.put("entry_research_review",observed.isoformat(),body)
