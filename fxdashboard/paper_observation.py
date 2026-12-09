"""Operator-reported simulated trade observations linked to prospective research.
No real fills, monetary P&L, automatic orders or profitability certification.
"""
import pandas as pd
from fxsignal.params import P
from fxsignal.risk import positive

def record(db,review_id,pair,side,entry,exit_price,entry_time,exit_time,now):
    if any(not isinstance(t,pd.Timestamp) or pd.isna(t) or t.tzinfo is None for t in (entry_time,exit_time,now)):
        raise ValueError("Timezone-aware timestamps required")
    if not entry_time<exit_time<=now:raise ValueError("Invalid paper chronology")
    if pair not in P["universe_execute"] or side not in ("LONG","SHORT") or not positive(entry) or not positive(exit_price):
        raise ValueError("Invalid paper observation")
    refs=[x for x in db.list("entry_research_review",100) if x["id"]==review_id]
    if not refs:raise ValueError("Unknown recent research decision")
    saved=pd.Timestamp(refs[0]["recorded_utc"])
    review=db.read(review_id)
    if not review or review.get("status")!="RESEARCH_ONLY" or review.get("parameter_hash")!=P["_hash"] or entry_time<saved:
        raise ValueError("Research decision must precede simulated entry")
    candidates=[x for x in review["signals"] if x["pair"]==pair and x.get("technical_status")=="EXECUTABLE"
                and x.get("research_levels",{}).get("direction")==side]
    if not candidates:raise ValueError("No matching technical research candidate")
    change=(exit_price-entry)/entry*(1 if side=="LONG" else -1)*100
    body={"format":1,"review_id":review_id,"pair":pair,"side":side,"entry_price":float(entry),
          "exit_price":float(exit_price),"entry_utc":entry_time.isoformat(),"exit_utc":exit_time.isoformat(),
          "gross_price_change_pct":float(change),"parameter_hash":P["_hash"],
          "source":"OPERATOR_REPORTED_SIMULATION","actual_fill":False,"costs_included":False,
          "execution_permission":"NOT_GRANTED"}
    # Exact repetitions deduplicate by payload and exit time. No performance aggregation of self-reports.
    return db.put("paper_trade_observation",exit_time.isoformat(),body)
