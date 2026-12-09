"""Manual paper-trade review: conservative gate, not order routing or approval."""
from dataclasses import dataclass
import pandas as pd
from fxsignal.params import P, split
from fxsignal.risk import Account, gate0, corr_headroom, positive, event_blocked, hard_skips, Event
from fxsignal.timeutil import berlin_dt, berlin_date

@dataclass(frozen=True)
class CalendarEvidence:
    reviewed_at: pd.Timestamp
    covered_until: pd.Timestamp
    currencies: tuple
    sources: tuple
    reviewer_confirmed: bool
    events: tuple
    holidays: frozenset
    jpy_intervention: bool
    aud_audit_pass: bool

def aware(t):
    return isinstance(t,pd.Timestamp) and not pd.isna(t) and t.tzinfo is not None

def review(candidate, account: Account, account_asof, calendar, now, *, pending_candidate=False):
    """No executable permission is issued. Review one candidate at a time."""
    reasons=[]
    if not aware(now):
        return {"status":"BLOCKED","reasons":["INVALID_CLOCK"],"execution_permission":"NOT_GRANTED"}
    if not aware(account_asof) or not pd.Timedelta(0)<=now-account_asof<=pd.Timedelta(seconds=60):
        reasons.append("ACCOUNT_EVIDENCE_STALE")
    g=gate0(account)
    if not g.passed:reasons.append("GATE0")
    if pending_candidate:reasons.append("OTHER_CANDIDATE_PENDING")
    pair=candidate.get("pair")
    direction={"LONG":1,"SHORT":-1}.get(candidate.get("direction"))
    if candidate.get("diagnostic") or candidate.get("status")!="EXECUTABLE" or pair not in P["universe_execute"] or direction is None:
        reasons.append("NOT_ELIGIBLE_SIGNAL")
    expiry=candidate.get("valid_until")
    if not aware(expiry) or expiry<now:reasons.append("SIGNAL_EXPIRED")
    if candidate.get("p_hash")!=P["_hash"]:reasons.append("PARAMETER_MISMATCH")
    if not isinstance(candidate.get("checks"),dict) or not {"WINDOW","EVENT","SPREAD","STOP_BOUNDS","NO_TARGET","RR","CHASE","BUDGET","CORR","SIZE","G0"}.issubset(candidate["checks"]) or any(v!="PASS" for v in candidate["checks"].values()):
        reasons.append("EXECUTION_CHECKS_MISSING_OR_FAILED")
    if pair in P["universe_execute"] and direction is not None:
        day=berlin_date(now);hard_exit=berlin_dt(day,P["P12_hard_exit"])
        valid_calendar=(isinstance(calendar,CalendarEvidence) and calendar.reviewer_confirmed is True
             and aware(calendar.reviewed_at) and aware(calendar.covered_until)
             and pd.Timedelta(0)<=now-calendar.reviewed_at<=pd.Timedelta(minutes=30)
             and calendar.covered_until>=hard_exit and set(split(pair)).issubset(calendar.currencies)
             and bool(calendar.sources) and all(isinstance(x,str) and x.startswith("https://") for x in calendar.sources)
             and all(isinstance(x,Event) and aware(x.time_utc) for x in calendar.events))
        if not valid_calendar:reasons.append("CALENDAR_COVERAGE_UNVERIFIED")
        else:
            if event_blocked(pair,now,list(calendar.events),hard_exit):reasons.append("EVENT_WINDOW")
            reasons.extend(hard_skips(pair,direction,day,list(calendar.events),set(calendar.holidays),calendar.jpy_intervention,calendar.aud_audit_pass))
        if g.passed:
            if pair in account.pairs_traded_today:reasons.append("PAIR_ALREADY_TRADED")
            risk=candidate.get("risk_pct")
            if not positive(risk):reasons.append("RISK_INVALID")
            else:
                cap=min(g.b_day,g.b_week*account.start_week_equity/account.start_day_equity,corr_headroom(account,pair,direction))
                tier=P["P25_risk_reduced"] if g.regime=="REDUCED" else P["P21_risk_aplus"] if candidate.get("tier")=="A+" and candidate.get("entry_grade")=="A+" else P["P21_risk_standard"]
                if risk>min(cap,tier)+1e-9:reasons.append("AGGREGATE_RISK_LIMIT")
    return {"status":"BLOCKED" if reasons else "REVIEW_CHECKS_PASSED","reasons":sorted(set(reasons)),
            "execution_permission":"NOT_GRANTED","note":"Human review only. Attestations are not independently verified; no orders or account changes."}
