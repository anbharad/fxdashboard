"""Manual evidence input; records attestations, never grants execution permission."""
import json
import pandas as pd
import streamlit as st
from fxsignal.risk import Account,OpenPosition,Event,account_input_errors
from fxsignal.params import CURRENCIES,P
from fxsignal.timeutil import berlin_dt,berlin_date
from fxdashboard.manual_execution_review import CalendarEvidence
from fxdashboard.integrated_review import workflow

def parse_account(raw):
    obj=json.loads(raw)
    required=set(Account.__dataclass_fields__)
    if not isinstance(obj,dict) or set(obj)!=required:raise ValueError("Provide every account field explicitly")
    obj["open_positions"]=[OpenPosition(**p) for p in obj["open_positions"]]
    a=Account(**obj)
    if a.currency!="EUR" or account_input_errors(a):raise ValueError("Invalid EUR account evidence")
    if not isinstance(a.pairs_traded_today,list):raise ValueError("Invalid traded pair list")
    return a

def parse_calendar(raw,now):
    obj=json.loads(raw)
    reviewed=pd.Timestamp(obj["reviewed_at"]);until=pd.Timestamp(obj["covered_until"])
    if reviewed.tzinfo is None or until.tzinfo is None:raise ValueError("Calendar timestamps require timezone")
    events=tuple(Event(e["currency"],e["kind"],pd.Timestamp(e["time_utc"])) for e in obj["events"])
    if any(e.currency not in CURRENCIES or e.kind not in ("CB","CPI","LABOUR","GDP") or e.time_utc.tzinfo is None for e in events):
        raise ValueError("Invalid calendar event")
    if not set(obj["currencies"]).issubset(CURRENCIES) or not obj["currencies"] or not obj["sources"] or not all(isinstance(s,str) and s.startswith("https://") for s in obj["sources"]):
        raise ValueError("Explicit currency source coverage required")
    if any(type(obj[x]) is not bool for x in ("reviewer_confirmed","jpy_intervention","aud_audit_pass")):
        raise ValueError("Explicit boolean attestations required")
    holidays=frozenset((pd.Timestamp(d).date(),m) for d,m in obj["holidays"])
    return CalendarEvidence(reviewed,until,tuple(obj["currencies"]),tuple(obj["sources"]),obj["reviewer_confirmed"],events,holidays,obj["jpy_intervention"],obj["aud_audit_pass"])

def render(secret_section=None,auth="Saved configuration"):
    st.warning("Manual evidence only. No account endpoints, live order submission or independently verified calendar completeness.")
    account=st.text_area("Account evidence JSON (all Account fields)",key="integrated_account")
    account_time=st.text_input("Account observation timestamp (ISO 8601 with timezone)",key="integrated_account_time")
    calendar=st.text_area("Calendar evidence JSON (reviewed_at, covered_until, currencies, sources, reviewer_confirmed, events, holidays, jpy_intervention, aud_audit_pass)",key="integrated_calendar")
    pending=st.checkbox("Another candidate or manual order is pending",value=True,key="integrated_pending")
    st.caption("Supply actual values, never defaults. No data are saved to disk. Broker history must be collected separately.")
    st.caption("Recent official and supplementary statistical snapshots add conservative event warnings; they never certify completeness.")
    if st.button("Assess integrated research readiness",key="integrated_review"):
        st.session_state.pop("daily_research_result",None)
        try:
            now=pd.Timestamp.now(tz="UTC")
            a=parse_account(account);cal=parse_calendar(calendar,now)
            quotes={};metadata={}
            if secret_section is not None and not pending and st.session_state.get("entry_universe"):
                from fxdashboard.entry_broker import configured_client
                from fxdashboard.capital_stream import collect
                from fxsignal.connectors.capital import CapitalClient
                client,env=configured_client(secret_section,CapitalClient,auth)
                if env!=st.session_state.get("entry_environment"):raise ValueError("Market environment changed; recollect history")
                from fxdashboard.broker_metadata import inspect_market
                for pair in P["universe_execute"]:
                    try:
                        market=client.market(pair)
                        stamp=pd.Timestamp.now(tz="UTC")
                        class Captured:
                            def market(self,p):return market
                        row=inspect_market(Captured(),pair,stamp)
                        row["metadata_observed_utc"]=stamp.isoformat()
                        metadata[pair]=row
                    except Exception:continue
                quotes=collect(client,list(P["universe_execute"]),lambda:pd.Timestamp.now(tz="UTC"))
                now=pd.Timestamp.now(tz="UTC")
            official,_=st.session_state.get("statistical_calendar",([],[]))
            supplementary,_=st.session_state.get("supplementary_calendar",([],{}))
            policy,_=st.session_state.get("calendar_snapshot",([],[]))
            policy=[dict(row,retrieved_utc=st.session_state.get("calendar_collected_utc")) for row in policy]
            result=workflow(st.session_state.get("entry_macro_snapshot"),st.session_state.get("entry_universe",{}),a,pd.Timestamp(account_time),cal,now,pending,quotes=quotes,calendar_rows=[*official,*supplementary],policy_rows=policy,broker_metadata=metadata)
            st.session_state.daily_research_result=(now,result)
            st.write({"Primary":result.get("primary"),"Backup":result.get("backup"),"Status":result["status"]})
            st.dataframe(result["plans"],hide_index=True)
            st.dataframe([dict(pair=x["pair"],technical_status=x["technical_status"],final_decision=x["final_decision"],**x["research_levels"]) for x in result["signals"]],hide_index=True)
            st.json(result,expanded=False)
        except Exception as exc:
            from fxdashboard.broker import safe_broker_error
            st.error("Review unavailable: "+safe_broker_error(exc))

    if secret_section is not None and st.session_state.get("daily_research_result"):
        from fxdashboard.research_journal_ui import render as journal
        journal(secret_section,st.session_state.daily_research_result)
