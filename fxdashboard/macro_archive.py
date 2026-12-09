"""Persist cutoff evidence through the existing protected research archive."""
from dataclasses import asdict
import pandas as pd
from fxsignal.params import P
from fxsignal.timeutil import berlin_dt
from fxdashboard.storage import canonical
from fxdashboard.macro_snapshot import Snapshot

def payload(snap):
    start,end=snap.started,snap.completed
    if any(not isinstance(t,pd.Timestamp) or pd.isna(t) or t.tzinfo is None for t in (start,end)):
        raise ValueError("Invalid acquisition clock")
    day=start.tz_convert("Europe/Berlin").date()
    if not start<=end<=berlin_dt(day,"06:45") or end>pd.Timestamp.now(tz="UTC"):
        raise ValueError("Capture outside cutoff")
    fields=("ccy","factor","value","obs","released","status","use","source","fetched","sha256")
    body={"format":1,"day":str(day),"started":start.isoformat(),"completed":end.isoformat(),
          "parameter_hash":P["_hash"],"macro":asdict(snap.macro),
          "audit":[{k:r.get(k) for k in fields} for r in snap.audit],
          "status":"RESEARCH_ONLY","publication_vintage_verified":False}
    canonical(body)
    return body

def persist(db,snap):
    return db.put("entry_macro_snapshot",snap.completed.isoformat(),payload(snap))
