"""Prospective operator-reported simulation only; R metrics, not account P&L."""
import math
import pandas as pd
from fxsignal.params import P,pip_size
from fxsignal.risk import positive
from fxsignal.timeutil import berlin_date,berlin_dt
from fxdashboard.manual_execution_review import aware

def validated_observation(review,saved,pair,side,entry,exit_price,et,xt,now,cost_pips):
    if not all(aware(t) for t in (saved,et,xt,now)) or not saved<=et<xt<=now:
        raise ValueError("Invalid prospective chronology")
    if review.get("status")!="RESEARCH_ONLY" or review.get("parameter_hash")!=P["_hash"] or review.get("execution_permission")!="NOT_GRANTED":
        raise ValueError("Invalid research reference")
    if pair not in P["universe_execute"] or side not in ("LONG","SHORT") or not positive(entry) or not positive(exit_price):
        raise ValueError("Invalid prices or pair")
    if isinstance(cost_pips,bool) or not isinstance(cost_pips,(float,int)) or not math.isfinite(cost_pips) or cost_pips<0:
        raise ValueError("Explicit nonnegative modeled round-trip costs required")
    if berlin_date(et)!=berlin_date(saved) or xt>berlin_dt(berlin_date(et),P["P12_hard_exit"]):
        raise ValueError("Outside same-day hard exit")
    if not any(berlin_dt(berlin_date(et),w[0])<=et<=berlin_dt(berlin_date(et),w[1]) for w in P["windows"][pair]):
        raise ValueError("Outside frozen entry window")
    matches=[s for s in review.get("signals",[]) if s.get("pair")==pair and s.get("technical_status")=="EXECUTABLE" and s.get("review_status")=="REVIEW_CHECKS_PASSED" and s.get("research_levels",{}).get("direction")==side]
    if len(matches)!=1:raise ValueError("No unique manually reviewed technical candidate")
    s=matches[0];expiry=pd.Timestamp(s.get("valid_until"))
    if not aware(expiry) or et>expiry:raise ValueError("Expired candidate")
    levels=s["research_levels"];ref,sl,tp=(levels.get(k) for k in ("entry_ref","sl","tp"))
    if not all(positive(x) for x in (ref,sl,tp)):raise ValueError("Missing planned levels")
    sign=1 if side=="LONG" else -1
    if sign*(ref-sl)<=0 or sign*(tp-ref)<=0 or sign*(entry-sl)<=0 or sign*(tp-entry)<=0:
        raise ValueError("Invalid stop/target geometry")
    # Conservative research tolerance, not a change to the strategy's chase rule.
    deviation=abs(entry-ref)/pip_size(pair)
    if deviation>P["P32_slippage_pips"][pair]+1e-8:raise ValueError("Entry outside research deviation tolerance")
    risk=abs(entry-sl);gross=sign*(exit_price-entry)/risk
    net=gross-cost_pips*pip_size(pair)/risk
    return {"format":2,"pair":pair,"side":side,"entry_price":float(entry),"exit_price":float(exit_price),
            "entry_utc":et.isoformat(),"exit_utc":xt.isoformat(),"planned_entry":float(ref),"planned_stop":float(sl),"planned_target":float(tp),
            "entry_deviation_pips":float(deviation),"modeled_cost_pips":float(cost_pips),"gross_r":float(gross),"net_r":float(net),
            "parameter_hash":P["_hash"],"source":"OPERATOR_REPORTED_VALIDATED_SIMULATION","actual_fill":False,
            "execution_permission":"NOT_GRANTED","broker_mapping_verified":False}

def record_validated(db,review_id,pair,side,entry,exit_price,et,xt,now,cost_pips):
    refs=[r for r in db.list("entry_research_review",100) if r["id"]==review_id]
    if len(refs)!=1:raise ValueError("Unknown recent review")
    body=validated_observation(db.read(review_id),pd.Timestamp(refs[0]["recorded_utc"]),pair,side,entry,exit_price,et,xt,now,cost_pips)
    body["review_id"]=review_id
    # Stable identity on review + pair, preventing multiple outcomes in this UI.
    # DB content-addressed IDs do not enforce business-key uniqueness concurrently.
    for r in db.list("paper_trade_observation",100):
        old=db.read(r["id"])
        if old.get("review_id")==review_id and old.get("pair")==pair:
            if old==body:return r["id"],False
            raise ValueError("Existing outcome for this review and pair")
    return db.put("paper_trade_observation",xt.isoformat(),body)

def summarize(rows):
    # Exclude legacy observations and conflicting duplicate review/pair outcomes entirely.
    groups={}
    for r in rows:
        if r.get("format")!=2 or r.get("source")!="OPERATOR_REPORTED_VALIDATED_SIMULATION" or r.get("actual_fill") is not False or r.get("parameter_hash")!=P["_hash"]:continue
        key=(r.get("review_id"),r.get("pair"))
        if not key[0] or key[1] not in P["universe_execute"]:continue
        groups.setdefault(key,[]).append(r)
    accepted=[]
    for group in groups.values():
        if len(group)!=1:continue
        r=group[0];x=r.get("net_r")
        if isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and aware(pd.Timestamp(r.get("exit_utc"))):accepted.append(r)
    accepted.sort(key=lambda r:pd.Timestamp(r["exit_utc"]))
    v=[r["net_r"] for r in accepted];win=sum(x for x in v if x>0);loss=-sum(x for x in v if x<0)
    cum=peak=dd=0.0
    for x in v:
        cum+=x;peak=max(peak,cum);dd=max(dd,peak-cum)
    return {"sample":len(v),"net_total_r":sum(v),"win_rate_pct":100*sum(x>0 for x in v)/len(v) if v else None,
            "expectancy_r":sum(v)/len(v) if v else None,"profit_factor":win/loss if loss else None,
            "max_drawdown_r":dd if v else None,"conflicting_keys":sum(len(g)>1 for g in groups.values()),
            "sample_scope":"LATEST_100_ARCHIVE_ROWS_ONLY","source":"OPERATOR_REPORTED_SIMULATION","actual_performance_verified":False}
