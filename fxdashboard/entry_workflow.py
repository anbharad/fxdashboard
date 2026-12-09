"""Research integration of frozen macro selection and entry engine.
A synthetic fixture is not current macro evidence or trade permission.
"""
from fxsignal.signal import MacroInputs,evaluate
from fxsignal.macro import CurrencyInputs,Obs
from fxsignal.risk import Account
from fxsignal.synth import demo_data
from fxsignal.timeutil import berlin_dt
import pandas as pd
from dataclasses import asdict

def synthetic_macro():
    def inputs(decision,yield_change,pmi,cpi,prior):
        return CurrencyInputs(cb_decision=decision,y2_change_20d_bp=Obs(yield_change),
            cpi_latest=Obs(cpi),cpi_prior=Obs(prior),pmi=Obs(pmi),cot_pct=Obs(50))
    cur={c:inputs("hold",0,50,2,2) for c in ("EUR","USD","GBP","JPY","CHF","AUD")}
    cur["EUR"]=inputs("hike",20,54,2.6,2.4)
    cur["USD"]=inputs("cut",-20,46,1.2,1.5)
    return MacroInputs(cur,{c:0.0 for c in cur},18,0)

def demo_workflow():
    now=berlin_dt(pd.Timestamp("2026-02-10").date(),"15:00")+pd.Timedelta(seconds=30)
    out=evaluate(now,demo_data(),synthetic_macro(),[],set(),Account())
    plan=out["plan"]
    return {"mode":"SYNTHETIC_RESEARCH","as_of":now.isoformat(),
        "currency_scores":plan["currency_scores"],"plans":[asdict(p) for p in plan["plans"].values()],
        "primary":plan["primary"],"backup":plan["backup"],
        "signals":[dict(s,execution_permission="NOT_GRANTED") for s in out["signals"]],
        "execution_permission":"NOT_GRANTED",
        "blockers":["SYNTHETIC_INPUTS","ACCOUNT_UNVERIFIED","CALENDAR_UNVERIFIED"]}
