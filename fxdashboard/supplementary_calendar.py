"""Supplementary calendar only. Provider assertions are not official confirmation."""
import json
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from zoneinfo import ZoneInfo
from collections import Counter
from fxdashboard.economic_data import get

SOURCE="https://showmytrades.com/api/public/calendar/v1"
CURRENCIES=("USD","EUR","GBP","JPY","CHF","AUD")
PARAMS={"currency":",".join(CURRENCIES),"impact":"high,medium","days":30,"format":"json"}

def stamp(value):
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:raise ValueError("Missing timezone")
    return dt.astimezone(timezone.utc)

def parse(raw,now,days=30):
    if now.tzinfo is None or now.utcoffset() is None:raise ValueError("Missing clock timezone")
    data=json.loads(raw)
    generated=stamp(data["generated_at"])
    if not now-timedelta(minutes=30)<=generated<=now+timedelta(minutes=2):
        raise ValueError("Stale or future provider snapshot")
    start,end=stamp(data["from"]),stamp(data["to"])
    events=data["events"]
    if not isinstance(events,list) or len(events)!=data["count"] or len(events)>3000 or not start<=generated<=end:
        raise ValueError("Invalid calendar envelope")
    rows={};seen=set();rejected=Counter()
    for e in events:
        try:
            if e["currency"] not in CURRENCIES or e["impact"] not in ("high","medium"):
                rejected["outside_scope"]+=1;continue
            if e["status"]!="scheduled":
                rejected["not_scheduled"]+=1;continue
            dt=stamp(e["time"])
            if type(e["ts"]) is not int or dt.timestamp()!=e["ts"] or not start<=dt<=end:
                raise ValueError("Timestamp mismatch")
            if not now<=dt<=now+timedelta(days=min(days,30)):
                rejected["outside_horizon"]+=1;continue
            eid,title=e["id"],e["title"]
            if not isinstance(eid,str) or not eid.strip() or len(eid)>250 or not isinstance(title,str) or not title.strip() or len(title)>300:
                raise ValueError("Invalid event identity")
            if eid in seen:raise ValueError("Duplicate event ID")
            seen.add(eid)
            rows[eid]={"currency":e["currency"],"event":title,"provider_id":eid,"impact":e["impact"],
                       "release_utc":dt.isoformat(),"berlin_time":dt.astimezone(ZoneInfo("Europe/Berlin")).isoformat(),
                       "status":"PROVISIONAL","provider_confidence":str(e.get("confidence",""))[:80],
                       "reference_period":str(e.get("period",""))[:40],"source":SOURCE,
                       "retrieved_utc":now.astimezone(timezone.utc).isoformat(),
                       "generated_utc":generated.isoformat(),"sha256":sha256(raw).hexdigest()}
        except (KeyError,TypeError,ValueError,AttributeError,OverflowError):
            rejected["invalid_record"]+=1
    # A duplicate or malformed eligible record makes the snapshot ambiguous.
    if rejected["invalid_record"]:raise ValueError("Invalid or duplicate event records")
    return sorted(rows.values(),key=lambda r:(r["release_utc"],r["currency"],r["provider_id"])),dict(rejected)

def collect(now,days=30):
    audit={"publisher":"ShowMyTrades","source":SOURCE,"count":0}
    try:
        rows,rejected=parse(get(SOURCE,PARAMS),now,days)
        return rows,dict(audit,count=len(rows),status="RECEIVED_PROVISIONAL" if rows else "NO_MATCHING_EVENTS",
                         coverage=dict(Counter(r["currency"] for r in rows)),rejected=rejected,
                         note="Supplementary only; not official confirmation or complete event-risk coverage")
    except Exception as exc:return [],dict(audit,status="UNAVAILABLE",note=type(exc).__name__)
