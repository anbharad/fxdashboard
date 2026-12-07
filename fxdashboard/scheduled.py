"""Independent, observation-only report collector. Actual acquisition time is never backdated."""
from datetime import datetime,time,timedelta,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import holidays
from fxdashboard import __version__, report as R, economic_data as E, economic_calendar as C
from fxdashboard import news as N, intermarket as M, central_bank as CB, cb_nlp as NLP
from fxdashboard.public_market import public_snapshot
from fxdashboard.archive import records
from fxdashboard.storage import canonical
from fxdashboard import supervisor as SUP, reliability as Q
from dataclasses import asdict

BERLIN=ZoneInfo("Europe/Berlin")
NY=ZoneInfo("America/New_York")
WEIGHTS={"CB":.10,"2Y":.15,"INF":.10,"GRO":.15,"PRICE":.35,"RSK":.05,"POS":.10}
# Allow 60-minute late starts, never label late observations as available at target time.
WINDOW=timedelta(minutes=60)

def slots(now):
    if now.tzinfo is None:raise ValueError("Timezone-aware time required")
    result=[]
    for label,tz,h in (("eu_morning",BERLIN,7),("us_premarket",NY,9)):
        local=now.astimezone(tz);day=local.date()
        if day.weekday()>=5:continue
        if label=="us_premarket" and day in holidays.financial_holidays("NYSE",years=day.year):continue
        target=datetime.combine(day,time(h),tzinfo=tz)
        if target<=local<target+WINDOW:
            # US report must begin before the regular open.
            if label=="us_premarket" and local>=datetime.combine(day,time(9,30),tzinfo=tz):continue
            result.append({"id":f"{day.isoformat()}:{label}","slot":label,"target_utc":target.astimezone(timezone.utc).isoformat(),"local_date":day.isoformat()})
    return result

def safe(fn):
    try:return fn(),None
    except Exception as exc:return None,type(exc).__name__

def collect(data_dir,slot,bls_key=None):
    started=datetime.now(timezone.utc)
    errors={}
    def cb_collect():
        rows=[]
        baseline=CB.manual_rows(data_dir/"cb_decisions.csv")
        for c in CB.BANKS:
            try:
                doc=CB.collect(c,baseline.get(c))
                proposal=NLP.analyse(doc)
                rows.append({"currency":c,"date":str(doc.date),"url":doc.url,"sha256":doc.sha256,
                             "proposal":proposal,"status":"UNREVIEWED"})
            except Exception as exc:rows.append({"currency":c,"status":"UNAVAILABLE","note":type(exc).__name__})
        return rows
    tasks={"currency":lambda:public_snapshot(data_dir,bls_key),"economics":E.collect,
           "calendar":C.collect,"news":N.collect,"intermarket":M.collect,"central_bank":cb_collect}
    result,errors,execution=SUP.execute(tasks,workers=2)
    payload={"application_version":__version__,"report_id":slot["id"],"slot":slot,
             "started_utc":started.isoformat(),"errors":errors,"notice":R.NOTICE,
             "scope":"Public daily reference data; no broker intraday prices, analyst consensus, or automated CB approval."}
    if "currency" in result:
        now,levels,cur,vc,vchg,audit=result["currency"]
        price=R.observed_strength(levels)
        scores=R.score_context(cur,vc,vchg,price,WEIGHTS,omit_growth=False)
        pairs=R.rank_pairs(scores.Combined)
        payload["currency"]={"snapshot_utc":now.isoformat(),"price_date":str(levels.index[-1].date()) if len(levels) else None,
                            "scores":records(scores.rename_axis("currency").reset_index()),"pairs":records(pairs),
                            "audit":records(audit.reindex(columns=["ccy","factor","status","value","obs","source","fetched","sha256"])),
                            "effective_weights":scores.attrs["effective_weights"]}
    for k in ("economics","calendar","news"):
        if k in result:
            rows,audit=result[k]
            if k=="economics":
                payload["preferred_economic_observations"]=Q.preferred(rows,datetime.now(timezone.utc))
                payload["macro_growth_rates"]=E.growth_rates(rows,datetime.now(timezone.utc))
                payload["monthly_yield_differentials"]=E.yield_differentials(rows,datetime.now(timezone.utc))
                # latest per series, not entire revised historical series.
                rows=list({r["series"]:r for r in sorted(rows,key=lambda x:x["period"])}.values())
            if k=="news":rows=rows[:20]
            payload[k]={"rows":rows,"audit":audit}
    if "intermarket" in result:
        series,fx,audit=result["intermarket"]
        payload["intermarket"]={"context":M.context(series),"correlations":M.correlations(series,fx,audit),"audit":audit}
    if "central_bank" in result:payload["central_bank"]=result["central_bank"]
    payload["completed_utc"]=datetime.now(timezone.utc).isoformat()
    # JSON serialization is also a validation gate; NaN must never enter durable payload.
    return SUP.finalize(payload,execution)

def compare(morning,current):
    """Same model and public-mode score comparison; missing scores remain missing."""
    if not morning or morning.get("slot",{}).get("slot")!="eu_morning":return []
    if morning["slot"]["local_date"]!=current["slot"]["local_date"]:return []
    if morning.get("application_version")!=current.get("application_version"):return []
    a=morning.get("currency",{});b=current.get("currency",{})
    if a.get("effective_weights")!=b.get("effective_weights"):return []
    old={r["currency"]:r.get("Combined") for r in a.get("scores",[])}
    return [{"currency":r["currency"],"morning":old.get(r["currency"]),"current":r.get("Combined"),
             "change":r["Combined"]-old[r["currency"]] if r.get("Combined") is not None and old.get(r["currency"]) is not None else None}
            for r in b.get("scores",[])]

def timing_status(slot,completed):
    done=datetime.fromisoformat(completed)
    if done.tzinfo is None:raise ValueError("Timezone-aware completion required")
    target=datetime.fromisoformat(slot["target_utc"])
    deadline=target+timedelta(minutes=30 if slot["slot"]=="us_premarket" else 60)
    if done<target:raise ValueError("Completion before target")
    return "ON_TIME" if done<deadline else "LATE"

def expected_slots(now,days=7):
    if now.tzinfo is None or not 1<=days<=31:raise ValueError("Invalid health window")
    out=[]
    for label,tz,h in (("eu_morning",BERLIN,7),("us_premarket",NY,9)):
        day=now.astimezone(tz).date()
        for i in range(days):
            d=day-timedelta(days=i)
            if d.weekday()>=5 or (label=="us_premarket" and d in holidays.financial_holidays("NYSE",years=d.year)):continue
            t=datetime.combine(d,time(h),tzinfo=tz)
            if t<=now:out.append({"id":f"{d.isoformat()}:{label}","slot":label,"local_date":d.isoformat(),"target_utc":t.astimezone(timezone.utc).isoformat()})
    return sorted(out,key=lambda r:r["target_utc"],reverse=True)

def report_usable(p):
    """Minimum core observation gate; degraded macro factors remain explicit."""
    from fxsignal.intelligence import CCY
    c=p.get("currency",{})
    rows=c.get("scores",[])
    return bool(c.get("price_date") and len(rows)==len(CCY) and
                {r.get("currency") for r in rows}==set(CCY))
