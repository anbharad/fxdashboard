import pandas as pd
import streamlit as st
from fxdashboard import economic_data as E
def render():
    st.header("Economic data intelligence")
    st.caption("US employment, unemployment, CPI and real GDP; OECD unemployment series for EUR, GBP, JPY, CHF and AUD via FRED. Latest retrieved vintages, not first-release or consensus data.")
    if st.button("Refresh economic series"):
        with st.spinner("Reading public economic sources"):
            st.session_state.economic_series=E.collect()
    rows,audit=st.session_state.get("economic_series",([],[]))
    st.dataframe(audit,hide_index=True,width="stretch")
    if not rows:
        st.info("No economic snapshot collected. See source audit for unavailable series; first-release vintage feeds are not integrated.")
        return
    df=pd.DataFrame(rows)
    currency=st.selectbox("Currency",sorted(df.currency.unique()))
    series=st.selectbox("Indicator",sorted(df[df.currency==currency].series.unique()))
    sel=df[df.series==series].sort_values("period")
    st.line_chart(sel.set_index("period").value)
    st.dataframe(sel,hide_index=True,width="stretch")
    st.download_button("Download all observations",df.to_csv(index=False),"economic_observations.csv","text/csv")
    st.caption("Separate from frozen currency scoring. Do not use revised data as historical pre-release information.")
