from datetime import datetime, timezone
import pandas as pd
import streamlit as st
from fxdashboard import economic_calendar as E, release_surprises as S, statistical_calendar as T
def render():
    st.header("Economic calendar & releases")
    st.caption("Official meeting dates; no invented release times or analyst consensus.")
    t1,t2,t3,t4=st.tabs(["Policy calendar","Release surprises","Statistical releases","International supplementary calendar"])
    with t1:
        if st.button("Refresh official policy calendar"):
            with st.spinner("Reading official calendars"):
                st.session_state.calendar_snapshot=E.collect()
                st.session_state.calendar_collected_utc=datetime.now(timezone.utc).isoformat()
        rows,audit=st.session_state.get("calendar_snapshot",([],[]))
        if rows:st.dataframe(rows,hide_index=True,width="stretch")
        else:st.info("No calendar snapshot collected. Empty is not evidence that no meetings are scheduled.")
        st.dataframe(audit,hide_index=True,width="stretch")
        st.caption("Dates are local to the issuing bank. Unknown release times are not mapped to Berlin midnight. This is not a full CPI/payroll calendar.")
    with t2:
        st.caption("Import only data you may use. Actual must be the first reported release, not a revision. Consensus timestamp must precede release.")
        st.download_button("Download CSV template",",".join(S.REQUIRED)+"\n","release_surprise_template.csv","text/csv")
        upload=st.file_uploader("Upload first-release actual / consensus CSV",type=["csv"])
        if upload:
            try:
                df=S.calculate(pd.read_csv(upload))
                st.dataframe(df,width="stretch",hide_index=True)
                st.download_button("Download calculated surprises",df.to_csv(index=False),"release_surprises.csv","text/csv")
            except Exception as e:st.error(str(e) if isinstance(e,ValueError) else type(e).__name__)
        st.info("No analyst-consensus feed configured. Raw surprise = actual minus consensus in matching units; no aggregate index or trade signal.")

    with t3:
        st.markdown("[Eurostat official calendar subscription instructions](https://ec.europa.eu/eurostat/subscribe/ics.format)")
        st.caption("Official statistical releases in Berlin time. ABS covers the current calendar view only; Eurostat requires a validated feed. Missing coverage is shown in the source audit. Dates can be revised.")
        if st.button("Refresh statistical releases"):
            with st.spinner("Reading official statistical schedules"):
                st.session_state.statistical_calendar=T.collect()
                st.session_state.statistical_calendar_collected_utc=datetime.now(timezone.utc).isoformat()
        rows,audit=st.session_state.get("statistical_calendar",([],[]))
        if any(a.get("publisher")=="BLS" and a.get("status")=="UNAVAILABLE" for a in audit):
            st.warning("BLS release dates unavailable. BEA releases alone do not constitute a complete US calendar.")
        if any(a.get("publisher")=="ABS" for a in audit):
            st.warning("Australian calendar coverage is partial. ABS times are provisional and must be rechecked before trading; missing events do not indicate a clear trading window.")
        if any(a.get("publisher")=="Japan Statistics Bureau" for a in audit):
            st.warning("Japanese statistical coverage is CPI only. Published normal release times are provisional; reconfirm event-specific timing. Missing releases do not establish a clear trading window.")
        if any(a.get("publisher")=="Swiss FSO" for a in audit):
            st.warning("Swiss calendar covers 2026 reference-period CPI/PPI schedules only, through January 2027. Times are provisional; renew annual sources and verify before trading.")
        st.dataframe(audit,hide_index=True,width="stretch")
        st.dataframe(rows,hide_index=True,width="stretch")

    with t4:
        st.markdown("[Economic calendar by ShowMyTrades](https://showmytrades.com/tools/economic-calendar) · [API terms](https://showmytrades.com/docs/api/economic-calendar)")
        from fxdashboard import supplementary_calendar as A
        from fxdashboard.calendar_review import review_snapshot
        st.warning("Supplementary third-party schedules only. Not independently confirmed, not a complete calendar, and not used for trading eligibility. Official schedules remain separate.")
        if st.button("Refresh international calendar"):
            with st.spinner("Reading supplementary schedules"):
                st.session_state.supplementary_calendar=A.collect(datetime.now(timezone.utc))
                st.session_state.supplementary_calendar_collected_utc=datetime.now(timezone.utc).isoformat()
        supplementary,audit=st.session_state.get("supplementary_calendar",([],{}))
        official,_=st.session_state.get("statistical_calendar",([],[]))
        reviewed,summary=review_snapshot(supplementary,official,datetime.now(timezone.utc))
        if audit:
            st.json(audit)
        if summary["status"]!="CURRENT":
            st.info("No current supplementary snapshot. Refresh before reviewing events.")
        else:
            st.caption("Comparison uses exact normalized event names only; unmatched events may still refer to the same release. A match does not establish independent confirmation.")
            st.json(summary)
            currencies=st.multiselect("Calendar currencies",list(A.CURRENCIES),default=list(A.CURRENCIES),key="supplementary_currencies")
            impacts=st.multiselect("Calendar impact",["high","medium"],default=["high","medium"],key="supplementary_impact")
            st.dataframe([r for r in reviewed if r["currency"] in currencies and r["impact"] in impacts],hide_index=True,width="stretch")
