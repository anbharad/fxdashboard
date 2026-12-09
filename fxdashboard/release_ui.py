"""Acceptance workspace in the existing Streamlit app. No writes or credential disclosure."""
import hmac
import pandas as pd
import streamlit as st
from fxdashboard.release_acceptance import broker_probe,assess
from fxdashboard.broker import safe_broker_error,validate_credentials
from fxdashboard.storage import Store
from fxdashboard.macro_archive import latest_today
from fxsignal.connectors.capital import CapitalClient

def render(secret_section):
    st.header("Release Acceptance")
    from fxdashboard import __version__
    st.caption(f"Version {__version__} — research-only. Read-only operational checks. Does not authorize deployment or trades.")
    try:
        cfg=secret_section("storage")
        password=cfg.get("review_password")
    except Exception:cfg={};password=None
    if not password:
        st.warning("Configure the existing archive access password before running acceptance.")
        return
    token=st.text_input("Acceptance access password",type="password",key="release_acceptance_password")
    if not hmac.compare_digest(str(token).encode(),str(password).encode()):
        st.session_state.pop("release_evidence",None)
        st.session_state.pop("archive_write_probe",None)
        return
    auth=st.radio("Broker authentication",["Saved configuration","Plain API-key password","Encrypted API-key password"],key="acceptance_auth_method")
    if st.button("Run hosted read-only acceptance",key="release_acceptance_run"):
        st.session_state.pop("release_evidence",None)
        rows=[];storage=False;macro=False;errors=[];environment="UNVERIFIED"
        try:
            db=Store.postgres(cfg["dsn"],cfg.get("ssl_certificate"))
            try:
                db.list("entry_macro_snapshot",1)
                storage=True
                macro=latest_today(db,pd.Timestamp.now(tz="UTC")) is not None
            finally:db.close()
        except Exception as exc:errors.append("Archive: "+type(exc).__name__)
        try:
            capital=dict(secret_section("capital"))
            if "api_key" not in capital and "com" in capital:capital=dict(capital["com"])
            if auth!="Saved configuration":capital["encrypted"]=auth=="Encrypted API-key password"
            validate_credentials(capital)
            environment="DEMO" if capital.get("demo",True) else "LIVE_READ_ONLY"
            rows=broker_probe(capital,CapitalClient,lambda:pd.Timestamp.now(tz="UTC"))
        except Exception as exc:errors.append("Broker: "+safe_broker_error(exc))
        st.session_state.release_evidence={"observed_utc":pd.Timestamp.now(tz="UTC").isoformat(),
            "assessment":assess(rows,storage,macro),"broker_environment":environment,"broker":rows,"errors":errors}
    st.caption("Separate database check: insert a synthetic diagnostic row and roll it back. No retained data or scheduler change.")
    if st.button("Test archive write permissions (rollback only)",key="release_write_probe"):
        st.session_state.pop("archive_write_probe",None)
        try:
            from fxdashboard.archive_write_probe import write_probe
            db=Store.postgres(cfg["dsn"],cfg.get("ssl_certificate"))
            try:st.session_state.archive_write_probe=write_probe(db)
            finally:db.close()
        except Exception as exc:st.session_state.archive_write_probe={"status":"FAIL","error":type(exc).__name__}
    if st.session_state.get("archive_write_probe"):st.json(st.session_state.archive_write_probe)
    evidence=st.session_state.get("release_evidence")
    if evidence:st.json(evidence,expanded=False)
    st.warning("Historical diagnostic evidence only. Re-run to refresh. Contract sizing and source coverage require independent validation.")
