"""Final research evidence gate: never certify an assumed broker unit mapping."""
import pandas as pd
from fxdashboard.broker_constraints import check_candidate
from fxdashboard.manual_execution_review import aware
from fxsignal.risk import positive

def candidate_constraints(candidate,metadata,now):
    blocked={"status":"BLOCKED","execution_permission":"NOT_GRANTED","reasons":["BROKER_UNIT_MAPPING_UNVERIFIED"]}
    pair=candidate.get("pair")
    row=metadata.get(pair)
    if not isinstance(row,dict):return dict(blocked,reasons=blocked["reasons"]+["BROKER_METADATA_MISSING"])
    try:t=pd.Timestamp(row["metadata_observed_utc"])
    except (ValueError,TypeError,KeyError):return dict(blocked,reasons=blocked["reasons"]+["BROKER_METADATA_TIME_MISSING"])
    if not aware(t) or not aware(now) or not pd.Timedelta(0)<=now-t<=pd.Timedelta(seconds=60):
        return dict(blocked,reasons=blocked["reasons"]+["BROKER_METADATA_STALE"])
    if row.get("pair")!=pair or row.get("checks",{}).get("market_status")!="PASS":
        return dict(blocked,reasons=blocked["reasons"]+["BROKER_MARKET_UNVERIFIED"])
    # The strategy's units are base currency units, NOT certified broker quantities.
    illustrative=check_candidate(row,candidate.get("units"),candidate.get("entry_ref"),candidate.get("sl"))
    return dict(blocked,illustrative_only=illustrative)

def policy_day_restrictions(rows,now):
    from fxsignal.params import CURRENCIES
    from fxsignal.timeutil import berlin_date
    out=set()
    for row in rows:
        try:
            t=pd.Timestamp(row["retrieved_utc"])
            if not aware(t) or not pd.Timedelta(0)<=now-t<=pd.Timedelta(minutes=30):continue
            if row["currency"] in CURRENCIES and row["date"]==str(berlin_date(now)):
                out.add(row["currency"])
        except (KeyError,ValueError,TypeError):continue
    return sorted(out)

def provenance_summary(snapshot):
    """Distinguish source fingerprints and reported release labels from vintage verification."""
    rows=[]
    for a in snapshot.audit:
        rows.append({"currency":a.get("ccy"),"factor":a.get("factor"),"observation":a.get("obs"),
                     "reported_release":a.get("released"),"retrieved":a.get("fetched"),
                     "fingerprint_present":bool(a.get("sha256")),"source":a.get("source"),
                     "vintage_status":"UNVERIFIED"})
    return rows
