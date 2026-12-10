"""Research workflow integration: no orders, no production permission."""
from copy import deepcopy
from dataclasses import asdict
import pandas as pd
from fxsignal.params import P,CURRENCIES,split
from fxsignal.macro import CurrencyInputs
from fxsignal.risk import Account,account_input_errors,gate0
from fxsignal.signal import evaluate
from fxsignal.timeutil import berlin_date
from fxdashboard.macro_snapshot import assess
from fxdashboard.manual_execution_review import review

def workflow(snapshot,data,account,account_asof,calendar,now,pending_candidate=False,*,quotes=None,calendar_rows=(),policy_rows=(),broker_metadata=None):
    result={"execution_permission":"NOT_GRANTED","signals":[],"plans":[],"status":"BLOCKED"}
    if snapshot is None:
        return dict(result,reasons=["MACRO_NOT_COLLECTED"])
    evidence=assess(snapshot,berlin_date(now),now)
    result["macro_evidence"]=evidence
    from fxdashboard.final_evidence import candidate_constraints,policy_day_restrictions,provenance_summary
    result["publication_provenance"]=provenance_summary(snapshot)
    if evidence["status"]!="RESEARCH_ONLY":
        return dict(result,reasons=evidence["reasons"])
    if account_input_errors(account) or account.currency!="EUR":
        return dict(result,reasons=["ACCOUNT_INPUT_INVALID"])
    if not gate0(account).passed:
        return dict(result,reasons=["CAPITAL_PROTECTION"])
    required=set(P["universe_execute"])|{"AUD/USD"}
    if not required.issubset(data):
        return dict(result,reasons=["MARKET_UNIVERSE_INCOMPLETE"])
    from fxdashboard.entry_market import validate_universe
    try:validate_universe(data,now)
    except (ValueError,TypeError,AttributeError):return dict(result,reasons=["MARKET_DATA_STALE_OR_INVALID"])
    macro=deepcopy(snapshot.macro)
    for c in evidence["currency_blockers"]:
        macro.currencies[c]=CurrencyInputs()
        macro.y2_change_5d_bp[c]=None
    # Without a reviewed calendar, no engine evaluation is performed.
    from fxdashboard.manual_execution_review import CalendarEvidence,aware
    from fxsignal.timeutil import berlin_dt
    if (not isinstance(calendar,CalendarEvidence) or not calendar.reviewer_confirmed
        or not aware(calendar.reviewed_at) or not aware(calendar.covered_until)
        or not pd.Timedelta(0)<=now-calendar.reviewed_at<=pd.Timedelta(minutes=30)
        or calendar.covered_until<berlin_dt(berlin_date(now),P["P12_hard_exit"])
        or not set(calendar.currencies).issubset(CURRENCIES)
        or not calendar.currencies
        or not calendar.sources):
        return dict(result,reasons=["CALENDAR_COVERAGE_UNVERIFIED"])
    from fxdashboard.calendar_inputs import warnings
    from dataclasses import replace
    extra,unknown=warnings(calendar_rows,now)
    merged={(e.currency,e.kind,e.time_utc):e for e in (*calendar.events,*extra)}
    calendar=replace(calendar,events=tuple(merged.values()))
    result["supplementary_event_warnings"]=len(extra)
    result["unclassified_high_impact"]=unknown
    from fxdashboard.calendar_coverage import restrictions
    coverage=restrictions(calendar,now)
    result["calendar_coverage"]=coverage
    # Mask uncovered currency factors before primary/backup selection; no empty-calendar pass.
    policy_blocks=policy_day_restrictions(policy_rows,now)
    result["policy_day_restrictions"]=policy_blocks
    for c in (set(CURRENCIES)-set(calendar.currencies))|{e["currency"] for e in unknown}|set(policy_blocks):
        macro.currencies[c]=CurrencyInputs()
        macro.y2_change_5d_bp[c]=None
    if not any(row["status"]=="ATTESTED_RESEARCH_ONLY" for row in coverage):
        return dict(result,reasons=["CALENDAR_COVERAGE_UNVERIFIED"])
    if not aware(account_asof) or not pd.Timedelta(0)<=now-account_asof<=pd.Timedelta(seconds=60):
        return dict(result,reasons=["ACCOUNT_EVIDENCE_STALE"])
    if pending_candidate:
        return dict(result,reasons=["OTHER_CANDIDATE_PENDING"])
    from fxdashboard.entry_broker import quote_callback,current_quote_evidence
    quotes=quotes or {}
    out=evaluate(now,data,macro,list(calendar.events),set(calendar.holidays),account,live_quote=quote_callback(quotes,now))
    result["primary"]=out["plan"]["primary"]
    result["backup"]=out["plan"]["backup"]
    result["plans"]=[asdict(p) for p in out["plan"]["plans"].values()]
    result["signals"]=[{"pair":s["pair"],"technical_status":s["status"],
        "research_levels":{k:s.get(k) for k in ("direction","entry_ref","sl","tp","rr","stop_pips","entry_grade")},
        "valid_until":s["valid_until"].isoformat() if hasattr(s.get("valid_until"),"isoformat") else None,
        "current_quote":current_quote_evidence(s["pair"],quotes,now),
        "broker_review":candidate_constraints(s,broker_metadata or {},now),
        "final_decision":"NO_TRADE_UNVERIFIED_BROKER_MAPPING",
        "review":review(s,account,account_asof,calendar,now,pending_candidate=pending_candidate),
        "execution_permission":"NOT_GRANTED"} for s in out["signals"]]
    result["status"]="RESEARCH_ONLY"
    result["reasons"]=["PUBLICATION_VINTAGE_NOT_INDEPENDENTLY_VERIFIED",
        "BROKER_INSTRUMENT_SIZE_NOT_INDEPENDENTLY_VERIFIED"]
    return result
