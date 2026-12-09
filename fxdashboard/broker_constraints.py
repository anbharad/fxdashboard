"""Broker constraint review, not an independently verified contract mapping."""
from decimal import Decimal
from fxsignal.risk import positive
from fxsignal.connectors.capital import epic_for
from fxsignal.params import P

def rule(row,key,unit):
    v=row.get(key,{})
    if isinstance(v,dict) and v.get("unit")==unit and positive(v.get("value")):
        return Decimal(str(v["value"]))
    return None

def constraints(row):
    pair=row.get("pair")
    lo,hi=rule(row,"minDealSize","POINTS"),rule(row,"maxDealSize","POINTS")
    compatible=(pair in P["universe_execute"] and row.get("epic")==epic_for(pair)
        and row.get("instrument_type")=="CURRENCIES" and positive(row.get("contract_size"))
        and lo is not None and hi is not None and lo<=hi)
    return {"quantity_metadata":"AVAILABLE" if compatible else "UNVERIFIED",
            "minimum_quantity":float(lo) if lo is not None else None,
            "maximum_quantity":float(hi) if hi is not None else None,
            "quantity_mapping":"UNVERIFIED","quantity_increment":"UNVERIFIED",
            "stop_distance_mapping":"UNVERIFIED","execution_permission":"NOT_GRANTED"}

def check_candidate(row,quantity,entry,stop,*,quantity_step=None,price_per_point=None):
    """Illustrative constraints only. Explicit caller assumptions never constitute acceptance."""
    c=constraints(row)
    reasons=[]
    if c["quantity_metadata"]!="AVAILABLE" or not positive(quantity):reasons.append("QUANTITY_METADATA_OR_INPUT")
    else:
        q=Decimal(str(quantity))
        if not Decimal(str(c["minimum_quantity"]))<=q<=Decimal(str(c["maximum_quantity"])):reasons.append("QUANTITY_BOUNDS")
        if not positive(quantity_step):reasons.append("QUANTITY_INCREMENT_UNVERIFIED")
        elif q%Decimal(str(quantity_step))!=0:reasons.append("QUANTITY_INCREMENT")
    if not positive(entry) or not positive(stop) or entry==stop:reasons.append("INVALID_STOP")
    else:
        distance=abs(Decimal(str(entry))-Decimal(str(stop)))
        for key,minimum in (("minStopOrProfitDistance",True),("maxStopOrProfitDistance",False)):
            pct=rule(row,key,"PERCENTAGE")
            points=rule(row,key,"POINTS")
            bound=None
            if pct is not None:bound=Decimal(str(entry))*pct/100
            elif points is not None and positive(price_per_point):bound=points*Decimal(str(price_per_point))
            if bound is None:reasons.append(key+"_UNVERIFIED")
            elif (minimum and distance<bound) or (not minimum and distance>bound):reasons.append(key+"_BOUND")
    return dict(c,status="BLOCKED" if reasons else "ILLUSTRATIVE_CHECKS_PASSED",reasons=reasons)
