"""Descriptive cross-asset research workspace."""
from datetime import datetime, timezone
import pandas as pd
import streamlit as st
from fxdashboard import intermarket as M

def render():
    st.header("Intermarket intelligence")
    st.caption("Public daily observations; descriptive cross-asset relationships only. No forecasting or trading signals.")
    if st.button("Refresh intermarket observations"):
        with st.spinner("Reading public market series and ECB rates"):
            st.session_state.intermarket_snapshot=M.collect()
            st.session_state.intermarket_collected_utc=datetime.now(timezone.utc).isoformat()
    series,fx,audit=st.session_state.get("intermarket_snapshot",({},pd.DataFrame(),[]))
    st.dataframe(audit,hide_index=True,width="stretch")
    if not series:
        st.info("No intermarket snapshot available. Missing sources are not estimated.")
        return
    st.subheader("Market context")
    st.dataframe(M.context(series),hide_index=True,width="stretch")
    selected=st.selectbox("Market series",list(series))
    st.line_chart(series[selected])
    st.subheader("Currency-relative correlations")
    window=st.select_slider("Maximum matched return intervals",options=[30,45,60],value=60)
    rows=M.correlations(series,fx,audit,window)
    if rows:
        df=pd.DataFrame(rows)
        st.dataframe(df,hide_index=True,width="stretch")
        st.download_button("Download correlation observations",df.to_csv(index=False),"intermarket_correlations.csv","text/csv")
    else:st.info("No usable aligned observations.")
    st.caption("At least 20 matching intervals; no forward fill. Currency returns are relative to the six-currency basket. ECB reference rates and asset closing observations have different intraday timings. Correlation is not causal or predictive. Stale assets are excluded from correlation calculations. Gold and international yield differentials remain pending.")
