"""Central bank workbench; no paid calls without explicit review access."""
from dataclasses import asdict
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
import streamlit as st
from fxdashboard import central_bank as C
from fxdashboard import cb_nlp as N

def render(data_dir,secret_section):
    st.header("Central bank intelligence")
    st.caption("Official statement collection → local NLP evidence extraction (optional AI) → deterministic policy score → human review. Research only.")
    docs=st.session_state.setdefault("cb_documents",{})
    proposals=st.session_state.setdefault("cb_proposals",{})
    approvals=st.session_state.setdefault("cb_approvals",{})
    errors=st.session_state.setdefault("cb_errors",{})
    previous=st.session_state.setdefault("cb_previous",{})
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
                    proposals.pop(c,None);approvals.pop(c,None);previous.pop(c,None)
                docs[c]=doc;errors.pop(c,None)
            else:
                errors[c]=error
                approvals.pop(c,None)
    if st.button("Analyse all collected statements — free NLP",disabled=not docs):
        for c,doc in docs.items():
            if c in errors:continue
            try:
                proposals[c]=N.analyse(doc)
                approvals.pop(c,None)
            except Exception:
                proposals.pop(c,None);approvals.pop(c,None)
                st.error(c+" — local analysis unavailable")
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
        st.info("Local NLP is free and requires no API key or reviewer password. Optional OpenAI analysis remains disabled without credentials.")
    else:
        password=st.text_input("Reviewer access password",type="password",key="cb_review_access")
        authorized=bool(password) and hmac.compare_digest(str(password).encode(),str(review).encode())
        if not authorized:st.caption("Reviewer access required for paid AI calls and approvals.")
    authorized=bool(key and review and 'authorized' in locals() and authorized)
    for c,doc in docs.items():
        with st.expander(f"{c} · {doc.bank} · {doc.date}"):
            st.write(doc.discovery)
            st.link_button("Open official source",doc.url)
            st.caption(f"Retrieved UTC {doc.fetched_utc} | SHA-256 {doc.sha256}")
            st.text_area("Extracted statement",doc.text,height=180,disabled=True,key=f"statement_{c}_{doc.sha256}")
            if st.button("Analyse with local NLP (free)",key=f"nlp_{c}",disabled=c in errors):
                proposals[c]=N.analyse(doc);approvals.pop(c,None)
            if st.button("Collect previous statement",key=f"prior_{c}",disabled=c in errors):
                try:
                    with st.spinner("Finding previous official statement"):
                        previous[c]=C.collect_previous(doc)
                except Exception:
                    previous.pop(c,None);st.warning("Previous statement unavailable.")
            if c in previous:
                prior=previous[c]
                cmp=N.comparison(doc,prior)
                st.link_button("Open previous statement",prior.url)
                st.caption("Previous candidate: "+prior.date+" — descriptive comparison only; verify adjacency.")
                st.write({"Previous decision":cmp["decision_before"],"Current decision":cmp["decision_now"],
                          "Previous rate":cmp["rate_before"],"Current rate":cmp["rate_now"]})
                st.dataframe(cmp["factor_changes"],hide_index=True,width="stretch")
            if st.button("Generate AI assessment",key=f"analyse_{c}",disabled=not authorized or c in errors):
                try:
                    with st.spinner("Extracting evidence and policy implications"):
                        proposals[c]=C.analyse(doc,key,model)
                    approvals.pop(c,None)
                except Exception as exc:
                    st.error(str(exc) if isinstance(exc,(ValueError,RuntimeError)) else type(exc).__name__)
            p=proposals.get(c)
            if not p:continue
            st.write({"Decision":p["decision"],"Policy rate (extracted)":p["rate_after"],
                      "Hold bias":p["hold_bias"],"CB score":p["score"],"Evidence coverage":p["coverage"],"Model":p.get("model")})
            st.write(p["summary"])
            st.write("Decision evidence:",p["decision_evidence"])
            st.dataframe([{"Factor":k,"Weight":C.WEIGHTS[k],"Direction":v["direction"],"Evidence":v["evidence"]} for k,v in p["factors"].items()],
                         hide_index=True,width="stretch")
            st.caption("Exact quotation checks establish textual provenance, not correctness of interpretation. Review the decision, rate and factor classifications.")
            local=p.get("method")==N.VERSION
            can_review=local or authorized
            confirmed=st.checkbox("I reviewed the decision and evidence against the official document",key=f"confirm_{c}_{doc.sha256}_{p.get('analysed_utc','')}")
            if st.button("Approve for future snapshots (this session only)",key=f"approve_{c}",disabled=not can_review or not confirmed or c in errors or not C.approval_allowed(doc,p)):
                approvals[c]={"document":doc,"proposal":p,"approved_utc":C.utcnow().isoformat()}
                st.success("Approved. Enable reviewed CB overlay and refresh market/macro data to use it.")
            if c in approvals and st.button("Revoke approval",key=f"revoke_{c}",disabled=not can_review):
                approvals.pop(c,None);st.rerun()
    if docs:
        export={"method":C.VERSION,"documents":[asdict(d) for d in docs.values()],"proposals":proposals,"previous_documents":[asdict(d) for d in previous.values()],
                "approvals":{c:{"approved_utc":r["approved_utc"],"source_sha256":r["document"].sha256} for c,r in approvals.items()}}
        from hashlib import sha256
        archive_hash=sha256(json.dumps({"export":export,"errors":errors},sort_keys=True).encode()).hexdigest()
        if st.session_state.get("cb_archive_hash")!=archive_hash:
            st.session_state.cb_archive_hash=archive_hash
            st.session_state.cb_archive_utc=C.utcnow().isoformat()
        st.download_button("Download central bank evidence and review record",json.dumps(export,indent=2),file_name="cb_evidence.json",mime="application/json")
    st.caption("Approvals are session-local and disappear on reboot. No shared persistence or automatic scoring changes. The frozen research journal is unaffected.")
