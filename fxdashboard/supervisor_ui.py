from datetime import datetime,timezone
from pathlib import Path
import pandas as pd
import streamlit as st
from fxdashboard import scheduled as S

def render(data_dir):
    st.header("Intelligence supervisor")
    st.caption("Deterministic public-data orchestration. No paid AI, trade execution or automatic approvals.")
    if st.button("Run consolidated intelligence"):
        now=datetime.now(timezone.utc)
        try:
            with st.spinner("Collecting and validating public data"):
                st.session_state.supervisor_report=S.collect(data_dir,{"id":"manual-"+now.isoformat(),
                    "slot":"manual","local_date":now.date().isoformat(),"target_utc":now.isoformat()})
        except Exception:
            st.session_state.pop("supervisor_report",None)
            st.error("Consolidated collection failed; no prior report presented as fresh.")
    p=st.session_state.get("supervisor_report")
    if not p:
        st.info("Run a manual public-data collection to view source health.")
        return
    q=p["quality"]
    st.write("Data coverage: "+q["status"])
    st.caption("Actual completion: "+p["completed_utc"])
    st.dataframe(pd.DataFrame(q["agents"]).assign(issues=lambda d:d.issues.map("; ".join)),hide_index=True,width="stretch")
    st.dataframe(p["execution"],hide_index=True,width="stretch")
    st.subheader("Currency context")
    st.dataframe(p.get("currency",{}).get("scores",[]),hide_index=True,width="stretch")
    st.subheader("Consolidated evidence")
    st.json(p,expanded=False)
    st.caption(q["notice"])
