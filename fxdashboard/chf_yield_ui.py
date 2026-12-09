"""Research-only user interface; no persistence or production scoring integration."""
import pandas as pd
import streamlit as st
from fxdashboard import chf_yield_review as R
from fxsignal.macrodata import chf_2y

def render():
    st.warning("Research only. Benchmark yields may differ from SNB spot rates. No upload or comparison result enables trading.")
    st.caption("Use only historical data you have permission to process. Normalize the Swiss 2-year benchmark export to ISO dates and percentage yields. Include at least 60 observations; preferably six months to allow overlap with delayed SNB data.")
    st.markdown("[Candidate historical data]("+R.SOURCE+")")
    st.download_button("Download CHF research CSV template","date,yield_percent\n","chf_2y_research_template.csv","text/csv",key="chf_review_template")
    upload=st.file_uploader("Swiss 2Y historical benchmark CSV",type=["csv"],key="chf_review_upload")
    rights=st.checkbox("I confirm I have permission to use this data and that it represents Swiss government 2-year benchmark yields in percent.",key="chf_review_rights")
    if st.button("Validate and compare against SNB",disabled=upload is None or not rights,key="chf_review_compare"):
        try:
            candidate,audit=R.parse(upload.getvalue(),pd.Timestamp.now(tz="UTC"),rights_confirmed=rights)
            st.json(audit)
            with st.spinner("Reading official SNB two-year spot-rate history"):
                reference=chf_2y()
            if reference.empty:raise ValueError("No official reference observations")
            report=R.compare(candidate,reference)
            st.json(report)
            overlap=pd.concat([candidate.rename("Candidate benchmark"),reference.rename("SNB spot rate")],axis=1,join="inner").sort_index()
            if not overlap.empty:st.line_chart(overlap)
            st.info("Comparison is descriptive, not source approval. Review methodology, publication timing, usage rights and strategy replay separately.")
        except Exception as exc:
            st.error(str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
