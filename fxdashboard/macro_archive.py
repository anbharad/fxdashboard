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

def restore(body,now):
    """Restore only same-day cutoff evidence with matching frozen parameters."""
    from fxsignal.signal import MacroInputs
    from fxsignal.macro import CurrencyInputs,Obs
    if body.get("format")!=1 or body.get("parameter_hash")!=P["_hash"] or body.get("status")!="RESEARCH_ONLY":
        raise ValueError("Incompatible archive")
    start,end=pd.Timestamp(body["started"]),pd.Timestamp(body["completed"])
    if any(pd.isna(t) or t.tzinfo is None for t in (start,end,now)):
        raise ValueError("Invalid archive timestamps")
    day=now.tz_convert("Europe/Berlin").date()
    if body["day"]!=str(day) or start.tz_convert("Europe/Berlin").date()!=day or not start<=end<=min(now,berlin_dt(day,"06:45")):
        raise ValueError("Archive is not current cutoff evidence")
    raw=dict(body["macro"])
    cur={}
    for c,values in raw["currencies"].items():
        values=dict(values)
        for key in ("y2_change_20d_bp","cpi_latest","cpi_prior","pmi","cot_pct"):
            if values.get(key) is not None:values[key]=Obs(**values[key])
        cur[c]=CurrencyInputs(**values)
    raw["currencies"]=cur
    if raw.get("replay") or raw.get("pmi_available") is not True:
        raise ValueError("Replay or incomplete model configuration")
    return Snapshot(start,end,MacroInputs(**raw),body["audit"])

def latest_today(db,now):
    """Latest current-day snapshot that was durably recorded by cutoff."""
    day=now.tz_convert("Europe/Berlin").date()
    cutoff=berlin_dt(day,"06:45")
    for row in db.list("entry_macro_snapshot",100):
        recorded=pd.Timestamp(row["recorded_utc"])
        if recorded.tzinfo is None or recorded>cutoff or recorded>now:continue
        body=db.read(row["id"])
        if body is None or body.get("day")!=str(day):continue
        snap=restore(body,now)
        if not snap.completed<=recorded:raise ValueError("Archive chronology mismatch")
        return snap
    return None
