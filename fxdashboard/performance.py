"""Descriptive prospective evaluation, never a trading authorization."""
from collections import defaultdict
import math
import pandas as pd
from fxdashboard.forward import CCY,HORIZONS,VERSION,MODELS_FIXED
MIN_CURRENCIES=4
MIN_NONOVERLAP=30

def finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

def evaluate(pred,outcome):
    if pred["prediction_id"]!=outcome["prediction_id"]:raise ValueError("Prediction/outcome mismatch")
    if pred["protocol"]!=VERSION or pred["model"] not in MODELS_FIXED or pred["weights"]!=MODELS_FIXED[pred["model"]]:
        raise ValueError("Unexpected protocol or model weights")
    h=outcome["horizon"]
    if h not in HORIZONS:raise ValueError("Invalid horizon")
    recorded=pd.Timestamp(pred["recorded_utc"])
    retrieved=pd.Timestamp(outcome["retrieved_utc"])
    if recorded.tzinfo is None or retrieved.tzinfo is None:raise ValueError("Missing timezone")
    anchor=pd.Timestamp(outcome["anchor_date"]).date()
    end=pd.Timestamp(outcome["end_date"]).date()
    if not recorded.tz_convert("Europe/Berlin").date()<anchor<end<=retrieved.tz_convert("Europe/Berlin").date():
        raise ValueError("Invalid outcome chronology")
    s=pred["scores"];r=outcome["relative_log_returns"]
    if set(s)!=set(CCY) or set(r)!=set(CCY) or not all(finite(v) for v in r.values()):
        raise ValueError("Invalid currency universe or outcomes")
    if abs(sum(r.values()))>1e-8:raise ValueError("Outcomes not basket-relative")
    valid=[c for c in CCY if finite(s[c])]
    n=len(valid)
    row={"prediction_id":pred["prediction_id"],"model":pred["model"],"session":pred["report_id"].split(":")[-1],
         "horizon":h,"anchor":str(anchor),"end":str(end),"coverage":n/len(CCY),"n":n,
         "rank_ic":None,"directional_accuracy":None,"directional_n":0,"spread_log_return":None}
    if n<MIN_CURRENCIES:return row
    a=pd.Series({c:s[c] for c in valid},dtype=float)
    b=pd.Series({c:r[c] for c in valid},dtype=float)
    if a.nunique()>1 and b.nunique()>1:
        row["rank_ic"]=float(a.rank().corr(b.rank()))
    # Exclude exact-zero forecasts and realized outcomes, report denominator.
    nz=(a!=0)&(b!=0)
    if nz.any():
        row["directional_accuracy"]=float(((a[nz]>0)==(b[nz]>0)).mean())
        row["directional_n"]=int(nz.sum())
    # Equal weight all tied extrema, no arbitrary tie-breaking.
    if a.max()>a.min():
        row["spread_log_return"]=float(b[a==a.max()].mean()-b[a==a.min()].mean())
    return row

def nonoverlap(rows):
    # Deterministic greedy selection; touching endpoints are allowed.
    selected=[];end=None
    for r in sorted(rows,key=lambda x:(x["end"],x["anchor"],x["prediction_id"])):
        if end is None or r["anchor"]>=end:
            selected.append(r);end=r["end"]
    return selected

def summarize(predictions,outcomes):
    by_id={p["prediction_id"]:p for p in predictions}
    if len(by_id)!=len(predictions):raise ValueError("Duplicate predictions")
    groups=defaultdict(list);counts=defaultdict(int);seen=set()
    for p in predictions:
        for h in HORIZONS:counts[(p["model"],p["report_id"].split(":")[-1],h)]+=1
    for o in outcomes:
        k=(o["prediction_id"],o["horizon"])
        if k in seen:raise ValueError("Duplicate outcome")
        seen.add(k)
        if o["prediction_id"] not in by_id:raise ValueError("Unknown prediction")
        r=evaluate(by_id[o["prediction_id"]],o)
        groups[(r["model"],r["session"],r["horizon"])].append(r)
    result=[]
    def mean(rows,key):
        v=[r[key] for r in rows if r[key] is not None]
        return sum(v)/len(v) if v else None
    for (model,session,h),total in sorted(counts.items()):
        rows=groups[(model,session,h)]
        usable=[r for r in rows if r["rank_ic"] is not None]
        independent=nonoverlap(usable)
        result.append({"model":model,"session":session,"horizon":h,"predictions":total,
            "matured":len(rows),"rank_eligible":len(usable),"nonoverlap_rank_n":len(independent),
            "mean_coverage_matured":mean(rows,"coverage"),"mean_rank_ic":mean(usable,"rank_ic"),
            "nonoverlap_mean_rank_ic":mean(independent,"rank_ic"),
            "mean_directional_accuracy":mean(rows,"directional_accuracy"),
            "directional_n":sum(r["directional_n"] for r in rows),
            "mean_spread_log_return":mean(rows,"spread_log_return"),
            "status":"INSUFFICIENT_SAMPLE" if len(independent)<MIN_NONOVERLAP else "DESCRIPTIVE_ONLY"})
    return result

def load(db,max_predictions=2000):
    """Bounded latest-cohort report; never silently present truncated history."""
    if not 1<=max_predictions<=10000:raise ValueError("Invalid limit")
    preds=[];offset=0
    while len(preds)<max_predictions:
        page=db.prediction_list(min(500,max_predictions-len(preds)),offset)
        preds.extend(page);offset+=len(page)
        if not page or len(page)<min(500,max_predictions-(len(preds)-len(page))):break
    truncated=bool(db.prediction_list(1,len(preds)))
    outcomes=[o for p in preds for o in db.outcome_list(p["prediction_id"])]
    return {"rows":summarize(preds,outcomes),"prediction_count":len(preds),"truncated":truncated,
            "notice":"Descriptive ECB reference-rate results only; overlapping intervals, small samples, missing scores and no trading costs. No statistical significance or trade authorization."}
