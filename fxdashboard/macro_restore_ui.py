"""Password-gated restore from existing protected archive."""
import hmac
import pandas as pd
import streamlit as st
from fxdashboard.storage import Store
from fxdashboard.macro_archive import latest_today

def render(secret_section):
    try:
        cfg=secret_section("storage")
        dsn,password=cfg.get("dsn"),cfg.get("review_password")
        if not dsn or not password:return
    except Exception:return
    token=st.text_input("Archive password for daily macro restoration",type="password",key="entry_restore_password")
    if not hmac.compare_digest(str(token).encode(),str(password).encode()):
        if st.session_state.pop("entry_restored",False):st.session_state.pop("entry_macro_snapshot",None)
        return
    if st.button("Restore today's pre-cutoff evidence",key="entry_restore_today"):
        st.session_state.pop("entry_macro_snapshot",None)
        try:
            db=Store.postgres(dsn,cfg.get("ssl_certificate"))
            try:snap=latest_today(db,pd.Timestamp.now(tz="UTC"))
            finally:db.close()
            if snap is None:st.warning("No current-day evidence durably recorded before cutoff.")
            else:
                st.session_state.entry_macro_snapshot=snap
                st.session_state.entry_restored=True
                st.success("Current-day archived research evidence restored.")
        except Exception:st.error("Archive connectivity or integrity validation failed.")
