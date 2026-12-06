"""Official policy calendars, meeting dates only; no inferred release times."""
from datetime import date,datetime,timedelta
from concurrent.futures import ThreadPoolExecutor
import re
from bs4 import BeautifulSoup
from fxdashboard import central_bank as C
SOURCES={
"USD":"https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
"EUR":"https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html",
"GBP":"https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates",
"JPY":"https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm",
"CHF":"https://www.snb.ch/en/services-events/digital-services/event-schedule",
"AUD":"https://www.rba.gov.au/schedules-events/board-meeting-schedules.html"}
MONTH={x[:3].lower():i+1 for i,x in enumerate(C.MONTHS)}
MP="|".join(C.MONTHS+[x[:3] for x in C.MONTHS]+["Sept"])
def day(y,m,d):
    try:return date(int(y),MONTH[m[:3].lower()],int(d))
    except (ValueError,KeyError):return None
def dates_in(text,y):
    pat=rf"\b(?:(\d{{1,2}})\s*(?:[-–]\s*(\d{{1,2}}))?\s+({MP})\.?|({MP})\.?\s+(\d{{1,2}})(?:\s*[-–]\s*(\d{{1,2}}))?)\b"
    return [d for m in re.finditer(pat,text,re.I) if (d:=day(y,m[3] or m[4],m[2] or m[1] or m[6] or m[5]))]
def year_of(node):
    prev=node.find_previous(["h1","h2","h3","h4"])
    for s in [node.get_text(" ",strip=True)[:150],prev.get_text(" ",strip=True) if prev else ""]:
        m=re.search(r"\b(20\d{2})\b",s)
        if m:return int(m[1])
    return None
def parse(ccy,body):
    soup=BeautifulSoup(body,"html.parser")
    rows={}
    def add(d,kind,time="Not specified"):
        if d:rows[d.isoformat()]={"currency":ccy,"date":d.isoformat(),"event":kind,"local_time":time,"source":SOURCES[ccy]}
    if ccy=="USD":
        for panel in soup.select(".panel"):
            heading=panel.select_one(".panel-heading")
            if not heading:continue
            y=re.search(r"(20\d{2})\s+FOMC Meetings",heading.get_text(" ",strip=True))
            if not y:continue
            for row in panel.select(".fomc-meeting"):
                m=row.select_one(".fomc-meeting__month");d=row.select_one(".fomc-meeting__date")
                if not m or not d:continue
                ns=re.match(r"(\d{1,2})(?:\s*[-–]\s*(\d{1,2}))?",d.get_text(" ",strip=True))
                if ns:add(day(y[1],m.get_text(" ",strip=True).split("/")[-1],ns[2] or ns[1]),"FOMC meeting (last day)")
    elif ccy=="EUR":
        txt=C.norm(soup.get_text(" ",strip=True))
        for m in re.finditer(r"(\d{2}/\d{2}/20\d{2})\s+Governing Council of the ECB: monetary policy meeting[^0-9]{0,100}\(Day 2\)",txt,re.I):
            add(datetime.strptime(m[1],"%d/%m/%Y").date(),"ECB policy meeting / press conference")
    elif ccy=="GBP":
        for tr in soup.select("tr"):
            cells=tr.find_all("td")
            if not cells or "mpc summary" not in tr.get_text(" ",strip=True).lower():continue
            y=year_of(tr.find_parent("table") or tr)
            for a in tr.select("a[href]"):
                m=re.search(r"/monetary-policy-summary-and-minutes/(20\d{2})/",a["href"])
                if m:y=int(m[1]);break
            if y:
                ds=dates_in(cells[0].get_text(" ",strip=True),y)
                if ds:add(ds[-1],"BoE MPC summary / minutes release")
    elif ccy=="JPY":
        for table in soup.select("table"):
            cap=table.find("caption")
            if not cap:continue
            m=re.search(r"\b(20\d{2})\b",cap.get_text(" ",strip=True))
            if not m:continue
            for tr in table.select("tr"):
                cells=tr.find_all("td")
                if not cells:continue
                s=re.sub(r"\([^)]*\)|\[[^]]*\]","",cells[0].get_text(" ",strip=True))
                ds=dates_in(s,int(m[1]))
                if ds:add(ds[-1],"BoJ policy meeting (last day)")
    elif ccy=="CHF":
        txt=C.norm(soup.get_text(" ",strip=True))
        for m in re.finditer(r"(\d{2}\.\d{2}\.20\d{2})\s+(\d{2}:\d{2})\s+Monetary policy assessment of [^(]{1,60}\(press release\)",txt,re.I):
            add(datetime.strptime(m[1],"%d.%m.%Y").date(),"SNB policy assessment",m[2]+" Europe/Zurich")
    elif ccy=="AUD":
        for table in soup.select("table"):
            y=year_of(table)
            if not y or "Monetary Policy Board" not in table.get_text(" ",strip=True):continue
            for tr in table.select("tr"):
                cells=tr.find_all(["td","th"])
                if len(cells)<2:continue
                ds=dates_in(cells[1].get_text(" ",strip=True),y)
                if ds:add(ds[-1],"RBA policy board meeting (last day)")
    return sorted(rows.values(),key=lambda x:x["date"])
def collect(now=None,days=120):
    today=(now or C.utcnow()).date()
    def task(c):
        try:
            url,raw=C.fetch(c,SOURCES[c]);allrows=parse(c,raw)
            rows=[r for r in allrows if today<=date.fromisoformat(r["date"])<=today+timedelta(days=days)]
            if not rows:raise ValueError("No upcoming dated events found")
            return rows,{"currency":c,"status":"RECEIVED","count":len(rows),"source":url}
        except Exception as e:return [],{"currency":c,"status":"UNAVAILABLE","count":0,"source":SOURCES[c],"note":type(e).__name__}
    with ThreadPoolExecutor(max_workers=3) as pool: result=list(pool.map(task,SOURCES))
    return sorted([r for rows,_ in result for r in rows],key=lambda x:(x["date"],x["currency"])),[a for _,a in result]
