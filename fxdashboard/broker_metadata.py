"""Read-only broker metadata and market observation diagnostic; no unit conversion assumptions."""
import pandas as pd
import re
from fxsignal.risk import positive
from fxsignal.params import P

def timestamp_shape(value):
    if value is None:return "MISSING"
    if not isinstance(value,str):return "NON_STRING"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?",value):return "FULL_DATETIME"
    if re.fullmatch(r"\d{2}:\d{2}:\d{2}(?:\.\d+)?",value):return "TIME_ONLY"
    return "OTHER"

def inspect_market(client,pair,now):
    if pair not in P["universe_execute"] or now.tzinfo is None:raise ValueError("Invalid pair or clock")
    result={"pair":pair,"execution_permission":"NOT_GRANTED","checks":{}}
    m=client.market(pair)
    snap=m.get("snapshot",{});rules=m.get("dealingRules",{});instrument=m.get("instrument",{})
    checks=result["checks"]
    # Report the precise reason without exposing raw payloads or substituting receipt time.
    raw=snap.get("updateTimeUTC")
    legacy=snap.get("updateTime")
    result["timestamp_fields"]={"updateTimeUTC":timestamp_shape(raw),"updateTime":timestamp_shape(legacy)}
    checks["quote"]="FAIL"
    reason="UTC_TIMESTAMP_MISSING"
    try:
        bid=float(snap["bid"]);ask=float(snap["offer"])
        if isinstance(snap["bid"],bool) or isinstance(snap["offer"],bool) or not positive(bid) or not positive(ask) or ask<=bid:
            reason="INVALID_BID_ASK"
        elif raw is None:reason="UTC_TIMESTAMP_MISSING"
        elif timestamp_shape(raw)!="FULL_DATETIME":reason="UTC_TIMESTAMP_FORMAT"
        else:
            reason="UTC_TIMESTAMP_INVALID"
            t=pd.Timestamp(raw)
            t=t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
            if pd.isna(t):raise ValueError("Invalid timestamp")
            age=(now-t).total_seconds()
            result["quote_observed_utc"]=t.isoformat()
            result["quote_age_seconds"]=round(age,3)
            if age<0:reason="FUTURE_TIMESTAMP"
            elif age>60:reason="STALE_QUOTE"
            else:
                checks["quote"]="PASS"
                reason="VALID"
    except (ValueError,TypeError,KeyError,OverflowError):
        if "bid" not in snap or "offer" not in snap:reason="BID_ASK_MISSING"
        elif reason=="UTC_TIMESTAMP_MISSING":reason="INVALID_BID_ASK"
    result["quote_reason"]=reason
    checks["market_status"]="PASS" if snap.get("marketStatus")=="TRADEABLE" else "UNVERIFIED"
    for field in ("minDealSize","maxDealSize","minStepDistance","minStopOrProfitDistance","maxStopOrProfitDistance","minGuaranteedStopDistance"):
        item=rules.get(field,{})
        value=item.get("value") if isinstance(item,dict) else None
        unit=item.get("unit") if isinstance(item,dict) else None
        result[field]={"value":value if positive(value) else None,"unit":unit if isinstance(unit,str) else None}
    result["instrument_type"]=instrument.get("type")
    result["contract_size"]=instrument.get("lotSize") if positive(instrument.get("lotSize")) else None
    result["epic"]=instrument.get("epic")
    checks["size_mapping"]="UNVERIFIED"
    result["status"]="REVIEW_REQUIRED"
    return result
