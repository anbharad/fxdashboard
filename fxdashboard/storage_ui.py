"""Explicit password-gated archive access. No automatic writes or secrets in payloads."""
import hmac
import json
import streamlit as st
from fxdashboard.storage import Store,KINDS
from fxdashboard.storage_tls import diagnostic
from fxdashboard.archive import candidates
from fxdashboard import performance as P
import pandas as pd

def render(secret_section):
    st.header("Research archive")
    st.caption("Optional PostgreSQL persistence. TLS server verification required. No credentials in Git. Scheduled writes require explicit repository configuration.")
    try:
        cfg=secret_section("storage");dsn=cfg.get("dsn","");password=cfg.get("review_password","");ca=cfg.get("ssl_certificate","")
    except Exception:dsn=password=ca=""
    if not dsn or not password:
        st.info("Archive disabled. Configure [storage] dsn and review_password in Streamlit Secrets after provisioning PostgreSQL. SQLite is for development tests only.")
        return
    token=st.text_input("Archive access password",type="password",key="archive_password")
    if not hmac.compare_digest(str(token).encode(),str(password).encode()):
        st.session_state.pop("archive_rows",None)
        st.session_state.pop("archive_download",None)
        st.session_state.pop("scheduled_rows",None)
        st.session_state.pop("scheduled_payload",None)
        st.session_state.pop("forward_rows",None)
        st.session_state.pop("performance_snapshot",None)
        return
    if st.button("Initialize / verify database"):
        try:
            db=Store.postgres(dsn,ca,initialize=True)
        except Exception as exc:st.error("Connection stage: "+diagnostic(exc))
        else:
            try:
                st.success("Database schema verified.")
            except Exception as exc:st.error("Schema stage: "+diagnostic(exc))
            finally:db.close()
    with st.expander("Operational health"):
        if st.button("Check archive and report health"):
            try:
                from fxdashboard.operations import report_health, integrity_counts
                from datetime import datetime,timezone
                db=Store.postgres(dsn,ca)
                try:
                    st.dataframe(report_health(db,datetime.now(timezone.utc)),hide_index=True,width="stretch")
                    st.json(integrity_counts(db))
                finally:db.close()
            except Exception:st.error("Archive security, integrity or connectivity verification failed.")
    with st.expander("Automated intelligence reports"):
        if st.button("List scheduled reports"):
            try:
                db=Store.postgres(dsn,ca)
                try:st.session_state.scheduled_rows=db.scheduled_list()
                finally:db.close()
            except Exception:st.error("Scheduled report query failed.")
        scheduled_rows=st.session_state.get("scheduled_rows",[])
        if scheduled_rows:
            st.dataframe(scheduled_rows,hide_index=True,width="stretch")
            slot_id=st.selectbox("Report slot",[r["slot_id"] for r in scheduled_rows])
            if st.button("Open scheduled report"):
                try:
                    db=Store.postgres(dsn,ca)
                    try:st.session_state.scheduled_payload=db.scheduled_read(slot_id)
                    finally:db.close()
                except Exception:st.error("Report read failed.")
            p=st.session_state.get("scheduled_payload")
            if p and p.get("report_id")==slot_id:
                st.caption("Actual completion: "+p["completed_utc"])
                st.json(p,expanded=False)
                st.download_button("Download scheduled report JSON",json.dumps(p,indent=2),"scheduled_report.json","application/json")
    with st.expander("Forward research journal"):
        st.caption("Prospective ECB reference-rate observations; not executable returns or trade authorization.")
        if st.button("Load forward journal"):
            try:
                db=Store.postgres(dsn,ca)
                try:
                    preds=db.prediction_list(50)
                    st.session_state.forward_rows=[{"prediction_id":p["prediction_id"],"report":p["report_id"],
                        "model":p["model"],"recorded_utc":p["recorded_utc"],
                        "available_scores":sum(v is not None for v in p["scores"].values()),
                        "matured_horizons":", ".join(str(x["horizon"]) for x in db.outcome_list(p["prediction_id"]))}
                        for p in preds]
                finally:db.close()
            except Exception:
                st.session_state.pop("forward_rows",None);st.error("Journal query failed.")
        st.dataframe(st.session_state.get("forward_rows",[]),hide_index=True,width="stretch")
    with st.expander("Forward model performance"):
        st.caption("Separate model, session and horizon cohorts; no trading P&L or significance claims.")
        if st.button("Evaluate forward models"):
            try:
                db=Store.postgres(dsn,ca)
                try:st.session_state.performance_snapshot=P.load(db)
                finally:db.close()
            except Exception:
                st.session_state.pop("performance_snapshot",None)
                st.error("Performance evaluation failed; no partial metrics displayed.")
        result=st.session_state.get("performance_snapshot")
        if result is not None:
            st.caption(result["notice"])
            if result["truncated"]:st.warning("Only the latest 2,000 predictions evaluated; older history excluded.")
            if not result["rows"]:st.info("No prospective predictions recorded yet.")
            else:
                df=pd.DataFrame(result["rows"])
                st.dataframe(df,hide_index=True,width="stretch")
                st.download_button("Download performance metrics",df.to_csv(index=False),"forward_performance.csv","text/csv")
    from fxdashboard.paper_observation_ui import render as render_paper
    render_paper(dsn,ca)
    kind=st.selectbox("Archive category",sorted(KINDS))
    if st.button("List archived snapshots"):
        try:
            db=Store.postgres(dsn,ca)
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
                db=Store.postgres(dsn,ca)
                try:payload=db.read(ident)
                finally:db.close()
                if payload is None:raise ValueError("Missing snapshot")
                st.session_state.archive_download=(ident,json.dumps(payload,indent=2))
            except Exception:
                st.session_state.pop("archive_download",None);st.error("Archive read or integrity check failed.")
        download=st.session_state.get("archive_download")
        if download and download[0]==ident:
            st.download_button("Download verified snapshot",download[1],"research_snapshot.json","application/json")
    st.subheader("Archive current research observations")
    try:available=candidates(st.session_state)
    except Exception:
        st.error("Could not prepare archive payloads; no writes performed.")
        return
    if not available:
        st.info("Collect observations in the other workspaces first. Currency snapshots and reports require the public ECB mode.")
        return
    st.dataframe([{"category":k,"asof_utc":v["asof_utc"]} for k,v in available.items()],hide_index=True,width="stretch")
    selected=st.multiselect("Categories to archive",sorted(available))
    consent=st.checkbox("I confirm these observations may be retained privately for research")
    if st.button("Archive selected snapshots",disabled=not selected or not consent):
        try:
            db=Store.postgres(dsn,ca)
            try:
                for k in selected:
                    v=available[k]
                    ident,inserted=db.put(k,v["asof_utc"],v["payload"])
                    st.write(k+": "+("Archived" if inserted else "Already archived"))
            finally:db.close()
        except Exception:st.error("Archive write failed. Earlier categories may already have been committed; retry is idempotent.")
    st.caption("Public-reference currency snapshots only; no broker account data or credentials. Archived approvals are evidence, not reusable authorizations. Keep database private. Scheduled writer is disabled unless explicitly configured.")
