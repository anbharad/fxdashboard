import streamlit as st
from datetime import datetime,timezone
from fxdashboard.source_health import build

def render():
    st.header("Data Quality & Source Health")
    st.caption("Session-local source audit. Open each source workspace to refresh. No synthetic data, new network calls or trading eligibility decisions.")
    rows,summary=build(st.session_state,datetime.now(timezone.utc))
    st.json(summary)
    st.dataframe(rows,hide_index=True,width="stretch")
    st.warning("Snapshot age is not observation freshness. Reported availability is not proof of completeness or trade readiness. CHF alternative yields remain research only.")
