"""Read-only broker metadata and market observation diagnostic; no unit conversion assumptions."""
import pandas as pd
from fxsignal.risk import positive
from fxsignal.params import P

def inspect_market(client,pair,now):
    if pair not in P["universe_execute"] or now.tzinfo is None:raise ValueError("Invalid pair or clock")
    result={"pair":pair,"execution_permission":"NOT_GRANTED","checks":{}}
    m=client.market(pair)
    snap=m.get("snapshot",{});rules=m.get("dealingRules",{});instrument=m.get("instrument",{})
    checks=result["checks"]
    try:
        bid=float(snap["bid"]);ask=float(snap["offer"])
        raw=snap["updateTimeUTC"]
        if not isinstance(raw,str) or "T" not in raw:raise ValueError()
        t=pd.Timestamp(raw)
        t=t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
        checks["quote"]="PASS" if positive(bid) and positive(ask) and ask>bid and pd.Timedelta(0)<=now-t<=pd.Timedelta(seconds=60) else "FAIL"
        result["quote_observed_utc"]=t.isoformat()
    except (ValueError,TypeError,KeyError,OverflowError):checks["quote"]="FAIL"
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
