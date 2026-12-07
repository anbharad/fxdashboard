"""Keyless daily intermarket observations, with explicit provenance and gap-aware returns.

Descriptive only. No causal inference, forecast, orders, or frozen scoring changes.
"""
from __future__ import annotations
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import numpy as np
import pandas as pd
from fxdashboard.economic_data import get, FRED_URL
from fxdashboard.public_market import fetch_ecb, CCY

# FRED distributes these original publishers' series. Observe redistribution conditions.
SERIES={
    "WTI":("DCOILWTICO","EIA WTI spot crude","USD/barrel","log_return"),
    "BRENT":("DCOILBRENTEU","EIA Brent spot crude","USD/barrel","log_return"),
    "SP500":("SP500","S&P 500 index (price only)","index points","log_return"),
    "VIX":("VIXCLS","CBOE VIX close","index points","log_return"),
    "US2Y":("DGS2","US Treasury 2-year constant maturity","percent","yield_change_bp"),
    "US10Y":("DGS10","US Treasury 10-year constant maturity","percent","yield_change_bp"),
}
# Gold not silently substituted with a futures contract or ETF. Source pending.
LOOKBACK_DAYS=180
MAX_AGE_DAYS=7
MIN_PAIRS=20
VERSION="intermarket-observation-v1"

def parse(raw,code,as_of):
    """Parse only the expected series; preserve missing observation dates, never fill."""
    now=pd.Timestamp(as_of)
    if now.tzinfo is None:raise ValueError("Timezone-aware acquisition timestamp required")
    sid,label,units,method=SERIES[code]
    d=pd.read_csv(BytesIO(raw))
    date_col=next((x for x in ("observation_date","DATE") if x in d),None)
    if not date_col or sid not in d:raise ValueError("Unexpected series schema")
    idx=pd.to_datetime(d[date_col],format="%Y-%m-%d",errors="raise")
    if idx.duplicated().any():raise ValueError("Duplicate observation date")
    s=pd.Series(pd.to_numeric(d[sid].replace(".",np.nan),errors="raise").to_numpy(),index=pd.DatetimeIndex(idx),name=code).sort_index()
    today=now.tz_convert("Europe/Berlin").tz_localize(None).normalize()
    s=s.loc[(s.index<=today)&(s.index>=today-pd.Timedelta(days=LOOKBACK_DAYS))].dropna()
    if not len(s) or not np.isfinite(s).all():raise ValueError("Missing or invalid observations")
    # Negative oil prices can be genuine; do not make a log return through a nonpositive value.
    if code not in ("WTI","BRENT") and method=="log_return" and (s<=0).any():
        raise ValueError("Nonpositive index observation")
    if method=="yield_change_bp" and ((s< -5)|(s>30)).any():raise ValueError("Yield outside validation bounds")
    age=(today-s.index[-1]).days
    return s,{"series":code,"label":label,"units":units,"method":method,
              "status":"STALE" if age>MAX_AGE_DAYS else "RECEIVED",
              "latest_date":str(s.index[-1].date()),"age_calendar_days":age,
              "count":len(s),"source":FRED_URL+"?id="+sid,
              "retrieved_utc":now.isoformat(),"sha256":sha256(raw).hexdigest()}

def collect():
    def task(code):
        try:
            raw=get(FRED_URL,{"id":SERIES[code][0]})
            return code,*parse(raw,code,datetime.now(timezone.utc))
        except Exception as exc:
            return code,None,{"series":code,"status":"UNAVAILABLE","source":FRED_URL+"?id="+SERIES[code][0],"note":type(exc).__name__}
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(task,SERIES))
    series={c:s for c,s,_ in results if s is not None}
    audit=[a for _,_,a in results]
    audit.append({"series":"GOLD","status":"NOT_CONNECTED","note":"Daily spot gold not connected; separate World Bank monthly benchmark in manual workspace."})
    try:
        fx,meta=fetch_ecb()
        audit.append({"series":"FX","status":"RECEIVED","latest_date":str(fx.index[-1].date()),**meta})
    except Exception as exc:
        fx=pd.DataFrame(columns=CCY,dtype=float)
        audit.append({"series":"FX","status":"UNAVAILABLE","note":type(exc).__name__})
    return series,fx,audit

def changes(s,method):
    """Native series changes; no forward fill, no nonpositive log return."""
    s=s.sort_index().astype(float)
    if method=="yield_change_bp":return s.diff()*100
    if method=="log_return":return np.log(s.where(s>0)).diff()*100
    raise ValueError("Unknown transformation")

def aligned_correlation(asset,fx_level,method,window=60,min_pairs=MIN_PAIRS):
    """Correlation over identical observation endpoints, not independently aligned returns.

    Dates label observations, not equal intraday fixings. Restrict to adjacent common
    dates at most four calendar days apart (ordinary weekends), no interpolation.
    """
    if not 2<=min_pairs<=window<=180:raise ValueError("Invalid sample window")
    if asset.index.duplicated().any() or fx_level.index.duplicated().any():raise ValueError("Duplicate date")
    common=pd.concat([asset.rename("asset"),fx_level.rename("fx")],axis=1,join="inner").dropna().sort_index()
    if len(common)<2:return {"correlation":None,"n":0,"start":None,"end":None}
    a=changes(common.asset,method)
    f=common.fx.diff()*100
    pair=pd.concat([a.rename("asset"),f.rename("fx")],axis=1)
    pair=pair.loc[common.index.to_series().diff().dt.days.le(4)].replace([np.inf,-np.inf],np.nan).dropna().tail(window)
    n=len(pair)
    corr=float(pair.asset.corr(pair.fx)) if n>=min_pairs and pair.asset.std()>1e-10 and pair.fx.std()>1e-10 else None
    if corr is not None and not np.isfinite(corr):corr=None
    return {"correlation":corr,"n":n,"start":str(pair.index[0].date()) if n else None,"end":str(pair.index[-1].date()) if n else None}

def context(series):
    rows=[]
    for code,s in series.items():
        method=SERIES[code][3]
        delta=changes(s,method)
        rows.append({"series":code,"label":SERIES[code][1],"units":SERIES[code][2],
                     "latest_date":str(s.index[-1].date()),"level":float(s.iloc[-1]),
                     "last_observation_change":float(delta.iloc[-1]) if pd.notna(delta.iloc[-1]) else None,
                     "change_unit":"bp" if method=="yield_change_bp" else "log %"})
    if "US2Y" in series and "US10Y" in series:
        pair=pd.concat([series["US2Y"],series["US10Y"]],axis=1,join="inner").dropna()
        if len(pair):
            spread=(pair.US10Y-pair.US2Y)*100
            rows.append({"series":"US_CURVE_10Y2Y","label":"US Treasury 10Y minus 2Y","units":"bp",
                         "latest_date":str(spread.index[-1].date()),"level":float(spread.iloc[-1]),
                         "last_observation_change":float(spread.diff().iloc[-1]) if len(spread)>1 else None,"change_unit":"bp"})
    return rows

def correlations(series,fx,audit,window=60):
    # Stale and unavailable series are excluded from cross-asset correlations.
    usable={a["series"] for a in audit if a.get("status")=="RECEIVED"}
    if fx.empty or "FX" not in usable:return []
    rows=[]
    # USD is the numeraire; use relative-to-six-currency-basket log levels
    # to avoid a constant-zero USD series.
    relative=fx.sub(fx.mean(axis=1),axis=0)
    for code,s in series.items():
        if code not in usable:continue
        for c in CCY:
            if c in relative:
                rows.append({"asset":code,"currency":c,**aligned_correlation(s,relative[c],SERIES[code][3],window=window)})
    return rows
