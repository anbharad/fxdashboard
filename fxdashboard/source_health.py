"""Session source audit summary, not trading eligibility or a new scoring model."""
from datetime import datetime, timezone
from collections import Counter

GROUPS={
 "official_news":("Official news",60),
 "statistical_calendar":("Official statistical calendar",30),
 "supplementary_calendar":("Supplementary calendar",30),
 "economic_series":("Economic observations",180),
 "calendar_snapshot":("Policy calendar",30),
}
def classify(status):
    s=str(status or "").upper()
    if s in {"FRESH","RECEIVED","OK"}:return "REPORTED_AVAILABLE"
    if s in {"DELAYED","RECEIVED_FALLBACK","RECEIVED_PROVISIONAL","PARTIAL"}:return "PARTIAL_OR_FALLBACK"
    if s in {"STALE","UNAVAILABLE","NOT_CONNECTED","MISSING","SOURCE_ERROR","INVALID","FAILED","ERROR"}:return "UNAVAILABLE_OR_STALE"
    return "UNKNOWN"

def snapshot_age(value,now):
    try:
        dt=datetime.fromisoformat(str(value).replace("Z","+00:00"))
        if dt.tzinfo is None or now.tzinfo is None:return None
        age=(now-dt).total_seconds()/60
        return age if age>=0 else None
    except (ValueError,TypeError):return None

def build(state,now):
    result=[]
    for key,(label,limit) in GROUPS.items():
        timestamp=state.get("calendar_collected_utc" if key=="calendar_snapshot" else key+"_collected_utc")
        age=snapshot_age(timestamp,now)
        snap=state.get(key)
        if snap is None:
            result.append({"group":label,"health":"NOT_COLLECTED","source_status":"NOT_COLLECTED"})
            continue
        _,audit=snap
        audits=[audit] if isinstance(audit,dict) else audit
        for a in audits or [{}]:
            status=a.get("status","UNKNOWN")
            health="AGE_UNKNOWN" if age is None else "REFRESH_REQUIRED" if age>limit else classify(status)
            result.append({"group":label,"currency":a.get("currency",a.get("currency_scope","")),
                "provider":a.get("publisher",a.get("series","")),"source":a.get("source",""),
                "source_status":status,"health":health,"snapshot_age_minutes":round(age,1) if age is not None else None,
                "count":a.get("count"),"note":str(a.get("note",""))[:300]})
    for key,label in (("fx_snapshot","Broker market and macro"),("public_snapshot","ECB reference and macro")):
        snap=state.get(key)
        if snap is None:
            result.append({"group":label,"health":"NOT_COLLECTED","source_status":"NOT_COLLECTED"})
            continue
        age=snapshot_age(snap[0],now)
        for a in snap[-1].to_dict("records"):
            status=a.get("status","UNKNOWN")
            result.append({"group":label,"currency":a.get("ccy",""),"provider":a.get("factor",""),
                "source":a.get("source",""),"source_status":status,
                "health":"AGE_UNKNOWN" if age is None else "REFRESH_REQUIRED" if age>180 else classify(status),
                "snapshot_age_minutes":round(age,1) if age is not None else None,
                "note":str(a.get("note",""))[:300]})
    return result,dict(Counter(r["health"] for r in result))
