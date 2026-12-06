import pandas as pd
import streamlit as st
from fxdashboard import economic_data as E
def render():
    st.header("Economic data intelligence")
    st.caption("First expansion: official US employment, unemployment, CPI and real GDP. Latest retrieved vintages, not first-release or consensus data.")
    if st.button("Refresh US economic series"):
        with st.spinner("Reading public economic sources"):
            st.session_state.economic_series=E.collect()
    rows,audit=st.session_state.get("economic_series",([],[]))
    st.dataframe(audit,hide_index=True,width="stretch")
    if not rows:
        st.info("No economic snapshot collected. Other currencies and first-release vintage feeds are not yet integrated.")
        return
    df=pd.DataFrame(rows)
    series=st.selectbox("Indicator",sorted(df.series.unique()))
    sel=df[df.series==series].sort_values("period")
    st.line_chart(sel.set_index("period").value)
    st.dataframe(sel,hide_index=True,width="stretch")
    st.download_button("Download all observations",df.to_csv(index=False),"economic_observations.csv","text/csv")
    st.caption("Separate from frozen currency scoring. Do not use revised data as historical pre-release information.")
