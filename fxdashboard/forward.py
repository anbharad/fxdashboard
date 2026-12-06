"""Prospective reference-rate research journal, not a trading backtest.
Conservative endpoint rule: first common ECB observation DATE strictly after
actual durable prediction recording date (Berlin). Never use same-day fixes.
"""
from datetime import datetime,timezone
from hashlib import sha256
import math
import pandas as pd
import numpy as np
from fxsignal.intelligence import CCY, MODELS
from fxdashboard.storage import canonical,timestamp
VERSION="ecb-forward-v1"
HORIZONS=(1,5,20)
MODELS_FIXED={k:dict(v) for k,v in MODELS.items() if k.startswith(("M01 ","M02 ","M03 "))}
def predictions(report):
    """Use only factors already recorded in the report; no hindsight re-fetch."""
    if report.get("slot",{}).get("slot") not in ("eu_morning","us_premarket"):return []
    c=report.get("currency",{})
    rows=c.get("scores",[])
    if not c.get("price_date") or len(rows)!=len(CCY):return []
    if set(r["currency"] for r in rows)!=set(CCY):raise ValueError("Invalid currency universe")
    completed=pd.Timestamp(timestamp(report["completed_utc"]))
    snapshot=pd.Timestamp(timestamp(c["snapshot_utc"]))
    price_date=pd.Timestamp(c["price_date"])
    if snapshot>completed or price_date.tzinfo is not None or price_date.date()>snapshot.tz_convert("Europe/Berlin").date():
        raise ValueError("Invalid observation chronology")
    if (snapshot.tz_convert("Europe/Berlin").date()-price_date.date()).days>7:return []
    out=[]
    for model,w in MODELS_FIXED.items():
        scores={}
        for r in rows:
            vals=[(r.get(k),weight) for k,weight in w.items() if weight>0]
            scores[r["currency"]]=sum(float(v)*weight for v,weight in vals) if all(v is not None and math.isfinite(float(v)) for v,weight in vals) else None
        # Keep blocked models as explicit coverage observations, not neutral scores.
        out.append({"prediction_id":sha256(canonical([VERSION,report["report_id"],model]).encode()).hexdigest(),
                    "protocol":VERSION,"report_id":report["report_id"],"model":model,"weights":w,
                    "report_completed_utc":completed.isoformat(),"snapshot_utc":snapshot.isoformat(),
                    "price_date":str(price_date.date()),"scores":scores,
                    "report_sha256":sha256(canonical(report).encode()).hexdigest()})
    return out

def outcomes(pred,levels,retrieved_utc):
    """Observe common daily reference intervals; no same-day anchor or imputation.
    Retention gaps fail closed: first available day must be within 7 days of record.
    Outcomes are not executable trade returns; reference rates have no spread.
    """
    now=pd.Timestamp(timestamp(retrieved_utc))
    recorded=pd.Timestamp(timestamp(pred["recorded_utc"]))
    if recorded>now:raise ValueError("Acquisition predates prediction")
    if levels.index.tz is not None or levels.index.duplicated().any():raise ValueError("Expected unique daily dates")
    if not set(CCY)<=set(levels.columns):raise ValueError("Missing currency columns")
    d=levels[CCY].sort_index().replace([np.inf,-np.inf],np.nan).dropna()
    cutoff=pd.Timestamp(recorded.tz_convert("Europe/Berlin").date())
    d=d.loc[(d.index>cutoff)&(d.index<=pd.Timestamp(now.tz_convert("Europe/Berlin").date()))]
    if d.empty or (d.index[0]-cutoff).days>7:return []
    # ECB normally has only weekend/holiday gaps; avoid silent long intervals.
    if len(d)>1:
        gaps=d.index.to_series().diff().dt.days
        bad=np.flatnonzero(gaps.gt(4).to_numpy())
        if len(bad):d=d.iloc[:bad[0]]
    out=[]
    for h in HORIZONS:
        if len(d)<=h:continue
        rel=d.iloc[h]-d.iloc[0];rel=rel-rel.mean()
        out.append({"prediction_id":pred["prediction_id"],"horizon":h,
                    "anchor_date":str(d.index[0].date()),"end_date":str(d.index[h].date()),
                    "retrieved_utc":now.isoformat(),"relative_log_returns":{c:float(rel[c]) for c in CCY}})
    return out
