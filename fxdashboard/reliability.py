"""Preferred observational series; never replace frozen model inputs."""
from datetime import datetime
import pandas as pd
CURRENCIES=("USD","EUR","GBP","JPY","CHF","AUD")
INFLATION={
"USD":("US_CPI","USD_OECD_CPI_YOY"),
"EUR":("EUR_CPI",),
"GBP":("GBP_CPI_YOY","GBP_CPI"),
"JPY":("JPY_OECD2018_CPI_YOY","JPY_OECD_CPI_YOY","JPY_CPI"),
"CHF":("CHF_OECD2018_CPI_YOY","CHF_OECD_CPI_YOY","CHF_CPI"),
"AUD":("AUD_OECD_CPI_YOY","AUD_CPI")}
UNEMPLOYMENT={c:(c+"_UNEMPLOYMENT",) for c in CURRENCIES}
UNEMPLOYMENT.update(USD=("US_UNEMPLOYMENT",),EUR=("EUR_UNEMPLOYMENT_EUROSTAT","EUR_UNEMPLOYMENT"),GBP=("GBP_UNEMPLOYMENT_ONS","GBP_UNEMPLOYMENT"))
def preferred(rows,as_of):
    from fxdashboard.economic_data import growth_rates
    latest={}
    for r in rows:
        k=r["series"]
        if k not in latest or r["period"]>latest[k]["period"]:latest[k]=r
    growth={r["series"]:r for r in growth_rates(rows,as_of)}
    result=[]
    for c in CURRENCIES:
        for indicator,codes in (
            ("inflation",INFLATION[c]),("unemployment",UNEMPLOYMENT[c]),
            ("real_gdp",("US_REAL_GDP" if c=="USD" else c+"_REAL_GDP",)),
            ("10y_yield",(c+"_10Y_MONTHLY",))):
            candidates=[]
            for priority,code in enumerate(codes):
                r=latest.get(code)
                if not r:continue
                freq="Q" if "Q" in r["period"] else "M"
                p=pd.Period(r["period"],freq=freq)
                age=(as_of.date()-p.end_time.date()).days
                if age<0:continue
                value=growth.get(code,{}).get("yoy_pct") if indicator in ("inflation","real_gdp") else r["value"]
                if value is None:continue
                fresh=age<=(180 if freq=="Q" else 75)
                candidates.append((not fresh,age,priority,r,value))
            if not candidates:
                result.append({"currency":c,"indicator":indicator,"status":"UNAVAILABLE","value":None})
                continue
            stale,age,priority,r,value=min(candidates,key=lambda x:x[:3])
            result.append({"currency":c,"indicator":indicator,"status":"STALE" if stale else "RECEIVED_FALLBACK" if priority else "RECEIVED",
                           "value":value,"units":"percent YoY" if indicator in ("inflation","real_gdp") else r["units"],
                           "series":r["series"],"definition":r["indicator"],"period":r["period"],"age_days":age,
                           "source":r["source"],"sha256":r["sha256"]})
    return result
