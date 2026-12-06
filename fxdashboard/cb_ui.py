"""Central bank workbench; no paid calls without explicit review access."""
from dataclasses import asdict
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
import streamlit as st
from fxdashboard import central_bank as C

def render(data_dir,secret_section):
    st.header("Central bank intelligence")
    st.caption("Official statement collection → AI evidence extraction → deterministic policy score → human review. Research only.")
    docs=st.session_state.setdefault("cb_documents",{})
    proposals=st.session_state.setdefault("cb_proposals",{})
    approvals=st.session_state.setdefault("cb_approvals",{})
    errors=st.session_state.setdefault("cb_errors",{})
    baseline=C.manual_rows(data_dir/"cb_decisions.csv")
    if st.button("Collect latest official statements (all six banks)"):
        def task(c):
            try:return c,C.collect(c,baseline.get(c)),None
            except Exception as e:return c,None,type(e).__name__+": "+(str(e) if isinstance(e,ValueError) else "Source unavailable")
        with st.spinner("Reading official central bank publications"):
            with ThreadPoolExecutor(max_workers=3) as pool:
                results=list(pool.map(task,C.BANKS))
        for c,doc,error in results:
            if doc:
                old=docs.get(c)
                if old is None or old.sha256!=doc.sha256 or old.discovery!=doc.discovery:
                    proposals.pop(c,None);approvals.pop(c,None)
                docs[c]=doc;errors.pop(c,None)
            else:
                errors[c]=error
                approvals.pop(c,None)
    st.dataframe([{"Currency":c,"Central bank":C.BANKS[c][0],
                   "Manual decision date":baseline.get(c,{}).get("meeting_date","—"),
                   "Collected date":docs[c].date if c in docs else "—",
                   "Source status":errors.get(c,docs[c].discovery if c in docs else "Not collected"),
                   "Decision proposal":proposals.get(c,{}).get("decision","—"),
                   "CB score":proposals.get(c,{}).get("score"),
                   "Review":"Approved (session)" if c in approvals else "Pending"} for c in C.BANKS],
                 hide_index=True,width="stretch")
    st.caption("Collection is on demand. A fallback or failed discovery cannot be approved. The latest known manual decision is a minimum date, not proof of freshness.")
    try:
        cfg=secret_section("openai")
        key=cfg.get("api_key","")
        model=cfg.get("model","gpt-4o-mini")
        review=cfg.get("review_password","")
    except Exception:key=model=review=""
    if not key or not review:
        st.info("AI analysis is optional. Configure [openai] api_key, model and a strong review_password in Streamlit Secrets. Official collection is keyless.")
    else:
        password=st.text_input("Reviewer access password",type="password",key="cb_review_access")
        authorized=bool(password) and hmac.compare_digest(str(password),str(review))
        if not authorized:st.caption("Reviewer access required for paid AI calls and approvals.")
    authorized=bool(key and review and 'authorized' in locals() and authorized)
    for c,doc in docs.items():
        with st.expander(f"{c} · {doc.bank} · {doc.date}"):
            st.write(doc.discovery)
            st.link_button("Open official source",doc.url)
            st.caption(f"Retrieved UTC {doc.fetched_utc} | SHA-256 {doc.sha256}")
            st.text_area("Extracted statement",doc.text,height=180,disabled=True,key=f"statement_{c}_{doc.sha256}")
            if st.button("Generate AI assessment",key=f"analyse_{c}",disabled=not authorized or c in errors):
                try:
                    with st.spinner("Extracting evidence and policy implications"):
                        proposals[c]=C.analyse(doc,key,model)
                    approvals.pop(c,None)
                except Exception as exc:
                    st.error(str(exc) if isinstance(exc,(ValueError,RuntimeError)) else type(exc).__name__)
            p=proposals.get(c)
            if not p:continue
            st.write({"Decision":p["decision"],"Policy rate (AI extraction)":p["rate_after"],
                      "Hold bias":p["hold_bias"],"CB score":p["score"],"Evidence coverage":p["coverage"],"Model":p.get("model")})
            st.write(p["summary"])
            st.write("Decision evidence:",p["decision_evidence"])
            st.dataframe([{"Factor":k,"Weight":C.WEIGHTS[k],"Direction":v["direction"],"Evidence":v["evidence"]} for k,v in p["factors"].items()],
                         hide_index=True,width="stretch")
            st.caption("Exact quotation checks establish textual provenance, not correctness of interpretation. Review the decision, rate and factor classifications.")
            if st.button("Approve for future snapshots (this session only)",key=f"approve_{c}",disabled=not authorized or c in errors or not C.approval_allowed(doc,p)):
                approvals[c]={"document":doc,"proposal":p,"approved_utc":C.utcnow().isoformat()}
                st.success("Approved. Enable reviewed CB overlay and refresh market/macro data to use it.")
            if c in approvals and st.button("Revoke approval",key=f"revoke_{c}",disabled=not authorized):
                approvals.pop(c,None);st.rerun()
    if docs:
        export={"method":C.VERSION,"documents":[asdict(d) for d in docs.values()],"proposals":proposals,
                "approvals":{c:{"approved_utc":r["approved_utc"],"source_sha256":r["document"].sha256} for c,r in approvals.items()}}
        st.download_button("Download central bank evidence and review record",json.dumps(export,indent=2),file_name="cb_evidence.json",mime="application/json")
    st.caption("Approvals are session-local and disappear on reboot. No shared persistence or automatic scoring changes. The frozen research journal is unaffected.")
