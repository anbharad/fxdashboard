"""Diagnostic-only entry workspace. No execution permission, no trade submission."""
import pandas as pd
import streamlit as st
from fxsignal.params import P
from fxsignal.signal import inspect
from fxsignal.risk import Account
from fxsignal.synth import demo_data
from fxsignal.timeutil import berlin_dt
from fxsignal.connectors.capital import CapitalClient
from fxdashboard.broker import validate_credentials,safe_broker_error
from fxdashboard.entry_market import collect

def render(secret_section):
    from pathlib import Path
    from fxdashboard.macro_snapshot import capture,assess
    from fxsignal import macrodata
    st.header("Manual Entry Research")
    st.warning("DIAGNOSTIC ONLY — no trade authorization. This workspace bypasses daily macro selection and uses an illustrative account. Do not execute from this output.")
    with st.expander("Integrated macro-to-entry workflow — synthetic acceptance"):
        st.caption("Frozen macro scores, pair selection and technical entry states, using a fixed historical test fixture only.")
        if st.button("Run integrated synthetic workflow",key="entry_integrated_demo"):
            from fxdashboard.entry_workflow import demo_workflow
            try:
                result=demo_workflow()
                st.write({"Primary":result["primary"],"Backup":result["backup"],"Mode":result["mode"]})
                st.dataframe(result["plans"],hide_index=True,width="stretch")
                st.json(result["signals"],expanded=False)
                st.error("Final review: BLOCKED — synthetic data only; no execution permission.")
            except Exception as exc:
                st.error("Integrated research failed: "+type(exc).__name__)
    with st.expander("Actual macro evidence — daily cutoff review"):
        st.caption("Collect current public and manual macro inputs. Snapshots completed after 06:45 Berlin cannot reconstruct that morning’s plan. Session-local evidence only.")
        if st.button("Collect actual macro evidence",key="entry_macro_capture"):
            st.session_state.pop("entry_macro_snapshot",None)
            try:
                with st.spinner("Collecting macro observations"):
                    st.session_state.entry_macro_snapshot=capture(macrodata.build,Path(__file__).resolve().parents[1]/"data")
            except Exception as exc:
                st.error("Macro collection failed: "+type(exc).__name__)
        from fxdashboard.macro_restore_ui import render as restore_macro
        restore_macro(secret_section)
        snap=st.session_state.get("entry_macro_snapshot")
        if snap is not None:
            now=pd.Timestamp.now(tz="UTC")
            from fxdashboard.pair_restrictions import pair_restrictions
            evidence=assess(snap,now.tz_convert("Europe/Berlin").date(),now)
            st.json(evidence)
            st.dataframe(pair_restrictions(evidence),hide_index=True,width="stretch")
            st.dataframe(snap.audit,hide_index=True,width="stretch")
        import os
        archive=os.environ.get("FXDASHBOARD_LOCAL_MACRO_DB")
        if archive:
            from fxdashboard.local_macro_store import save,list_evidence
            st.caption("Local archive explicitly enabled by deployment configuration; research only.")
            if st.button("Archive pre-cutoff snapshot locally",disabled=snap is None,key="archive_macro_local"):
                try:st.write({"digest":save(archive,snap)})
                except (ValueError,OSError) as exc:st.error(type(exc).__name__)
            try:st.dataframe(list_evidence(archive),hide_index=True,width="stretch")
            except Exception as exc:st.error("Local archive unavailable: "+type(exc).__name__)
        st.warning("No current macro snapshot is fed into the historical daily plan until point-in-time evidence and remaining gates are validated.")
    with st.expander("Demo broker instrument acceptance"):
        from fxdashboard.broker_metadata import inspect_market
        if st.button("Check demo broker metadata",key="entry_broker_metadata"):
            try:
                cfg=dict(secret_section("capital"))
                if "api_key" not in cfg and "com" in cfg:cfg=dict(cfg["com"])
                validate_credentials(cfg)
                if cfg.get("demo",True) is not True:raise ValueError("Demo server required")
                client=CapitalClient(cfg["api_key"],cfg["identifier"],cfg["password"],demo=True)
                client.login(encrypted=cfg.get("encrypted",False))
                rows=[]
                for pair in P["universe_execute"]:
                    try:rows.append(inspect_market(client,pair,pd.Timestamp.now(tz="UTC")))
                    except Exception as exc:rows.append({"pair":pair,"status":"UNAVAILABLE","error":type(exc).__name__})
                st.json(rows,expanded=False)
            except Exception as exc:st.error(safe_broker_error(exc))
        st.caption("Broker dealing-rule units are not automatically mapped to strategy position units.")
    with st.expander("Integrated actual-data research — account and calendar evidence"):
        st.caption("Demo broker only. Seven-pair history retrieval may be slow. No execution permission.")
        if st.button("Collect full demo market universe",key="entry_universe_capture"):
            previous=st.session_state.pop("entry_universe",{})
            try:
                from fxdashboard.entry_market import refresh_universe
                cfg=dict(secret_section("capital"))
                if "api_key" not in cfg and "com" in cfg:cfg=dict(cfg["com"])
                validate_credentials(cfg)
                if cfg.get("demo",True) is not True:raise ValueError("Demo server required")
                client=CapitalClient(cfg["api_key"],cfg["identifier"],cfg["password"],demo=True)
                client.login(encrypted=cfg.get("encrypted",False))
                with st.spinner("Reading or refreshing demo history for seven pairs"):
                    st.session_state.entry_universe=refresh_universe(client,pd.Timestamp.now(tz="UTC"),previous)
            except Exception as exc:st.error(safe_broker_error(exc))
        from fxdashboard.integrated_review_ui import render as render_review
        render_review()
    mode=st.radio("Entry data",["Synthetic historical example","Capital.com demo market (read-only)"],key="entry_mode")
    pair=st.selectbox("Entry research pair",list(P["universe_execute"]),key="entry_pair")
    direction=st.radio("Research direction",["LONG","SHORT"],key="entry_direction")
    if st.button("Evaluate diagnostic setup",key="entry_evaluate"):
        try:
            if mode.startswith("Synthetic"):
                now=berlin_dt(pd.Timestamp("2026-02-10").date(),"15:00")+pd.Timedelta(seconds=30)
                data=demo_data()
            else:
                cfg=dict(secret_section("capital"))
                if "api_key" not in cfg and "com" in cfg:cfg=dict(cfg["com"])
                validate_credentials(cfg)
                if cfg.get("demo",True) is not True:raise ValueError("This research workspace requires demo server")
                client=CapitalClient(cfg["api_key"],cfg["identifier"],cfg["password"],demo=True)
                client.login(encrypted=cfg.get("encrypted",False))
                now=pd.Timestamp.now(tz="UTC")
                with st.spinner("Reading demo broker M5/M15/H1 history"):
                    data=collect(client,pair,now)
                if pd.Timestamp.now(tz="UTC")-now>pd.Timedelta(minutes=2):
                    st.warning("History collection exceeded two minutes; result is historical diagnostic only.")
            result=inspect(pair,1 if direction=="LONG" else -1,now,data,Account(),[])
            st.caption("Evaluation timestamp (Berlin): "+now.tz_convert("Europe/Berlin").isoformat())
            st.write("Technical diagnostic state: "+result["status"])
            st.error("Final execution review: BLOCKED — no authenticated account, approved calendar coverage or daily macro selection.")
            st.json({k:v for k,v in result.items() if k not in ("units","risk_pct","entry_ref","sl","tp","state_log")},expanded=False)
            st.dataframe(result.get("state_log",[]),hide_index=True,width="stretch")
        except Exception as exc:
            st.error(str(exc) if isinstance(exc,ValueError) else safe_broker_error(exc))
    st.caption("Frozen parameter set: "+P["parameter_set"]+". No persistent cache, paid calls or order endpoints.")
