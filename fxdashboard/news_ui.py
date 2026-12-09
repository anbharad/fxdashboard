"""Public headlines workspace, no paid requests or sentiment inference."""
import pandas as pd
from datetime import datetime, timezone
import streamlit as st
from fxdashboard import news as N
def render():
    st.header("Official news intelligence")
    st.caption("Publisher metadata and topic matching, not directional sentiment. No paid news or AI service.")
    if st.button("Refresh public news feeds"):
        with st.spinner("Reading official feeds"):
            st.session_state.official_news=N.collect()
            st.session_state.official_news_collected_utc=datetime.now(timezone.utc).isoformat()
    rows,audit=st.session_state.get("official_news",([],[]))
    st.dataframe(audit,hide_index=True,width="stretch")
    if not rows:
        st.info("No recent headline snapshot available. Empty results do not imply absence of news.")
        return
    scope=st.multiselect("Publisher currency scope",sorted({r["currency_scope"] for r in rows}),default=sorted({r["currency_scope"] for r in rows}))
    visible=[r for r in rows if r["currency_scope"] in scope]
    st.dataframe(visible,hide_index=True,width="stretch",column_config={"source_url":st.column_config.LinkColumn("Official source")})
    st.download_button("Download headline metadata",pd.DataFrame(visible).to_csv(index=False),"official_news.csv","text/csv")
    st.caption("Publisher scope is not a measured currency exposure. Topics are deterministic labels. No full articles stored, no automatic scoring, no consensus or geopolitical completeness claim.")
