"""Pair-local macro restrictions; shared market-strength and risk gates are unchanged."""
from fxsignal.params import P,split

def pair_restrictions(evidence):
    blocked=evidence.get("currency_blockers",{})
    global_block=evidence.get("status")!="RESEARCH_ONLY"
    return [{"pair":p,"status":"BLOCKED" if global_block or any(c in blocked for c in split(p)) else "MACRO_RESEARCH_AVAILABLE",
             "currency_blockers":{c:blocked[c] for c in split(p) if c in blocked},
             "global_block":global_block,"execution_permission":"NOT_GRANTED"} for p in P["universe_execute"]]
