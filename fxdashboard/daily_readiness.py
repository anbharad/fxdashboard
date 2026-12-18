"""One workspace for daily evidence preparation; no automatic attestation."""
import pandas as pd
import streamlit as st
from concurrent.futures import ThreadPoolExecutor
from fxdashboard.macro_snapshot import assess
from fxdashboard.entry_market import validate_universe
from fxsignal.timeutil import berlin_date
from fxdashboard.manual_execution_review import aware

def readiness(state,now):
    snap=state.get("entry_macro_snapshot")
    macro="MISSING"
    if snap is not None:
        try:macro=assess(snap,berlin_date(now),now)["status"]
        except (ValueError,TypeError,AttributeError):macro="INVALID"
    market="MISSING"
    if state.get("entry_universe"):
        try:validate_universe(state["entry_universe"],now);market="CURRENT_RESEARCH"
        except (ValueError,TypeError,AttributeError):market="STALE_OR_INVALID"
    rows=[{"step":"Cutoff macro","status":macro},{"step":"Seven-pair history","status":market}]
    for title,key in (("Policy calendar","calendar"),("Statistical calendar","statistical_calendar"),("Supplementary calendar","supplementary_calendar")):
        try:t=pd.Timestamp(state.get(key+"_collected_utc"))
        except (ValueError,TypeError):t=None
        rows.append({"step":title,"status":"COLLECTED_NOT_CERTIFIED" if aware(t) and pd.Timedelta(0)<=now-t<=pd.Timedelta(minutes=30) else "REFRESH_REQUIRED"})
    rows.extend([{"step":"Account and calendar attestation","status":"MANUAL_REVIEW_REQUIRED"},{"step":"Live execution","status":"NOT_GRANTED"}])
    return rows

def render():
    st.subheader("Daily research preparation")
    st.caption("Berlin time. Restore cutoff evidence and collect market history below. Refresh calendars here, then review actual account and events. Collection is not certification.")
    if st.button("Refresh all three calendar sources",key="daily_calendar_refresh"):
        from fxdashboard import economic_calendar as E,statistical_calendar as T,supplementary_calendar as S
        from datetime import datetime,timezone
        jobs=[("calendar_snapshot","calendar",lambda:E.collect()),("statistical_calendar","statistical_calendar",lambda:T.collect()),("supplementary_calendar","supplementary_calendar",lambda:S.collect(datetime.now(timezone.utc)))]
        for key,prefix,_ in jobs:
            st.session_state.pop(key,None);st.session_state.pop(prefix+"_collected_utc",None)
        with st.spinner("Refreshing public calendar evidence"):
            with ThreadPoolExecutor(max_workers=3) as pool:
                futures=[pool.submit(fn) for _,_,fn in jobs]
                for (key,prefix,_),f in zip(jobs,futures):
                    try:
                        st.session_state[key]=f.result()
                        st.session_state[prefix+"_collected_utc"]=pd.Timestamp.now(tz="UTC").isoformat()
                    except Exception as exc:st.warning(prefix+" unavailable: "+type(exc).__name__)
    st.dataframe(readiness(st.session_state,pd.Timestamp.now(tz="UTC")),hide_index=True)
