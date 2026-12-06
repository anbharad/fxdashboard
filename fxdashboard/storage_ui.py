"""Optional password-gated database access; no public write access."""
import hmac
import json
import streamlit as st
from fxdashboard.storage import Store,KINDS
def render(secret_section):
    st.header("Research archive")
    st.caption("Optional PostgreSQL persistence. No credentials in Git, no automatic writes.")
    try:
        cfg=secret_section("storage");dsn=cfg.get("dsn","");password=cfg.get("review_password","")
    except Exception:dsn=password=""
    if not dsn or not password:
        st.info("Archive is disabled. Configure [storage] dsn and review_password in Streamlit Secrets after provisioning PostgreSQL. Local SQLite is for development tests only.")
        return
    token=st.text_input("Archive access password",type="password",key="archive_password")
    if not hmac.compare_digest(str(token),str(password)):return
    if st.button("Initialize / verify database"):
        try:
            db=Store.postgres(dsn)
            try:db.init()
            finally:db.close()
            st.success("Database schema verified.")
        except Exception:st.error("Database connection or schema initialization failed. Check configuration; no DSN displayed.")
    kind=st.selectbox("Archive category",sorted(KINDS))
    if st.button("List archived snapshots"):
        try:
            db=Store.postgres(dsn)
            try:rows=db.list(kind)
            finally:db.close()
            st.session_state.archive_rows=rows
        except Exception:
            st.session_state.pop("archive_rows",None);st.error("Archive query failed.")
    rows=[r for r in st.session_state.get("archive_rows",[]) if r["kind"]==kind]
    if rows:
        st.dataframe(rows,hide_index=True,width="stretch")
        ident=st.selectbox("Snapshot ID",[r["id"] for r in rows])
        if st.button("Read snapshot"):
            try:
                db=Store.postgres(dsn)
                try:payload=db.read(ident)
                finally:db.close()
                st.download_button("Download verified snapshot",json.dumps(payload,indent=2),"research_snapshot.json","application/json")
            except Exception:st.error("Archive read or integrity check failed.")
    # Only public observations collected in the current session, not broker credentials or account data.
    rows,audit=st.session_state.get("economic_series",([],[]))
    if rows and st.button("Archive collected US economic observations"):
        try:
            db=Store.postgres(dsn)
            try:
                asof=max(r["retrieved_utc"] for r in rows)
                ident,inserted=db.put("macro_observations",asof,{"rows":rows,"audit":audit})
            finally:db.close()
            st.success("Archived." if inserted else "Already archived (duplicate prevented).")
        except Exception:st.error("Archive write failed.")
    st.caption("Initial write path: public US economic observations. Other snapshot types are reserved for later integration. No automatic scheduled writer yet.")
