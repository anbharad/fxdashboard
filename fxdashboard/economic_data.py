"""Keyless official US macro series. Latest published vintage, not point-in-time release data."""
from __future__ import annotations
from datetime import datetime, timezone
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import requests
import pandas as pd
import numpy as np

# BLS public v1 API, limited requests; quarterly GDP via official BEA series distributed by FRED.
BLS_URL="https://api.bls.gov/publicAPI/v1/timeseries/data/"
FRED_URL="https://fred.stlouisfed.org/graph/fredgraph.csv"
SERIES={
    "US_PAYROLLS":("CES0000000001","Employment, total nonfarm","thousands, SA"),
    "US_UNEMPLOYMENT":("LNS14000000","Unemployment rate","percent, SA"),
    "US_CPI":("CUUR0000SA0","CPI-U all items","index, NSA"),
}
GDP_ID="GDPC1"
MAX_BYTES=2_000_000

def get(url,params=None):
    with requests.get(url,params=params,timeout=(8,25),stream=True,allow_redirects=False) as r:
        if r.status_code!=200:raise RuntimeError("HTTP "+str(r.status_code))
        b=bytearray()
        for chunk in r.iter_content(65536):
            b.extend(chunk)
            if len(b)>MAX_BYTES:raise ValueError("Response too large")
        return bytes(b)

def parse_bls(raw,as_of):
    import json
    j=json.loads(raw)
    if j.get("status")!="REQUEST_SUCCEEDED":raise ValueError("BLS response status")
    result=[]
    lookup={v[0]:(k,*v[1:]) for k,v in SERIES.items()}
    for series in j["Results"]["series"]:
        sid=series["seriesID"]
        if sid not in lookup:raise ValueError("Unexpected BLS series")
        code,label,units=lookup[sid]
        seen=set()
        for row in series["data"]:
            p=row["period"]
            if not (len(p)==3 and p.startswith("M") and p[1:].isdigit() and 1<=int(p[1:])<=12):continue
            period=pd.Period(row["year"]+"-"+p[1:],freq="M")
            if period.end_time.date()>=as_of.date():continue
            value=float(row["value"])
            if not np.isfinite(value) or value<0:raise ValueError("Invalid BLS value")
            if str(period) in seen:raise ValueError("Duplicate BLS period")
            seen.add(str(period))
            result.append({"currency":"USD","series":code,"indicator":label,"period":str(period),"units":units,
                "value":value,"source":BLS_URL+sid,"retrieved_utc":as_of.isoformat(),
                "vintage":"latest retrieved; revisions possible","sha256":sha256(raw).hexdigest()})
    return result

def parse_gdp(raw,as_of):
    import io
    d=pd.read_csv(io.BytesIO(raw))
    date_col=next((x for x in ("observation_date","DATE") if x in d),None)
    if not date_col or GDP_ID not in d:raise ValueError("GDP schema changed")
    result=[];seen=set()
    for _,r in d.tail(16).iterrows():
        p=pd.Period(pd.Timestamp(r[date_col]),freq="Q")
        if p.end_time.date()>=as_of.date() or pd.isna(r[GDP_ID]) or str(r[GDP_ID])==".":continue
        v=float(r[GDP_ID])
        if not np.isfinite(v) or v<=0 or str(p) in seen:raise ValueError("Invalid GDP series")
        seen.add(str(p))
        result.append({"currency":"USD","series":"US_REAL_GDP","indicator":"Real GDP (BEA via FRED)","period":str(p),
            "units":"billions chained 2017 USD, SAAR","value":v,"source":FRED_URL+"?id="+GDP_ID,
            "retrieved_utc":as_of.isoformat(),"vintage":"latest retrieved; revisions possible","sha256":sha256(raw).hexdigest()})
    return result

def collect():
    def task(code):
        try:
            if code=="BLS":
                rows=[]
                # v1 single-series endpoints; keep each source failure isolated.
                audit=[]
                for name,(sid,_,_) in SERIES.items():
                    try:
                        raw=get(BLS_URL+sid)
                        parsed=parse_bls(raw,datetime.now(timezone.utc))
                        if not parsed or any(r["series"]!=name for r in parsed):raise ValueError("Missing or unexpected series")
                        rows.extend(parsed);audit.append({"series":name,"status":"RECEIVED","count":len(parsed)})
                    except Exception as e:audit.append({"series":name,"status":"UNAVAILABLE","note":type(e).__name__})
                return rows,audit
            raw=get(FRED_URL,{"id":GDP_ID})
            rows=parse_gdp(raw,datetime.now(timezone.utc))
            if not rows:raise ValueError("Empty GDP series")
            return rows,[{"series":"US_REAL_GDP","status":"RECEIVED","count":len(rows)}]
        except Exception as e:return [],[{"series":code,"status":"UNAVAILABLE","note":type(e).__name__}]
    with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(task,("BLS","GDP")))
    return sorted([r for rows,_ in result for r in rows],key=lambda r:(r["series"],r["period"])),[a for _,audit in result for a in audit]
