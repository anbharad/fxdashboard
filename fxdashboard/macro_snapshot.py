"""Session-local, point-in-time macro research evidence. No historical reconstruction."""
from dataclasses import dataclass
from copy import deepcopy
import math
from numbers import Real
import pandas as pd
from fxsignal.signal import MacroInputs
from fxsignal.params import CURRENCIES
from fxsignal.risk import positive
from fxsignal.timeutil import berlin_dt

@dataclass
class Snapshot:
    started: pd.Timestamp
    completed: pd.Timestamp
    macro: MacroInputs
    audit: list

def capture(builder, data_dir, clock=None):
    clock=clock or (lambda:pd.Timestamp.now(tz="UTC"))
    started=clock()
    result=builder(started,data_dir)
    completed=clock()
    return Snapshot(started,completed,deepcopy(MacroInputs(result.currencies,result.y2_change_5d_bp,
        result.vix_close,result.vix_5d_change)),deepcopy(result.audit))

def assess(snap,day,now):
    cutoff=berlin_dt(day,"06:45")
    reasons=[]
    if not all(isinstance(t,pd.Timestamp) and t.tzinfo is not None and not pd.isna(t)
               for t in (snap.started,snap.completed,now)):
        return {"status":"BLOCKED","reasons":["INVALID_CLOCK"],"currency_blockers":{}}
    if not snap.started<=snap.completed<=now:reasons.append("INVALID_CAPTURE_ORDER")
    if snap.completed>cutoff:reasons.append("AFTER_DAILY_CUTOFF")
    if snap.started.tz_convert("Europe/Berlin").date()!=day:reasons.append("WRONG_CAPTURE_DAY")
    if now<cutoff:reasons.append("PLAN_NOT_FINAL")
    # Actual collection evidence is different from independently proven publication/vintage history.
    by_currency={}
    for c in CURRENCIES:
        blockers=[]
        x=snap.macro.currencies.get(c)
        if x is None:
            blockers.append("MISSING_CURRENCY")
        else:
            if x.cb_decision not in ("hike","hold","cut"):blockers.append("CB")
            for attr in ("y2_change_20d_bp","cpi_latest","cpi_prior","pmi","cot_pct"):
                o=getattr(x,attr,None)
                if o is None or not o.usable or not isinstance(o.value,Real) or isinstance(o.value,bool) or not math.isfinite(o.value):
                    blockers.append(attr)
            for factor in ("F-CB","F-2Y","F-INF","F-GRO","F-POS"):
                matches=[a for a in snap.audit if a.get("ccy")==c and a.get("factor")==factor]
                if len(matches)!=1 or matches[0].get("use") is not True: blockers.append("AUDIT_"+factor)
        if blockers:by_currency[c]=blockers
    if not positive(snap.macro.vix_close) or not isinstance(snap.macro.vix_5d_change,Real) or isinstance(snap.macro.vix_5d_change,bool) or not math.isfinite(snap.macro.vix_5d_change):
        reasons.append("RISK_REGIME_MISSING")
    # Existing providers expose date/month labels, not complete release timestamps.
    reasons.append("PUBLICATION_VINTAGE_NOT_INDEPENDENTLY_VERIFIED")
    return {"status":"RESEARCH_ONLY" if reasons==["PUBLICATION_VINTAGE_NOT_INDEPENDENTLY_VERIFIED"] else "BLOCKED",
            "reasons":reasons,"currency_blockers":by_currency,
            "cutoff":cutoff.isoformat(),"started":snap.started.isoformat(),"completed":snap.completed.isoformat(),
            "execution_permission":"NOT_GRANTED"}
