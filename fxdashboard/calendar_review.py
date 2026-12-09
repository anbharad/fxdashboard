"""Conservative display-only comparison. Never merges or overwrites official events."""
from datetime import timedelta, timezone
from collections import Counter
import re
from fxdashboard.supplementary_calendar import stamp

def normalized(title):
    return " ".join(re.findall(r"\w+",title.casefold()))

def review_snapshot(rows, official, now):
    if not rows:return [],{"status":"EMPTY","count":0}
    try:
        if now.tzinfo is None or now.utcoffset() is None:raise ValueError("clock")
        if any(not now-timedelta(minutes=30)<=stamp(r["generated_utc"])<=now+timedelta(minutes=2) for r in rows):
            return [],{"status":"STALE","count":0}
    except (KeyError,ValueError,TypeError,AttributeError):
        return [],{"status":"INVALID","count":0}
    # Exact title, currency and same explicit reference period only.
    index={}
    for o in official:
        try:
            if not now-timedelta(minutes=30)<=stamp(o["retrieved_utc"])<=now:continue
            if not o.get("reference_period"):continue
            key=(o["currency"],normalized(o["event"]),o["reference_period"])
            index.setdefault(key,set()).add(stamp(o["release_utc"]))
        except (KeyError,ValueError,TypeError,AttributeError):continue
    result=[]
    for r in rows:
        dt=stamp(r["release_utc"])
        if dt<now:continue
        key=(r["currency"],normalized(r["event"]),r.get("reference_period"))
        times=index.get(key,set())
        state="UNMATCHED" if not times else "EXACT_TIME_MATCH" if times=={dt} else "TIMING_CONFLICT"
        result.append(dict(r,comparison=state,official_times=", ".join(t.isoformat() for t in sorted(times))))
    return result,{"status":"CURRENT","count":len(result),"comparison":dict(Counter(r["comparison"] for r in result))}
