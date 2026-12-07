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
            if str(row["value"]).strip() in ("-","—","N/A",".",""):continue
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

# Explicit same-series fallback for BLS; international series are OECD harmonized
# unemployment rates and national/area real GDP volume indices as distributed by FRED.
# Use metadata-defined units; never infer or mix incompatible scales.
FRED_SERIES={
"US_PAYROLLS":("USD","PAYEMS","Employment, total nonfarm","thousands, SA","M"),
"US_UNEMPLOYMENT":("USD","UNRATE","Unemployment rate","percent, SA","M"),
"US_CPI":("USD","CPIAUCNSA","CPI-U all items","index 1982–84=100, NSA","M"),
"EUR_UNEMPLOYMENT":("EUR","LRHUTTTTEZM156S","Harmonized unemployment rate (OECD)","percent, SA","M"),
"GBP_UNEMPLOYMENT":("GBP","LRHUTTTTGBM156S","Harmonized unemployment rate (OECD)","percent, SA","M"),
"JPY_UNEMPLOYMENT":("JPY","LRHUTTTTJPM156S","Harmonized unemployment rate (OECD)","percent, SA","M"),
"CHF_UNEMPLOYMENT":("CHF","LRHUTTTTCHQ156S","Harmonized unemployment rate (OECD; quarterly)","percent, SA","Q"),
"AUD_UNEMPLOYMENT":("AUD","LRHUTTTTAUM156S","Harmonized unemployment rate (OECD)","percent, SA","M"),
}
# Monthly OECD benchmark yields; not substitutes for daily two-year scoring factors.
YIELD_COUNTRIES={"USD":("US","United States"),"EUR":("DE","Germany (EUR benchmark only)"),
                 "GBP":("GB","United Kingdom"),"JPY":("JP","Japan"),"CHF":("CH","Switzerland"),"AUD":("AU","Australia")}
for currency,(country,label) in YIELD_COUNTRIES.items():
    FRED_SERIES[currency+"_10Y_MONTHLY"]=(currency,"IRLTLT01"+country+"M156N",
        label+" OECD 10-year government benchmark yield","percent, NSA","M")

# Real GDP levels (seasonally adjusted) and national consumer price indices.
# Source-defined level units differ across countries; compare growth, never levels.
FRED_SERIES.update({
 "EUR_REAL_GDP":("EUR","CLVMNACSCAB1GQEA","Eurostat real GDP, changing euro-area composition","millions chained 2010 EUR, SA","Q"),
 "GBP_REAL_GDP":("GBP","NGDPRSAXDCGBQ","IMF real GDP","source-defined domestic currency, SA","Q"),
 "JPY_REAL_GDP":("JPY","JPNRGDPEXP","Cabinet Office real GDP","billions chained 2015 JPY, SA","Q"),
 "CHF_REAL_GDP":("CHF","CLVMNACSAB1GQCH","Eurostat real GDP","millions chained 2010 national currency, SA","Q"),
 "AUD_REAL_GDP":("AUD","NGDPRSAXDCAUQ","IMF real GDP","source-defined domestic currency, SA","Q"),
 "EUR_CPI":("EUR","CP0000EZCCM086NEST","Eurostat HICP, changing euro-area composition","source-defined index, NSA","M"),
 "GBP_CPI":("GBP","GBRCPALTT01IXNBM","OECD all-items CPI","source-defined index, NSA","M"),
 "JPY_CPI":("JPY","JPNCPALTT01IXNBM","OECD all-items CPI","source-defined index, NSA","M"),
 "CHF_CPI":("CHF","CHECPALTT01IXNBM","OECD all-items CPI","source-defined index, NSA","M"),
 "AUD_CPI":("AUD","AUSCPALTT01IXNBQ","OECD all-items CPI (quarterly)","source-defined index, NSA","Q"),
})

def growth_rates(rows,as_of):
    """Exact calendar-period comparisons, without filling gaps or mixing index bases."""
    groups={}
    for r in rows:
        if r["series"].endswith(("_REAL_GDP","_CPI","_CPI_YOY")):
            groups.setdefault(r["series"],{})[r["period"]]=r
    result=[]
    for code,group in sorted(groups.items()):
        latest=max(group);x=group[latest]
        freq="Q" if "Q" in latest else "M"
        period=pd.Period(latest,freq=freq)
        age=(as_of.date()-period.end_time.date()).days
        def change(lag):
            prior=group.get(str(period-lag))
            if not prior or prior["value"]<=0 or x["value"]<=0 or prior["units"]!=x["units"]:return None
            return round(100*(x["value"]/prior["value"]-1),4)
        result.append({"currency":x["currency"],"series":code,"period":latest,
            "frequency":freq,"yoy_pct":x["value"] if code.endswith("_CPI_YOY") else change(4 if freq=="Q" else 12),
            "qoq_pct":change(1) if freq=="Q" and code.endswith("_REAL_GDP") else None,
            "status":"STALE" if age>(180 if freq=="Q" else 75) else "PARTIAL" if not code.endswith("_CPI_YOY") and change(4 if freq=="Q" else 12) is None else "RECEIVED",
            "age_days":age,"source":x["source"],"sha256":x["sha256"]})
    return result

def parse_fred(raw,as_of,code):
    import io
    ccy,sid,label,units,freq=FRED_SERIES[code]
    d=pd.read_csv(io.BytesIO(raw))
    date_col=next((x for x in ("observation_date","DATE") if x in d),None)
    if not date_col or sid not in d:raise ValueError("Unexpected FRED series schema")
    d=d.sort_values(date_col).tail(60)
    rows=[];seen=set()
    for _,r in d.iterrows():
        p=pd.Period(pd.Timestamp(r[date_col]),freq=freq)
        if p.end_time.date()>=as_of.date() or pd.isna(r[sid]) or str(r[sid])==".":continue
        v=float(r[sid])
        if not np.isfinite(v) or (v<0 and not code.endswith("_10Y_MONTHLY")) or (code.endswith("_10Y_MONTHLY") and not -5<=v<=30) or (code.endswith(("_REAL_GDP","_CPI")) and v<=0) or ("UNEMPLOYMENT" in code and v>100) or str(p) in seen:raise ValueError("Invalid FRED observation")
        seen.add(str(p))
        rows.append({"currency":ccy,"series":code,"indicator":label,"period":str(p),"units":units,
                     "value":v,"source":FRED_URL+"?id="+sid,"retrieved_utc":as_of.isoformat(),
                     "vintage":"latest retrieved; revisions possible","sha256":sha256(raw).hexdigest()})
    return rows

def yield_differentials(rows,as_of):
    """Match monthly periods exactly; no extrapolation or mixing daily yields."""
    from itertools import combinations
    grouped={}
    for r in rows:
        if r["series"].endswith("_10Y_MONTHLY"):
            grouped.setdefault(r["currency"],{})[r["period"]]=r
    result=[]
    for a,b in combinations(YIELD_COUNTRIES,2):
        aa,bb=grouped.get(a,{}),grouped.get(b,{})
        common=sorted(set(aa)&set(bb))
        if not common:continue
        period=common[-1];x,y=aa[period],bb[period]
        age=(as_of.date()-pd.Period(period,freq="M").end_time.date()).days
        result.append({"pair":a+"/"+b,"period":period,"spread_bp":round((x["value"]-y["value"])*100,4),
            "base_benchmark":x["indicator"],"quote_benchmark":y["indicator"],
            "status":"STALE" if age>75 else "RECEIVED","age_days":age,
            "sources":[x["source"],y["source"]],"source_hashes":[x["sha256"],y["sha256"]]})
    return result

def collect(*,include_official=True):
    def task(code):
        errors=[];partial=[]
        if code in SERIES:
            sid,_,_=SERIES[code]
            try:
                raw=get(BLS_URL+sid)
                rows=parse_bls(raw,datetime.now(timezone.utc))
                if not rows or any(r["series"]!=code for r in rows):raise ValueError("Missing or unexpected series")
                if code=="US_CPI" and growth_rates(rows,datetime.now(timezone.utc))[0]["yoy_pct"] is None:
                    partial=rows
                    raise ValueError("Missing exact year-ago CPI index")
                return rows,{"series":code,"status":"RECEIVED","count":len(rows),"provider":"BLS"}
            except Exception as exc:errors.append("BLS: "+type(exc).__name__)
        try:
            if code=="US_REAL_GDP":
                raw=get(FRED_URL,{"id":GDP_ID});rows=parse_gdp(raw,datetime.now(timezone.utc))
            else:
                raw=get(FRED_URL,{"id":FRED_SERIES[code][1]});rows=parse_fred(raw,datetime.now(timezone.utc),code)
            if not rows:raise ValueError("Empty series")
            if partial and max(r["period"] for r in rows)<max(r["period"] for r in partial):raise ValueError("Fallback older than primary")
            latest=max(r["period"] for r in rows)
            freq="Q" if "Q" in latest else "M"
            age=(datetime.now(timezone.utc).date()-pd.Period(latest,freq=freq).end_time.date()).days
            status="STALE" if age>(180 if freq=="Q" else 75) else "RECEIVED_FALLBACK" if errors else "RECEIVED"
            return rows,{"series":code,"status":status,"count":len(rows),"provider":"FRED","latest_period":latest,"age_days":age,"note":"; ".join(errors)}
        except Exception as exc:
            errors.append("FRED: "+type(exc).__name__)
            if partial:
                latest=max(r["period"] for r in partial)
                age=(datetime.now(timezone.utc).date()-pd.Period(latest,freq="M").end_time.date()).days
                return partial,{"series":code,"status":"STALE" if age>75 else "PARTIAL","count":len(partial),"provider":"BLS","latest_period":latest,"age_days":age,"note":"CPI index retained; exact year-ago value unavailable; "+"; ".join(errors)}
            return [],{"series":code,"status":"UNAVAILABLE","note":"; ".join(errors)}
    with ThreadPoolExecutor(max_workers=3) as pool:result=list(pool.map(task,[*FRED_SERIES,"US_REAL_GDP"]))
    rows=[r for rr,_ in result for r in rr];audit=[a for _,a in result]
    if include_official:
        from fxdashboard import official_economics as O
        extra,checks=O.collect(get);rows.extend(extra);audit.extend(checks)
    return sorted(rows,key=lambda r:(r["series"],r["period"])),audit
