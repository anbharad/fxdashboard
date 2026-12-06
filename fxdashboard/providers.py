"""Data adapters. Demo is synthetic; broker mode uses only a demo account."""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
from fxsignal import intelligence as I
from fxsignal.connectors.capital import CapitalClient
from fxsignal.macro import CurrencyInputs, Obs
from fxsignal import macrodata
from fxdashboard.broker import validate_credentials, safe_broker_error, env_label

def demo_snapshot():
    as_of=pd.Timestamp("2026-02-10 15:00",tz="Europe/Berlin").tz_convert("UTC")
    idx=pd.date_range(as_of-pd.Timedelta(days=115),as_of,freq="h")
    ny=idx.tz_convert("America/New_York")
    idx=idx[((ny.dayofweek<4)|((ny.dayofweek==4)&(ny.hour<17))|((ny.dayofweek==6)&(ny.hour>=17)))]
    rng=np.random.default_rng(42)
    frames={}
    for i,(c,(p,inv)) in enumerate(I.USD_PAIRS.items()):
        x=np.exp(np.cumsum(rng.normal((i-2)*0.000018,0.00035,len(idx))))
        x=x*({"JPY":150,"CHF":0.9,"AUD":0.65,"GBP":1.25,"EUR":1.1}[c])
        frames[p]=pd.DataFrame({k:x for k in ("open","high","low","close")},index=idx)
    cur={}
    for i,c in enumerate(I.CCY):
        cur[c]=CurrencyInputs(cb_decision="hold",cb_hold_bias=(i%3)-1,
          y2_change_20d_bp=None if c=="CHF" else Obs((i-2)*7.0),
          cpi_latest=Obs(2.0+i*.1),cpi_prior=Obs(2.1),pmi=Obs(48+i),cot_pct=Obs(15+i*14))
    audit=[{"ccy":c,"factor":"Synthetic example","status":"DEMO","source":"Generated fixture"} for c in I.CCY]
    return as_of,frames,cur,18.0,0.0,pd.DataFrame(audit)

def live_snapshot(credentials, data_dir: Path, bls_key=None):
    """Explicit fetch only. Login + price reads only (client allowlist); live server only when allow_live_readonly = true."""
    as_of=pd.Timestamp.now(tz="UTC").floor("min")
    validate_credentials(credentials)
    cl=CapitalClient(credentials["api_key"],credentials["identifier"],credentials["password"],demo=credentials.get("demo",True))
    src="Capital.com "+env_label(credentials)
    cl.login(encrypted=bool(credentials.get("encrypted",False)))
    frames={}
    price_audit=[]
    for c,(p,_) in I.USD_PAIRS.items():
        try:
            h=cl.candles(p,"H1",as_of-pd.Timedelta(days=110),as_of)
            # Never include the in-progress hour, even if macro fetching later crosses an hour boundary.
            frames[p]=h.loc[h.index+pd.Timedelta(hours=1)<=as_of] if len(h) else h
            price_audit.append({"ccy":c,"factor":"H1","status":"RECEIVED" if len(frames[p]) else "MISSING","source":src})
        except Exception as exc:
            price_audit.append({"ccy":c,"factor":"H1","status":"SOURCE_ERROR","source":src,"note":safe_broker_error(exc)})
    macrodata.BLS_KEY=bls_key
    try:
        mb=macrodata.build(pd.Timestamp.now(tz="UTC"),data_dir)
        cur,vc,vchg=mb.currencies,mb.vix_close,mb.vix_5d_change
        price_audit.extend(mb.audit)
    except Exception as exc:
        cur,vc,vchg={},None,None
        price_audit.append({"ccy":"ALL","factor":"Macro build","status":"SOURCE_ERROR","source":"Inherited macro providers","note":type(exc).__name__})
    return pd.Timestamp.now(tz="UTC"),frames,cur,vc,vchg,pd.DataFrame(price_audit)
