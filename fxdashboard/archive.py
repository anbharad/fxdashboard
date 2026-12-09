"""Explicit allowlisted archive payloads. Never serialize the entire Streamlit session."""
from dataclasses import asdict
from datetime import datetime,timezone
import json
import pandas as pd
from fxdashboard import __version__
from fxdashboard.storage import timestamp
from fxdashboard import intermarket as M

def records(df):
    return json.loads(df.to_json(orient="records",date_format="iso"))

def stamp(now=None):
    return timestamp(now or datetime.now(timezone.utc))

def envelope(asof,payload):
    return {"asof_utc":stamp(asof),"payload":{"application_version":__version__,**payload}}

def currency_bundle(now,source,model,weights,effective,omitted,price_as_of,table,pairs,audit,markdown):
    # Only public ECB mode is permitted by caller. This service independently checks source label.
    if not source.startswith("ECB daily reference rates + macro sources"):raise ValueError("Only public reference-rate snapshots can be archived")
    return {
        "currency_snapshot":envelope(now,{"source":source,"model":model,"requested_weights":dict(weights),
          "effective_weights":dict(effective),"omitted":list(omitted),"price_observation":price_as_of,
          "scores":records(table.rename_axis("currency").reset_index()),"pairs":records(pairs),
          "audit":records(audit.reindex(columns=["ccy","factor","status","value","obs","source","fetched","sha256"]))}),
        "daily_report":envelope(now,{"source":source,"model":model,"markdown":markdown,
          "requested_weights":dict(weights),"effective_weights":dict(effective),"price_observation":price_as_of})
    }

def candidates(state):
    out={}
    snap=state.get("entry_macro_snapshot")
    if snap is not None:
        from fxdashboard.macro_archive import payload
        try:out["entry_macro_snapshot"]={"asof_utc":stamp(snap.completed),"payload":payload(snap)}
        except (ValueError,TypeError):pass
    rows,audit=state.get("economic_series",([],[]))
    if rows:out["macro_observations"]=envelope(max(r["retrieved_utc"] for r in rows),{"rows":rows,"audit":audit})
    rows,audit=state.get("official_news",([],[]))
    if rows:out["news_metadata"]=envelope(max(r["retrieved_utc"] for r in rows),{"rows":rows,"audit":audit})
    rows,audit=state.get("calendar_snapshot",([],[]))
    if rows and state.get("calendar_collected_utc"):
        out["calendar"]=envelope(state["calendar_collected_utc"],{"rows":rows,"audit":audit})
    docs=state.get("cb_documents",{})
    if docs and state.get("cb_archive_utc"):
        proposals=state.get("cb_proposals",{})
        approvals=state.get("cb_approvals",{})
        out["cb_evidence"]=envelope(state["cb_archive_utc"],{
            "documents":[asdict(d) for d in docs.values()],
            "previous_documents":[asdict(d) for d in state.get("cb_previous",{}).values()],
            "proposals":{c:p for c,p in proposals.items() if c in docs and p.get("source_sha256")==docs[c].sha256},
            "approvals":{c:{"approved_utc":r["approved_utc"],"source_sha256":r["document"].sha256}
                         for c,r in approvals.items() if c in docs and r["document"].sha256==docs[c].sha256},
            "errors":dict(state.get("cb_errors",{})),
            "note":"Archived evidence only; does not restore or automatically authorize approvals."})
    series,fx,audit=state.get("intermarket_snapshot",({},pd.DataFrame(),[]))
    if series and state.get("intermarket_collected_utc"):
        # Only derived context/correlations and source audit; no raw third-party price histories.
        out["intermarket_context"]=envelope(state["intermarket_collected_utc"],{
            "context":M.context(series),"correlations":M.correlations(series,fx,audit),"audit":audit,
            "note":"Descriptive derived observations; verify publisher data usage rights before sharing."})
    for k,v in state.get("public_archive_bundle",{}).items():
        if k in ("currency_snapshot","daily_report"):out[k]=v
    return out
