"""Opt-in local macro evidence archive. Not a replacement for cloud journal storage."""
import sqlite3,json,hashlib
from dataclasses import asdict
from pathlib import Path
import pandas as pd
from fxsignal.timeutil import berlin_dt
from fxsignal.params import P

def save(path,snapshot):
    start,end=snapshot.started,snapshot.completed
    if any(not isinstance(t,pd.Timestamp) or pd.isna(t) or t.tzinfo is None for t in (start,end)):
        raise ValueError("Timezone-aware capture required")
    day=start.tz_convert("Europe/Berlin").date()
    if not start<=end<=berlin_dt(day,"06:45") or end>pd.Timestamp.now(tz="UTC"):
        raise ValueError("Capture outside daily cutoff")
    # Keep only explicitly selected public macro audit fields, never request URLs or headers.
    fields=("ccy","factor","value","obs","released","status","use","source","fetched","sha256")
    audit=[{k:a.get(k) for k in fields} for a in snapshot.audit]
    payload=json.dumps({"day":str(day),"started":start.isoformat(),"completed":end.isoformat(),
        "parameter_hash":P["_hash"],"macro":asdict(snapshot.macro),"audit":audit,
        "status":"RESEARCH_ONLY"},sort_keys=True,default=str,allow_nan=False)
    digest=hashlib.sha256(payload.encode()).hexdigest()
    path=Path(path).expanduser()
    if not path.parent.is_dir():raise ValueError("Archive parent directory must exist")
    with sqlite3.connect(path,timeout=5) as db:
        db.execute("CREATE TABLE IF NOT EXISTS macro_evidence (digest TEXT PRIMARY KEY, day TEXT NOT NULL, payload TEXT NOT NULL)")
        db.execute("INSERT OR IGNORE INTO macro_evidence VALUES (?,?,?)",(digest,str(day),payload))
    return digest

def list_evidence(path):
    path=Path(path).expanduser()
    if not path.is_file():return []
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=5) as db:
        rows=db.execute("SELECT digest,day,payload FROM macro_evidence ORDER BY day DESC LIMIT 100").fetchall()
    return [{"digest":d,"day":day,"integrity":"MATCH" if hashlib.sha256(p.encode()).hexdigest()==d else "MISMATCH"} for d,day,p in rows]
