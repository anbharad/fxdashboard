"""Supplementary schedules can add risk warnings, never certify coverage."""
import pandas as pd
import re
from fxsignal.params import CURRENCIES
from fxsignal.risk import Event
from fxsignal.timeutil import berlin_date,berlin_dt

def classify(title):
    if re.search(r"interest rate decision|policy rate decision|monetary policy decision|cash rate decision|rate statement",title,re.I):return "CB"
    if re.search(r"consumer price index|\bCPI\b|\bHICP\b",title,re.I):return "CPI"
    if re.search(r"employment situation|non.?farm payroll|labour force|labor force|unemployment rate|employment change",title,re.I):return "LABOUR"
    if re.search(r"gross domestic product|\bGDP\b",title,re.I):return "GDP"
    return None

def warnings(rows,now):
    events={};unclassified=[]
    day=berlin_date(now)
    for row in rows:
        try:
            t=pd.Timestamp(row["release_utc"]);retrieved=pd.Timestamp(row["retrieved_utc"])
            if t.tzinfo is None or retrieved.tzinfo is None or not pd.Timedelta(0)<=now-retrieved<=pd.Timedelta(minutes=30):continue
            if berlin_date(t)!=day or row["currency"] not in CURRENCIES:continue
            if row["status"] not in ("SCHEDULED","PROVISIONAL","CONFIRMED"):continue
            kind=classify(row["event"])
            if kind:
                events[(row["currency"],kind,t)]=Event(row["currency"],kind,t)
            elif row.get("impact")=="high":unclassified.append({"currency":row["currency"],"event":row["event"],"release_utc":t.isoformat()})
        except (KeyError,ValueError,TypeError,AttributeError):continue
    return tuple(events.values()),unclassified
