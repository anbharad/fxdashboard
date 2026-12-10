import pandas as pd
import streamlit as st
from fxdashboard.storage import Store
from fxdashboard.forward_paper import record_validated,summarize
from fxsignal.params import P

def render(dsn,ca):
    with st.expander("Paper trade observations — manual simulation only"):
        st.caption("Link an operator-reported simulation to a previously archived technical candidate. Explicit modeled round-trip costs required. No actual broker fills or account P&L. Not a trading authorization.")
        ident=st.text_input("Prior research record ID",key="paper_review_id")
        pair=st.selectbox("Simulated pair",list(P["universe_execute"]),key="paper_pair")
        side=st.radio("Simulated direction",["LONG","SHORT"],key="paper_side")
        entry=st.text_input("Simulated entry price",key="paper_entry")
        exit_price=st.text_input("Simulated exit price",key="paper_exit")
        et=st.text_input("Entry timestamp with timezone",key="paper_et")
        xt=st.text_input("Exit timestamp with timezone",key="paper_xt")
        cost=st.text_input("Modeled round-trip cost (pips, excluding costs already embedded in fill prices)",key="paper_cost")
        consent=st.checkbox("I confirm these are simulated observations, not real fills",key="paper_consent")
        if st.button("Record simulated observation",disabled=not consent,key="paper_save"):
            try:
                db=Store.postgres(dsn,ca)
                try:ident,inserted=record_validated(db,ident,pair,side,float(entry),float(exit_price),pd.Timestamp(et),pd.Timestamp(xt),pd.Timestamp.now(tz="UTC"),float(cost))
                finally:db.close()
                st.write({"record_id":ident,"inserted":inserted})
            except Exception as exc:st.error("Paper observation not recorded: "+type(exc).__name__)

        if st.button("Calculate prospective simulation metrics",key="paper_metrics"):
            try:
                db=Store.postgres(dsn,ca)
                try:metrics=summarize([db.read(r["id"]) for r in db.list("paper_trade_observation",100)])
                finally:db.close()
                st.caption("Latest 100 archived rows only; legacy and conflicting observations excluded. Modeled R, not EUR account returns or live performance.")
                st.json(metrics)
            except Exception as exc:st.error("Metrics unavailable: "+type(exc).__name__)
