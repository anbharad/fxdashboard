"""Independent official series; never splice unlike indicators into legacy histories."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import pandas as pd

ONS_CPI="https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7g7/mm23/data"
ONS_UNEMP="https://www.ons.gov.uk/employmentandlabourmarket/peoplenotinwork/unemployment/timeseries/mgsx/lms/data"
EU_UNEMP="https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/une_rt_m"
EU_PARAMS={"freq":"M","s_adj":"SA","age":"TOTAL","unit":"PC_ACT","sex":"T","geo":"EA21","lastTimePeriod":60,"format":"JSON","lang":"EN"}
SPECS={
 "GBP_CPI_YOY":("GBP","ONS CPI annual rate","percent YoY",ONS_CPI),
 "GBP_UNEMPLOYMENT_ONS":("GBP","ONS unemployment age 16+, rolling three months, SA","percent, SA",ONS_UNEMP),
 "EUR_UNEMPLOYMENT_EUROSTAT":("EUR","Eurostat EA21 total unemployment, SA","percent, SA",EU_UNEMP),
}
def rows_from_values(code,values,raw,now,source):
    currency,label,units,_=SPECS[code]
    out=[];seen=set()
    for period,value in values:
        p=pd.Period(period,freq="M")
        if p.end_time.date()>=now.date():continue
        if value in (None,"",".","-"):continue
        v=float(value)
        if not math.isfinite(v) or ("UNEMPLOYMENT" in code and not 0<=v<=100):raise ValueError("Invalid official value")
        if str(p) in seen:raise ValueError("Duplicate period")
        seen.add(str(p))
        out.append({"currency":currency,"series":code,"indicator":label,"period":str(p),"units":units,"value":v,"source":source,
                    "retrieved_utc":now.isoformat(),"vintage":"latest retrieved; revisions possible","sha256":sha256(raw).hexdigest()})
    return sorted(out,key=lambda r:r["period"])[-60:]
def parse_ons(code,raw,now):
    j=json.loads(raw)
    expected="D7G7" if code=="GBP_CPI_YOY" else "MGSX"
    if str(j.get("description",{}).get("cdid","")).upper()!=expected:raise ValueError("Unexpected ONS series")
    return rows_from_values(code,[(datetime.strptime(m["date"],"%Y %b"),m["value"]) for m in j["months"]],raw,now,SPECS[code][3])
def parse_eurostat(raw,now):
    j=json.loads(raw)
    expected={"freq":"M","s_adj":"SA","age":"TOTAL","unit":"PC_ACT","sex":"T","geo":"EA21"}
    if set(j["id"])!=set(expected)|{"time"}:raise ValueError("Unexpected Eurostat dimensions")
    for dim,size in zip(j["id"],j["size"]):
        if dim=="time":continue
        if size!=1 or set(j["dimension"][dim]["category"]["index"])!={expected[dim]}:raise ValueError("Unexpected Eurostat selection: "+dim)
    index=j["dimension"]["time"]["category"]["index"]
    if isinstance(index,list):index={v:i for i,v in enumerate(index)}
    values=j["value"]
    def val(i):return values.get(str(i)) if isinstance(values,dict) else values[i]
    return rows_from_values("EUR_UNEMPLOYMENT_EUROSTAT",[(p,val(i)) for p,i in index.items()],raw,now,EU_UNEMP+"?freq=M&s_adj=SA&age=TOTAL&unit=PC_ACT&sex=T&geo=EA21&lastTimePeriod=60")
OECD_BASE="https://sdmx.oecd.org/public/rest/data/OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,1.0/"
OECD_AREAS={"USD":"USA","JPY":"JPN","CHF":"CHE","AUD":"AUS"}
OECD_FILTER={"FREQ":"M","METHODOLOGY":"N","MEASURE":"CPI","UNIT_MEASURE":"PA","EXPENDITURE":"_T","ADJUSTMENT":"N","TRANSFORMATION":"GY"}
for c,area in OECD_AREAS.items():
    SPECS[c+"_OECD_CPI_YOY"]=(c,"OECD national all-items CPI annual rate (COICOP 1999)","percent YoY",OECD_BASE+area+".M.N.CPI.PA._T.N.GY")
OECD_2018_BASE="https://sdmx.oecd.org/public/rest/data/OECD.SDD.TPS,DSD_PRICES_COICOP2018@DF_PRICES_C2018_ALL,1.0/"
for c in ("JPY","CHF"):
    SPECS[c+"_OECD2018_CPI_YOY"]=(c,"OECD national all-items CPI annual rate (COICOP 2018)","percent YoY",OECD_2018_BASE+OECD_AREAS[c]+".M.N.CPI.PA._T.N.GY")
def parse_oecd(code,raw,now):
    import io
    d=pd.read_csv(io.BytesIO(raw),dtype=str)
    c=SPECS[code][0]
    expected={"REF_AREA":OECD_AREAS[c],**OECD_FILTER}
    for k,v in expected.items():
        if k not in d or set(d[k].dropna())!={v}:raise ValueError("Unexpected OECD dimension")
    if "TIME_PERIOD" not in d or "OBS_VALUE" not in d:raise ValueError("Unexpected OECD schema")
    return rows_from_values(code,zip(d.TIME_PERIOD,d.OBS_VALUE.where(d.OBS_VALUE.notna(),None)),raw,now,SPECS[code][3]+"?format=csvfile&lastNObservations=60")
def collect(get):
    result=[];audit=[]
    for code,(_,_,_,url) in SPECS.items():
        try:
            if code=="EUR_UNEMPLOYMENT_EUROSTAT":
                raw=get(url,EU_PARAMS)
                rows=parse_eurostat(raw,datetime.now(timezone.utc))
            elif "_OECD" in code:
                rows=parse_oecd(code,get(url,{"format":"csvfile","lastNObservations":60}),datetime.now(timezone.utc))
            else:rows=parse_ons(code,get(url),datetime.now(timezone.utc))
            if not rows:raise ValueError("Empty series")
            latest=rows[-1]["period"];age=(datetime.now(timezone.utc).date()-pd.Period(latest,freq="M").end_time.date()).days
            audit.append({"series":code,"status":"STALE" if age>75 else "RECEIVED","count":len(rows),"latest_period":latest,"age_days":age,"provider":"OECD" if "_OECD" in code else "Eurostat" if code.startswith("EUR") else "ONS"})
            result.extend(rows)
        except Exception as exc:
            # Fixed parser messages and HTTP status only; never dump response bodies.
            note=str(exc) if isinstance(exc,ValueError) and (str(exc).startswith("Unexpected Eurostat selection: ") and str(exc).split(": ")[-1] in EU_PARAMS or str(exc) in {"Unexpected Eurostat dimensions","Unexpected Eurostat selection","Unexpected ONS series","Empty series","Duplicate period","Invalid official value"}) else str(exc) if isinstance(exc,RuntimeError) and str(exc).startswith("HTTP ") and str(exc)[5:].isdigit() else type(exc).__name__
            audit.append({"series":code,"status":"UNAVAILABLE","note":note})
    return result,audit
