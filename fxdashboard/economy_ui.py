import pandas as pd
from datetime import datetime,timezone
import streamlit as st
from fxdashboard import economic_data as E, reliability as Q
def render():
    st.header("Economic data intelligence")
    with st.expander("Swiss two-year yield — alternative source research"):
        from fxdashboard.chf_yield_ui import render as render_chf_review
        render_chf_review()
    st.caption("US employment, unemployment, CPI and real GDP; OECD unemployment series for EUR, GBP, JPY, CHF and AUD via FRED. Monthly OECD 10-year government yields and same-period differentials. Latest retrieved vintages, not first-release or consensus data.")
    if st.button("Refresh economic series"):
        with st.spinner("Reading public economic sources"):
            st.session_state.economic_series=E.collect()
            st.session_state.economic_series_collected_utc=datetime.now(timezone.utc).isoformat()
    rows,audit=st.session_state.get("economic_series",([],[]))
    st.dataframe(audit,hide_index=True,width="stretch")
    if not rows:
        st.info("No economic snapshot collected. See source audit for unavailable series; first-release vintage feeds are not integrated.")
        return
    st.subheader("Preferred economic observations")
    st.caption("Latest usable observation per currency and indicator, with explicit definition and fallback. Historical alternatives remain available below. No frozen-score changes.")
    st.dataframe(Q.preferred(rows,datetime.now(timezone.utc)),hide_index=True,width="stretch")
    df=pd.DataFrame(rows)
    currency=st.selectbox("Currency",sorted(df.currency.unique()))
    series=st.selectbox("Indicator",sorted(df[df.currency==currency].series.unique()))
    sel=df[df.series==series].sort_values("period")
    st.line_chart(sel.set_index("period").value)
    st.dataframe(sel,hide_index=True,width="stretch")
    st.download_button("Download all observations",df.to_csv(index=False),"economic_observations.csv","text/csv")
    st.subheader("Real GDP and consumer price changes")
    st.caption("Year-over-year percentage changes; quarterly real GDP also shows non-annualized quarter-over-quarter growth. National CPI and euro-area HICP differ in methodology. Missing exact comparison periods stay blank.")
    st.dataframe(E.growth_rates(rows,datetime.now(timezone.utc)),hide_index=True,width="stretch")
    st.subheader("Monthly government bond yield differentials")
    st.caption("Base benchmark minus quote benchmark, basis points. EUR uses Germany; no daily two-year substitution.")
    spreads=E.yield_differentials(rows,datetime.now(timezone.utc))
    st.dataframe(spreads,hide_index=True,width="stretch")
    st.caption("Separate from frozen currency scoring. Do not use revised data as historical pre-release information.")
