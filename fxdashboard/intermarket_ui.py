"""Descriptive cross-asset research workspace."""
from datetime import datetime, timezone
import pandas as pd
import streamlit as st
from fxdashboard import intermarket as M, gold as G

def render(secret_section=None):
    st.header("Intermarket intelligence")
    st.caption("Public daily observations; descriptive cross-asset relationships only. No forecasting or trading signals.")
    if st.button("Refresh intermarket observations"):
        with st.spinner("Reading public market series and ECB rates"):
            st.session_state.intermarket_snapshot=M.collect()
            st.session_state.intermarket_collected_utc=datetime.now(timezone.utc).isoformat()
    st.subheader("Monthly gold benchmark")
    st.caption("World Bank Pink Sheet; monthly average USD per troy ounce, not live spot.")
    if st.button("Refresh monthly gold benchmark"):
        with st.spinner("Reading World Bank monthly commodity data"):
            st.session_state.gold_snapshot=G.collect()
    gold=st.session_state.get("gold_snapshot")
    if gold:
        st.dataframe([G.summary(gold)],hide_index=True,width="stretch")
        if gold.get("history"):
            st.line_chart(pd.DataFrame(gold["history"]).set_index("period").value)
    st.subheader("Broker gold quote (read-only)")
    st.caption("Capital.com gold CFD; separate from World Bank monthly averages. Manual refresh only; not archived or included in scoring.")
    if st.button("Fetch broker gold quote"):
        st.session_state.pop("broker_gold_snapshot",None)
        try:
            from fxdashboard import broker_gold as B
            from fxdashboard.broker import safe_broker_error
            cfg=dict(secret_section("capital")) if secret_section else {}
            if "api_key" not in cfg and "com" in cfg:cfg=dict(cfg["com"])
            with st.spinner("Reading broker gold quote"):
                st.session_state.broker_gold_snapshot=B.collect(cfg)
        except Exception as exc:
            from fxdashboard.broker import safe_broker_error
            st.error(safe_broker_error(exc))
    quote=st.session_state.get("broker_gold_snapshot")
    if quote:
        st.dataframe([quote],hide_index=True,width="stretch")
        st.caption("Captured observation; refresh to request a new quote. No assumption of continuous real-time pricing.")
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
    st.caption("At least 20 matching intervals; no forward fill. Currency returns are relative to the six-currency basket. ECB reference rates and asset closing observations have different intraday timings. Correlation is not causal or predictive. Stale assets are excluded from correlation calculations. Monthly gold is displayed separately and excluded from daily correlations. Monthly international yield differentials are available in Economic data intelligence.")
