"""Independent Streamlit entry point: streamlit run dashboard.py."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from fxsignal import intelligence as I
from fxsignal.inputs import load_events
from fxdashboard import __version__
from fxdashboard import report as R
from fxdashboard.archive import currency_bundle
from fxdashboard import central_bank as CB
from fxdashboard.cb_ui import render as render_cb
from fxdashboard.events_ui import render as render_events
from fxdashboard.news_ui import render as render_news
from fxdashboard.economy_ui import render as render_economy
from fxdashboard.storage_ui import render as render_storage
from fxdashboard.intermarket_ui import render as render_intermarket
from fxdashboard.supervisor_ui import render as render_supervisor
from fxdashboard.providers import demo_snapshot, live_snapshot
from fxdashboard.public_market import public_snapshot
from fxdashboard.broker import safe_broker_error, validate_credentials, BrokerConfigurationError, demo_auth_probe, env_label

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title="FX Dashboard | Currency Intelligence",layout="wide",page_icon="📊")
st.title("FX Dashboard")
st.caption(f"Currency Intelligence · {__version__} · Europe/Berlin · Research only")
def secret_section(name):
    """Case-insensitive lookup of a top-level Secrets section, e.g. [bls] / [BLS] / [bLS]."""
    for k in st.secrets.keys():
        if k.lower()==name.lower():
            return st.secrets[k]
    raise KeyError(name)


st.warning(R.NOTICE)
workspace=st.sidebar.radio("Workspace",["Currency dashboard","Central bank intelligence","Economic calendar & releases","Official news intelligence","Economic data intelligence","Research archive","Intermarket intelligence","Intelligence supervisor","Data Quality & Source Health","Manual Entry Research","Release Acceptance"],key="workspace")
if workspace=="Release Acceptance":
    from fxdashboard.release_ui import render as render_release
    render_release(secret_section)
    st.stop()
if workspace=="Manual Entry Research":
    from fxdashboard.entry_ui import render as render_entry
    render_entry(secret_section)
    st.stop()
if workspace=="Data Quality & Source Health":
    from fxdashboard.source_health_ui import render as render_health
    render_health()
    st.stop()
if workspace=="Central bank intelligence":
    render_cb(ROOT/"data",secret_section)
    st.stop()
if workspace=="Economic calendar & releases":
    render_events()
    st.stop()
if workspace=="Official news intelligence":
    render_news()
    st.stop()
if workspace=="Economic data intelligence":
    render_economy()
    st.stop()
if workspace=="Research archive":
    render_storage(secret_section)
    st.stop()
if workspace=="Intermarket intelligence":
    render_intermarket(secret_section)
    st.stop()
if workspace=="Intelligence supervisor":
    render_supervisor(ROOT/"data")
    st.stop()
with st.sidebar:
    st.header("Data & scoring")
    mode=st.radio("Data source",["Synthetic demonstration","Official daily reference rates (ECB + macro)","Current market data (Capital.com)"])
    model=st.selectbox("Model",list(I.MODELS)+["Custom (display only)"])
    weights=I.MODELS.get(model,I.MODELS[next(iter(I.MODELS))]).copy()
    if model.startswith("Custom"):
        weights={k:st.slider(k,0,100,round(v*100)) for k,v in weights.items()}
    omit=st.checkbox("Explicitly omit PMI if missing for all currencies",value=False)
    reviewed_cb=st.checkbox("Use reviewed CB assessments (this session)",value=False,help="Only approvals made before the market/macro snapshot; refresh after review. No change to frozen inputs.")
    st.caption("Weights are analytical preferences, not validated forecasts.")
    if mode.startswith("Official"):
        if st.button("Fetch / refresh ECB and macro data",type="primary"):
            st.session_state.pop("public_snapshot",None)
            try:
                try: key=secret_section("bls")["key"]
                except Exception: key=None
                with st.spinner("Fetching official daily rates and macro observations"):
                    st.session_state.public_snapshot=public_snapshot(ROOT/"data",key)
            except Exception as exc:
                st.error(f"Fetch failed ({type(exc).__name__}). No synthetic fallback.")
        if "public_snapshot" not in st.session_state:
            st.info("Select Fetch to load published reference rates and economic data. No broker key required.")
            st.stop()
        snap=st.session_state.public_snapshot
    elif mode.startswith("Current"):
        def broker_credentials():
            try: c=dict(st.secrets["capital"])
            except Exception: raise BrokerConfigurationError("Missing [capital] section in this app's Streamlit Secrets.") from None
            if "api_key" not in c and "com" in c:
                c=dict(c["com"])
            return validate_credentials(c)
        auth_method=st.radio("Authentication method",["Use Secrets setting","Plain API-key password","Encrypted API-key password"],key="broker_auth")
        def selected_credentials():
            c=broker_credentials().copy()
            if auth_method!="Use Secrets setting":
                c["encrypted"]=auth_method=="Encrypted API-key password"
            return c
        with st.expander("Capital.com connection diagnostics",expanded=True):
            try:
                _env=env_label(dict(st.secrets["capital"]) if "api_key" in st.secrets["capital"] else dict(st.secrets["capital"]["com"]))
            except Exception:
                _env="not configured"
            st.caption(f"Server: {_env}. Login + price reads only (orders and account endpoints are blocked). "
                       "No secret values or session tokens displayed. Each session test makes at most one login attempt.")
            if _env.startswith("LIVE"):
                st.warning("LIVE server, read-only market data. Never fund this account for this app.")
            if st.button("1. Check API key only"):
                try:
                    c=selected_credentials()
                    st.session_state["broker_probe"]=demo_auth_probe(c,encrypted=c.get("encrypted",False))
                except Exception as exc:
                    st.session_state["broker_probe"]=[{"check":"Configuration","status":"FAIL","detail":safe_broker_error(exc)}]
            if st.button("2. Test selected login method"):
                try:
                    c=selected_credentials()
                    st.session_state["broker_probe"]=demo_auth_probe(c,encrypted=c.get("encrypted",False),check_session=True)
                except Exception as exc:
                    st.session_state["broker_probe"]=[{"check":"Configuration","status":"FAIL","detail":safe_broker_error(exc)}]
            for row in st.session_state.get("broker_probe",[]):
                message=row["check"]+" — "+row["status"]+": "+row["detail"]
                if row["status"]=="PASS": st.success(message)
                else: st.error(message)
        if st.button("Fetch / refresh market and macro data",type="primary"):
            st.session_state.pop("fx_snapshot",None)
            try:
                c=selected_credentials()
                try: key=secret_section("bls")["key"]
                except Exception: key=None
                with st.spinner("Fetching market and macro observations"):
                    st.session_state.fx_snapshot=live_snapshot(c,ROOT/"data",key)
            except Exception as e:
                st.error(safe_broker_error(e))
        if "fx_snapshot" not in st.session_state:
            st.info("Configure this app's [capital] secrets, then select Fetch.")
            st.stop()
        snap=st.session_state.fx_snapshot
    else:
        snap=demo_snapshot()
demo=mode.startswith("Synthetic")
public=mode.startswith("Official")
if public:
    now,levels,cur,vc,vchg,audit=snap
    frames={}
    source="ECB daily reference rates + macro sources; not intraday prices"
    st.info("Official ECB reference rates, generally published around 16:00 on working days. No executable prices, hourly candles or intraday technical analysis.")
else:
    now,frames,cur,vc,vchg,audit=snap
    levels=R.daily_levels(frames,now)
    source="SYNTHETIC — not current data" if demo else "Capital.com H1 + macro sources (see audit)"
    if demo: st.info("SYNTHETIC DEMONSTRATION. Values and dates are examples only.")
    else: st.info("Market observations are from the Capital.com price feed; no account or order endpoints are used.")
if reviewed_cb and not demo:
    cur,audit=CB.apply_approved(cur,audit,st.session_state.get("cb_approvals",{}),now)
    st.caption("Reviewed central bank overlay enabled. Only eligible approvals predating this snapshot are used; see source audit.")
last=levels.index[-1] if len(levels) else None
price=R.observed_strength(levels)
if public:
    stale=last is None or (now.tz_convert("Europe/Berlin").date()-last.date()).days>4
    price_label="Last ECB observation date"
    price_as_of=str(last.date()) if last is not None else None
else:
    stale=last is None or now-last>pd.Timedelta(hours=96)
    price_label="Last common completed NY session (UTC)"
    price_as_of=str(last) if last is not None else None
if stale:
    price.loc[:,:]=np.nan
    st.warning("No sufficiently recent common price observations. Price scores blocked.")
stale_snapshot=not demo and pd.Timestamp.now(tz="UTC")-now>pd.Timedelta(hours=3)
if stale_snapshot:
    st.warning("Snapshot is more than 3 hours old. Refresh for current observations. Historical snapshot remains visible.")
st.caption(f"Snapshot: {now.tz_convert('Europe/Berlin'):%Y-%m-%d %H:%M %Z} · {price_label}: {price_as_of or 'Unavailable'}")
try: t=R.score_context(cur,vc,vchg,price,weights,omit_growth=omit)
except ValueError as e:
    st.error(str(e));st.stop()
pairs=R.rank_pairs(t.Combined)
tech=R.technical(frames,now)
events=[]
if not demo:
    try:
        for e in load_events(ROOT/"data"/"events.csv"):
            if now<=e.time_utc<=now+pd.Timedelta(days=7):
                events.append({"currency":e.currency,"kind":e.kind,"Berlin time":e.time_utc.tz_convert("Europe/Berlin").isoformat()})
    except Exception: st.warning("Manual event calendar could not be read.")
events=pd.DataFrame(events)
ok=t.Combined.dropna().sort_values(ascending=False)
distinct=len(ok)>=2 and ok.iloc[0]>ok.iloc[-1]
a,b,c,d=st.columns(4)
a.metric("Highest composite",ok.index[0] if distinct else "N/A",f"{ok.iloc[0]:+.2f}" if distinct else None)
b.metric("Lowest composite",ok.index[-1] if distinct else "N/A",f"{ok.iloc[-1]:+.2f}" if distinct else None)
c.metric("Eligible currencies",f"{len(ok)}/6")
d.metric("Risk regime",t.attrs.get("regime") or "Unavailable")
if not distinct:
    st.info("No distinct strongest/weakest composite ranking is available.")
tabs=st.tabs(["Overview","Macro & sentiment","Technical & risk","Daily report","Research & health"])
with tabs[0]:
    st.subheader("Relative market strength")
    horizon=st.radio("Observation horizon",[1,5,20],index=1,horizontal=True)
    observed=price[f"RS{horizon}d"].dropna().sort_values(ascending=False)*100
    if not observed.empty:
        fig=px.bar(observed.rename("Relative log return (%)").reset_index(),x="index",y="Relative log return (%)",
                   color="Relative log return (%)",color_continuous_scale="RdYlGn",color_continuous_midpoint=0)
        fig.update_layout(xaxis_title="",coloraxis_showscale=False,height=320,margin=dict(l=20,r=20,t=20,b=20))
        st.plotly_chart(fig,width="stretch")
    else: st.info("No synchronized recent price observations.")
    if len(levels)>horizon:
        hist=levels.diff(horizon)
        hist=hist.sub(hist.mean(axis=1),axis=0)*100
        st.line_chart(hist.tail(60),y_label="Relative log return (%)")
        st.caption("Historical chart: common observations, not imputed across missing pairs. ECB mode uses daily fixings, not NY closes.")
    st.subheader("Currency intelligence — descriptive scores")
    show=t[["Fundamental","Market","Sentiment","Combined","Coverage","status","missing","Divergence"]].sort_values("Combined",ascending=False)
    st.dataframe(show.style.format({k:"{:+.2f}" for k in ["Fundamental","Market","Sentiment","Combined"]}|{"Coverage":"{:.0%}"},na_rep="N/A"),width="stretch")
    st.caption("Pillars are independent equal-factor aggregates. The composite uses selected weights. Missing active inputs block composites.")
    st.dataframe(price[["RS1d","RS5d","RS20d"]].mul(100).style.format("{:+.2f}%",na_rep="N/A"),width="stretch")
    st.subheader("Pair divergence matrix")
    pm=I.pair_matrix(t.Combined)
    st.dataframe(pm.style.background_gradient(cmap="RdYlGn",vmin=-4,vmax=4,axis=None).format("{:+.2f}",na_rep="N/A"),width="stretch")
    st.caption("Base currency in rows, quote currency in columns. A difference is not a forecast or an order.")
    st.dataframe(pairs,width="stretch",hide_index=True)
    st.subheader("Selected versus effective weights")
    wt=pd.DataFrame({"requested":weights,"effective":t.attrs["effective_weights"]}).fillna(0)
    if wt.requested.sum(): wt.requested/=wt.requested.sum()
    st.dataframe(wt.style.format("{:.1%}"),width="stretch")
    if t.attrs["omitted"]: st.warning("Explicitly omitted: "+", ".join(t.attrs["omitted"]))
with tabs[1]:
    st.subheader("Monetary policy and macroeconomic inputs")
    def value(x):
        return x.value if x is not None and x.usable else np.nan
    mac=[]
    for c in I.CCY:
        x=cur.get(c)
        if x is None: continue
        mac.append({"Currency":c,"Decision (see audit)":x.cb_decision or "Unavailable","Hold bias (see audit)":x.cb_hold_bias if x.cb_decision=="hold" else np.nan,
                    "2Y change 20d (bp)":value(x.y2_change_20d_bp),"CPI YoY (%)":value(x.cpi_latest),
                    "Prior CPI YoY (%)":value(x.cpi_prior),"PMI":value(x.pmi),"COT percentile":value(x.cot_pct)})
    mac=pd.DataFrame(mac).set_index("Currency") if mac else pd.DataFrame()
    st.dataframe(mac,width="stretch")
    st.caption("Central bank inputs remain manual unless the reviewed overlay is enabled and eligible. PMI remains manual. See source audit for provenance.")
    if "2Y change 20d (bp)" in mac:
        st.subheader("Relative yield momentum")
        ym=mac["2Y change 20d (bp)"].reindex(I.CCY)
        st.dataframe(I.pair_matrix(ym).style.format("{:+.1f}",na_rep="N/A"),width="stretch")
        st.caption("Difference in 20-day changes, not the level of the interest-rate spread.")
    st.subheader("Factor score detail")
    st.dataframe(t[list(R.FACTORS)].style.format("{:+.1f}",na_rep="N/A"),width="stretch")
    st.subheader("Positioning and risk sentiment")
    st.write(f"VIX: {vc if vc is not None else 'Unavailable'} · 5-day change: {vchg if vchg is not None else 'Unavailable'}")
    if "COT percentile" in mac and mac["COT percentile"].notna().any():
        st.bar_chart(mac["COT percentile"],y_label="Positioning percentile")
    st.caption("COT is a weekly positioning measure, not live order flow.")
    st.subheader("Economic calendar — next seven days (Berlin)")
    if events.empty: st.info("No events available in the manual calendar. This does not establish that no events are scheduled.")
    else: st.dataframe(events,hide_index=True,width="stretch")
    st.caption("Open Economic calendar & releases for official meeting dates and timestamp-validated CSV surprise calculations.")
with tabs[2]:
    st.subheader("D1 / H4 market structure")
    if public: st.info("D1/H4 broker technical context unavailable in ECB reference-rate mode. Switch to the hourly demo feed for technical charts.")
    else:
        st.dataframe(tech,width="stretch",hide_index=True)
        st.caption("EMA20/EMA50 trend context from completed NY-aligned bars; no entry or target recommendation.")
    if frames:
        p=st.selectbox("Observed pair",list(frames))
        h=R.closed_hourly(frames,now).get(p)
        if h is not None and not h.empty:
            st.line_chart(h["close"].tail(240),y_label=p+" hourly close")
    st.subheader("Currency correlation")
    if len(levels)>21:
        corr=levels.diff().sub(levels.diff().mean(axis=1),axis=0).tail(60).corr()
        st.dataframe(corr.style.background_gradient(cmap="RdBu",vmin=-1,vmax=1,axis=None).format("{:+.2f}",na_rep="N/A"),width="stretch")
        st.caption("Correlation of demeaned log returns across the latest 60 common sessions; not a position-sizing model.")
    else: st.info("Insufficient common sessions.")
    st.error("Capital protection: no real-money trade authorization. No broker orders or portfolio changes are available in this app.")
with tabs[3]:
    st.subheader("Daily v10-style intelligence report")
    md=R.markdown_report(t,pairs,now,price_as_of,source,model,audit,events,tech,price_label=price_label)
    if public and not demo and not stale_snapshot:
        st.session_state.public_archive_bundle=currency_bundle(now,source,model,weights,t.attrs["effective_weights"],t.attrs["omitted"],price_as_of,t,pairs,audit,md)
    else:
        st.session_state.pop("public_archive_bundle",None)

    st.markdown(md)
    stamp=now.tz_convert("Europe/Berlin").strftime("%Y%m%d_%H%M")
    st.download_button("Download daily report (.md)",md,file_name=f"fx_daily_{stamp}.md",mime="text/markdown")
    export=t.rename_axis("currency").reset_index().assign(snapshot_utc=now.isoformat(),source=source,model=model,price_observation=price_as_of)
    st.download_button("Download factor and ranking snapshot (.csv)",export.to_csv(index=False),
                       file_name=f"fx_snapshot_{stamp}.csv",mime="text/csv")
with tabs[4]:
    st.subheader("Research record — frozen")
    result=json.loads((ROOT/"reports/v10r/v10r_result.json").read_text())
    ic=pd.DataFrame({m:{h:hs[h]["dev_mean"] for h in ("4h","1d","5d","20d") if isinstance(hs.get(h),dict)} for m,hs in result["ic"].items() if m.startswith("M")}).T
    st.dataframe(ic.style.format("{:+.3f}"),width="stretch")
    st.caption("Historical information coefficients, 2013–2020. The new completed-session display calculation is not the frozen tested v10-R feature.")
    with st.expander("Consolidated historical research report"):
        st.markdown((ROOT/"reports/FINAL_forex_research_report.md").read_text())
    st.subheader("Prediction journal")
    journal=ROOT/"data/journal/v10r_summary.json"
    if journal.exists():
        j=json.loads(journal.read_text())
        st.write({k:j.get(k) for k in ["frozen_id","records","first_record","updated_utc"]})
        st.dataframe(pd.DataFrame([{"model":m,"horizon":h,**v} for m,hs in j.get("models",{}).items() for h,v in hs.items()]),width="stretch")
    else: st.info("No independently recorded forward journal yet. The copied scheduled workflow remains inactive. Downloaded reports are not a validated prediction log.")
    st.subheader("Source health and provenance")
    cols=["ccy","factor","status","value","obs","released","source","note","fetched","sha256"]
    st.dataframe(audit.reindex(columns=cols),hide_index=True,width="stretch")
    st.caption("No missing value is silently filled with zero. Audit URLs and credentials are not displayed.")
    st.subheader("Governance")
    st.write("Original source: anbharad/fxsignal @ 2bd34e7. Frozen engines retained. No strategy optimisation, no access to the protected 2024–2026 holdout, no scheduled production jobs.")
