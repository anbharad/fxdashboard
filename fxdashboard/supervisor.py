"""Deterministic orchestration quality gate; no trade authorization."""
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from fxdashboard.storage import canonical

EXPECTED=("currency","economics","calendar","news","intermarket","central_bank")
GOOD={"RECEIVED","RECEIVED_FALLBACK","FRESH","DELAYED","KNOWN_GAP","REVIEWED_NLP","REVIEWED_AI"}
BAD={"UNAVAILABLE","SOURCE_ERROR","SCHEMA_CHANGED","INVALID","STALE","MISSING","NOT_CONNECTED","BLOCKED","PARTIAL"}
def execute(tasks,workers=2):
    """Bounded parallel family execution; record actual wall time and exceptions."""
    if not 1<=workers<=3:raise ValueError("Invalid worker count")
    def run(item):
        name,fn=item
        start=datetime.now(timezone.utc).isoformat();t=monotonic()
        try:value=fn();error=None
        except Exception as exc:value=None;error=type(exc).__name__
        return name,value,error,{"agent":name,"started_utc":start,
            "completed_utc":datetime.now(timezone.utc).isoformat(),"seconds":round(monotonic()-t,3),
            "execution":"FAILED" if error else "COMPLETED","error":error}
    with ThreadPoolExecutor(max_workers=workers) as pool:results=list(pool.map(run,tasks.items()))
    return ({k:v for k,v,e,_ in results if not e},{k:e for k,_,e,_ in results if e},[a for _,_,_,a in results])

def assess(payload):
    rows=[]
    for name in EXPECTED:
        item=payload.get(name)
        if name in payload.get("errors",{}) or item is None:
            rows.append({"agent":name,"status":"UNAVAILABLE","source_count":0,"issues":["Component failed or missing"]})
            continue
        audit=item if name=="central_bank" else item.get("audit",[])
        issues=[];good=0;unknown=0
        for a in audit:
            status=str(a.get("status","UNKNOWN")).upper()
            label=str(a.get("series") or a.get("publisher") or a.get("currency") or (str(a.get("ccy",""))+" "+str(a.get("factor","")))).strip()
            if status in BAD:issues.append(label+": "+status)
            elif status in GOOD:good+=1
            elif name=="central_bank" and status=="UNREVIEWED":
                good+=1;issues.append(label+": UNREVIEWED — availability only")
            else:unknown+=1;issues.append(label+": "+status)
        if not audit:issues.append("No source audit")
        if name=="currency":
            scores=item.get("scores",[])
            blocked=sum(r.get("Combined") is None for r in scores)
            if blocked:issues.append(f"{blocked}/{len(scores)} combined scores blocked")
            if not item.get("price_date"):issues.append("No reference-rate observation")
        if name in ("economics","calendar","news") and not item.get("rows"):issues.append("No observations")
        if name=="intermarket" and not item.get("context"):issues.append("No market context")
        status="PARTIAL" if issues and good else "UNAVAILABLE" if issues else "AVAILABLE"
        rows.append({"agent":name,"status":status,"source_count":len(audit),"usable_source_rows":good,
                     "unknown_status_rows":unknown,"issues":issues})
    return {"status":"DEGRADED" if any(r["status"]!="AVAILABLE" for r in rows) else "AVAILABLE",
            "agents":rows,"trade_authorization":False,
            "notice":"Availability is not evidence of predictive edge or production acceptance."}

def finalize(payload,execution):
    payload=dict(payload);payload["execution"]=execution;payload["quality"]=assess(payload)
    canonical(payload)
    return payload
