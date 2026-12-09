import hmac
import pandas as pd
import streamlit as st
from fxdashboard.storage import Store
from fxdashboard.research_journal import persist

def render(secret_section,evidence):
    observed,result=evidence
    if result.get("status")!="RESEARCH_ONLY":return
    try:cfg=secret_section("storage");password=cfg.get("review_password")
    except Exception:return
    if not password:return
    token=st.text_input("Archive password to record research decision",type="password",key="entry_journal_password")
    if not hmac.compare_digest(str(token).encode(),str(password).encode()):return
    st.caption("Records research decision only; no account details, fills or P&L. Save within 60 seconds of assessment.")
    if st.button("Record research decision",key="entry_journal_save"):
        try:
            db=Store.postgres(cfg["dsn"],cfg.get("ssl_certificate"))
            try:ident,inserted=persist(db,observed,result,pd.Timestamp.now(tz="UTC"))
            finally:db.close()
            st.write({"record_id":ident,"inserted":inserted})
        except Exception as exc:st.error("Journal unavailable: "+type(exc).__name__)
