"""Official statistical release calendars; no inferred times or consensus."""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import re
from bs4 import BeautifulSoup
from fxdashboard.economic_data import get
NY=ZoneInfo("America/New_York")
BERLIN=ZoneInfo("Europe/Berlin")
BLS="https://www.bls.gov/schedule/news_release/bls.ics"
BEA="https://www.bea.gov/news/schedule"
def event(title,dt,source,digest,now):
    return {"currency":"USD","event":title,"date":dt.date().isoformat(),
            "local_time":dt.strftime("%H:%M")+" America/New_York",
            "release_utc":dt.astimezone(timezone.utc).isoformat(),
            "berlin_time":dt.astimezone(BERLIN).isoformat(),"source":source,
            "retrieved_utc":now.isoformat(),"sha256":digest,"status":"SCHEDULED"}
def relevant(title):
    return bool(re.search(r"\b(?:consumer price index|producer price index|employment situation|job openings and labor turnover|employment cost index|gross domestic product|GDP|personal income and outlays)\b",title,re.I))
def parse_bls(raw,now,days=120):
    from icalendar import Calendar
    result=[]
    cal=Calendar.from_ical(raw)
    for e in cal.walk("VEVENT"):
        title=str(e.get("SUMMARY",""))
        if not relevant(title) or str(e.get("STATUS","")).upper()=="CANCELLED":continue
        dt=e.decoded("DTSTART")
        if not isinstance(dt,datetime) or dt.tzinfo is None:continue
        if not now<=dt<=now+timedelta(days=days):continue
        result.append(event(title,dt.astimezone(NY),BLS,sha256(raw).hexdigest(),now))
    return unique(result)
def parse_bea(raw,now,year,source,days=120):
    soup=BeautifulSoup(raw,"html.parser")
    result=[]
    for tr in soup.select("tr"):
        cells=[c.get_text(" ",strip=True) for c in tr.find_all("td")]
        if len(cells)<2:continue
        m=re.fullmatch(r"([A-Za-z]+ \d{1,2})\s+(\d{1,2}:\d{2}\s*[AP]M)",cells[0],re.I)
        if not m:continue
        title=next((c for c in cells[1:] if relevant(c)),None)
        if not title:continue
        dt=None
        for fmt in ("%B %d %Y %I:%M %p","%b %d %Y %I:%M %p"):
            try:dt=datetime.strptime(m[1]+" "+str(year)+" "+m[2],fmt).replace(tzinfo=NY);break
            except ValueError:pass
        if dt and now<=dt<=now+timedelta(days=days):
            result.append(event(title,dt,source,sha256(raw).hexdigest(),now))
    return unique(result)
def unique(rows):
    return sorted({(r["currency"],r["event"],r["release_utc"]):r for r in rows}.values(),key=lambda r:r["release_utc"])
def parse_bls_list(raw,now,source,days=120):
    soup=BeautifulSoup(raw,"html.parser")
    result=[]
    for tr in soup.select("tr"):
        cells=[c.get_text(" ",strip=True) for c in tr.find_all("td")]
        if len(cells)!=3 or not relevant(cells[2]):continue
        try:dt=datetime.strptime(cells[0]+" "+cells[1],"%A, %B %d, %Y %I:%M %p").replace(tzinfo=NY)
        except ValueError:continue
        if now<=dt<=now+timedelta(days=days):
            result.append(event(cells[2],dt,source,sha256(raw).hexdigest(),now))
    return unique(result)

def bls_fallback(now,days):
    rows=[];audit=[]
    start=now.astimezone(NY)
    for offset in range(6):
        y,m=divmod(start.year*12+start.month-1+offset,12)
        first=datetime(y,m+1,1,tzinfo=NY)
        if first>now+timedelta(days=days):break
        url=f"https://www.bls.gov/schedule/{y}/{m+1:02d}_sched_list.htm"
        try:
            r=parse_bls_list(get(url),now,url,days)
            rows.extend(r)
            audit.append({"source":url,"status":"RECEIVED" if r else "NO_MATCHING_EVENTS","count":len(r)})
        except Exception as exc:audit.append({"source":url,"status":"UNAVAILABLE","note":type(exc).__name__})
    return unique(rows),audit

def collect(now=None,days=120):
    now=now or datetime.now(timezone.utc)
    year=now.astimezone(NY).year
    tasks=[("BLS",BLS,lambda raw:parse_bls(raw,now,days)),
           ("BEA",BEA,lambda raw:parse_bea(raw,now,year,BEA,days))]
    if (now+timedelta(days=days)).year>year:
        url=BEA+"/next-year"
        tasks.append(("BEA next year",url,lambda raw:parse_bea(raw,now,year+1,url,days)))
    def task(item):
        name,url,parse=item
        try:
            rows=parse(get(url))
            if not rows:raise ValueError("No matching upcoming releases")
            return rows,{"publisher":name,"currency":"USD","status":"RECEIVED","count":len(rows),"source":url}
        except Exception as exc:return [],{"publisher":name,"currency":"USD","status":"UNAVAILABLE","count":0,"source":url,"note":type(exc).__name__}
    with ThreadPoolExecutor(max_workers=3) as pool:out=list(pool.map(task,tasks))
    if not out[0][0]:
        fallback,details=bls_fallback(now,days)
        if fallback:out[0]=(fallback,{"publisher":"BLS","currency":"USD","status":"RECEIVED_FALLBACK","count":len(fallback),"source":BLS,"monthly_sources":details})
        else:out[0][1]["monthly_sources"]=details
    from fxdashboard.ons_calendar import collect as ons_collect
    out.append(ons_collect(now,days))
    import os
    from fxdashboard.eurostat_calendar import collect as eurostat_collect
    out.append(eurostat_collect(now, days, url=os.environ.get("FXDASHBOARD_EUROSTAT_ICS_URL")))
    from fxdashboard.abs_calendar import collect as abs_collect
    out.append(abs_collect(now, days))
    from fxdashboard.japan_calendar import collect as japan_collect
    out.append(japan_collect(now, days))
    audit=[a for _,a in out]+[{"currency":c,"status":"NOT_CONNECTED","note":"National statistical calendar not validated"} for c in ("CHF",)]
    return unique([r for rows,_ in out for r in rows]),audit
