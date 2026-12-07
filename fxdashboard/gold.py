"""World Bank Pink Sheet monthly gold context, independent of daily market series."""
from datetime import datetime,timezone
from hashlib import sha256
from io import BytesIO
import re
import zipfile
import math
import pandas as pd
from openpyxl import load_workbook
import requests

def get(url):
    with requests.get(url,timeout=(8,30),stream=True,allow_redirects=False) as r:
        if r.status_code!=200:raise RuntimeError("HTTP "+str(r.status_code))
        data=bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data)>15_000_000:raise ValueError("Workbook download too large")
        return bytes(data)
SOURCE="https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx"
LANDING="https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/world-bank-commodities-price-data-the-pink-sheet"
def parse(raw,now):
    if now.tzinfo is None:raise ValueError("Timezone-aware acquisition required")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist())>30_000_000:raise ValueError("Workbook too large")
    wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
    try:
        if "Monthly Prices" not in wb.sheetnames:raise ValueError("Unexpected workbook sheet")
        sheet=wb["Monthly Prices"]
        header=None;units=None;values={};seen=set()
        for i,row in enumerate(sheet.iter_rows(values_only=True)):
            if i>=10000:raise ValueError("Workbook row limit")
            if header is None:
                matches=[j for j,v in enumerate(row) if str(v).strip().lower()=="gold"]
                if len(matches)==1:
                    header=matches[0]
                    if header==0:raise ValueError("Unexpected gold column")
                continue
            if len(row)<=header:continue
            date=str(row[0]).strip()
            if not re.fullmatch(r"\d{4}M(?:0[1-9]|1[0-2])",date):
                if not values and row[header] is not None:
                    text=re.sub(r"\s+","",str(row[header]).strip().lower()).strip("()")
                    if text in ("$/toz","usd/toz","us$/toz","$/troyounce","us$/troyounce","usd/troyounce","$/troyoz","us$/troyoz","usd/troyoz","$/oz","us$/oz","usd/oz","$/t.oz","$/troyoz.","$/troyounce.","$/troyounce(s)"):units=text
                continue
            p=pd.Period(date.replace("M","-"),freq="M")
            if p.end_time.date()>=now.date():continue
            if p in seen:raise ValueError("Duplicate monthly gold period")
            seen.add(p)
            v=row[header]
            if v is None or str(v).strip() in ("","..",".","-"):continue
            v=float(v)
            if not math.isfinite(v) or v<=0:raise ValueError("Invalid gold price")
            values[p]=v
        if not units:raise ValueError("Gold units not verified")
        if not values:raise ValueError("No completed gold observations")
    finally:wb.close()
    s=pd.Series(values,dtype=float).sort_index().tail(60)
    p=s.index[-1];age=(now.date()-p.end_time.date()).days
    def pct(lag):
        prev=s.get(p-lag)
        return round(float(100*(s.iloc[-1]/prev-1)),4) if prev is not None else None
    return {"series":"GOLD_MONTHLY","frequency":"monthly","units":"USD/troy oz","period":str(p),
            "value":float(s.iloc[-1]),"mom_pct":pct(1),"yoy_pct":pct(12),"age_days":age,
            "status":"STALE" if age>75 else "RECEIVED","source":SOURCE,"publisher":"World Bank Pink Sheet",
            "retrieved_utc":now.isoformat(),"sha256":sha256(raw).hexdigest(),
            "history":[{"period":str(k),"value":float(v)} for k,v in s.items()],
            "notice":"Monthly average, not live XAU/USD or a daily correlation input. Latest retrieved vintage."}
def collect():
    try:return parse(get(SOURCE),datetime.now(timezone.utc))
    except Exception as exc:
        allowed={"Workbook download too large","Workbook too large","Unexpected workbook sheet","Unexpected gold column","Workbook row limit","Duplicate monthly gold period","Invalid gold price","Gold units not verified","No completed gold observations"}
        note=str(exc) if str(exc) in allowed else type(exc).__name__
        return {"series":"GOLD_MONTHLY","status":"UNAVAILABLE","source":SOURCE,"note":note}
def summary(snapshot):
    return {k:v for k,v in snapshot.items() if k!="history"}
