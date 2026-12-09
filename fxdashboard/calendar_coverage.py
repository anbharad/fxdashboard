"""Pair-local calendar attestation; coverage is not independently authenticated."""
import pandas as pd
from fxsignal.params import P,CURRENCIES,split
from fxsignal.risk import Event
from fxsignal.timeutil import berlin_dt,berlin_date
from fxdashboard.manual_execution_review import CalendarEvidence,aware

def restrictions(calendar,now):
    valid=(aware(now) and isinstance(calendar,CalendarEvidence) and calendar.reviewer_confirmed is True
           and aware(calendar.reviewed_at) and aware(calendar.covered_until)
           and pd.Timedelta(0)<=now-calendar.reviewed_at<=pd.Timedelta(minutes=30)
           and calendar.covered_until>=berlin_dt(berlin_date(now),P["P12_hard_exit"])
           and bool(calendar.sources) and all(isinstance(s,str) and s.startswith("https://") for s in calendar.sources)
           and all(isinstance(e,Event) and aware(e.time_utc) and e.currency in CURRENCIES for e in calendar.events))
    return [{"pair":p,"status":"ATTESTED_RESEARCH_ONLY" if valid and set(split(p)).issubset(calendar.currencies) else "BLOCKED",
             "execution_permission":"NOT_GRANTED"} for p in P["universe_execute"]]
