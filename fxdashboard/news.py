"""Keyless official news metadata, not an opinion or a currency forecast."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from urllib.parse import urlsplit, urljoin, urlunsplit
from xml.etree import ElementTree as ET
import re
import requests

# Fixed public feeds, explicitly allowlisted hosts. Never follow URLs supplied by a feed.
FEEDS={
"Fed":("USD","https://www.federalreserve.gov/feeds/press_all.xml"),
"ECB":("EUR","https://www.ecb.europa.eu/rss/press.html"),
"BoE":("GBP","https://www.bankofengland.co.uk/rss/news"),
"RBA":("AUD","https://www.rba.gov.au/rss/rss-cb-media-releases.xml"),
"BoJ":("JPY","https://www.boj.or.jp/en/rss/whatsnew.xml"),
"SNB":("CHF","https://www.snb.ch/public/rss/en/news"),
"FSB":("GLOBAL","https://www.fsb.org/wordpress/content_type/press-releases/feed/"),
"BIS":("GLOBAL","https://www.bis.org/doclist/all_pressrels.rss"),
"IMF":("GLOBAL","https://www.imf.org/en/News/RSS"),
}
HOSTS={name:urlsplit(url).hostname for name,(_,url) in FEEDS.items()}
MAX_BYTES=2_000_000
def clean(s):return " ".join((s or "").split())
def safe_url(name,url):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname!=HOSTS[name] or p.username or p.password or p.port not in (None,443):
        raise ValueError("Non-official URL")
    return urlunsplit((p.scheme,p.netloc,p.path,p.query,""))
def fetch(name,url=None):
    url=url or FEEDS[name][1]
    for _ in range(4):
        url=safe_url(name,url)
        with requests.get(url,timeout=(6,15),stream=True,allow_redirects=False,headers={"User-Agent":"FXDashboard research feed reader/1.0"}) as r:
            if r.status_code in (301,302,303,307,308):
                url=urljoin(url,r.headers["Location"]);continue
            r.raise_for_status()
            body=bytearray()
            for chunk in r.iter_content(65536):
                body.extend(chunk)
                if len(body)>MAX_BYTES:raise ValueError("Feed too large")
            return url,bytes(body)
    raise ValueError("Redirect limit")
TOPICS={
"Monetary policy":r"\b(?:monetary policy|interest rates?|fomc|cash rate|bank rate|policy rate|rate decision)\b",
"Inflation":r"\b(?:inflation|consumer prices?|price stability)\b",
"Growth / employment":r"\b(?:growth|employment|unemployment|labou?r market|gdp|economic outlook)\b",
"Financial stability":r"\b(?:financial stability|banking|liquidity|capital requirements?)\b",
"Trade / geopolitics / energy":r"\b(?:geopolitic\w*|tariffs?|trade tensions?|energy|oil prices?|sanctions?)\b",
}
def topics(title):
    return [k for k,p in TOPICS.items() if re.search(p,title,re.I)] or ["Other official communication"]
def parse(name,raw,now):
    if now.tzinfo is None:raise ValueError("Timezone-aware acquisition time required")
    root=ET.fromstring(raw);out=[]
    for item in root.iter():
        if item.tag.rsplit("}",1)[-1] not in ("item","entry"):continue
        vals={x.tag.rsplit("}",1)[-1]:x for x in item}
        title=clean("".join(vals["title"].itertext())) if "title" in vals else ""
        link=(vals["link"].text or vals["link"].attrib.get("href","")) if "link" in vals else ""
        try:url=safe_url(name,clean(link))
        except ValueError:continue
        date_text=next((vals[k].text for k in ("pubDate","date","published","updated") if k in vals),"")
        try:
            try:dt=parsedate_to_datetime(date_text)
            except (TypeError,ValueError):dt=datetime.fromisoformat(date_text.replace("Z","+00:00"))
            if dt.tzinfo is None or dt>now or dt<now-timedelta(days=30):continue
        except (ValueError,TypeError,AttributeError):continue
        if not title or len(title)>600:continue
        out.append({"publisher":name,"currency_scope":FEEDS[name][0],"published_utc":dt.astimezone(timezone.utc).isoformat(),
                    "headline":title,"topics":"; ".join(topics(title)),"source_url":url,
                    "retrieved_utc":now.astimezone(timezone.utc).isoformat(),
                    "id":sha256((name+"|"+url+"|"+title).encode()).hexdigest()})
    return out
def parse_boj_archive(raw,now):
    """Official dated news rows; never infer an intraday publication time."""
    from bs4 import BeautifulSoup
    from zoneinfo import ZoneInfo
    from datetime import time
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone-aware acquisition time required")
    soup=BeautifulSoup(raw,"html.parser")
    result=[]
    tz=ZoneInfo("Asia/Tokyo")
    for li in soup.select("li"):
        text=clean(li.get_text(" ",strip=True))
        m=re.match(r"^([A-Za-z]+)\.?\s+(\d{1,2}),\s+(20\d{2})\b",text)
        if not m:continue
        month,day,year=m.groups()
        if month=="Sept":month="Sep"
        try:
            d=datetime.strptime(f"{month} {day} {year}","%b %d %Y").date() if len(month)==3 else datetime.strptime(f"{month} {day} {year}","%B %d %Y").date()
        except ValueError:continue
        cutoff=datetime.combine(d+timedelta(days=1),time.min,tzinfo=tz)
        if not now-timedelta(days=30)<=cutoff<=now:continue
        links=li.find_all("a",href=True)
        if len(links)!=1:continue
        a=links[0]
        try:url=safe_url("BoJ",urljoin("https://www.boj.or.jp/en/whatsnew/index.htm",a["href"]))
        except ValueError:continue
        if not urlsplit(url).path.startswith("/en/"):continue
        title=clean(a.get_text(" ",strip=True))
        if not title or len(title)>600:continue
        result.append({"publisher":"BoJ","currency_scope":"JPY","published_utc":None,
                       "published_date":d.isoformat(),"date_precision":"date only (Tokyo)",
                       "sort_utc":cutoff.astimezone(timezone.utc).isoformat(),"headline":title,
                       "topics":"; ".join(topics(title)),"source_url":url,
                       "retrieved_utc":now.astimezone(timezone.utc).isoformat(),
                       "id":sha256(("BoJ|"+url+"|"+title).encode()).hexdigest()})
    return dedup(result)

def parse_rba_archive(raw,now):
    """Date-only archive: use conservative end-of-local-day cutoff; never invent publication time."""
    from bs4 import BeautifulSoup
    from zoneinfo import ZoneInfo
    from datetime import time
    soup=BeautifulSoup(raw,"html.parser")
    result=[]
    tz=ZoneInfo("Australia/Sydney")
    for a in soup.select("a[href]"):
        try:url=safe_url("RBA",urljoin("https://www.rba.gov.au/",a["href"]))
        except ValueError:continue
        if not re.fullmatch(r"/media-releases/20\d{2}/(?:mr|st)-\d{2}-\d{2}\.html",urlsplit(url).path):continue
        title=clean(a.get_text(" ",strip=True))
        if not title or len(title)>600:continue
        # Find closest ancestor containing a single date, never assign a page-wide date.
        parent=a.parent
        for _ in range(3):
            if parent is None:break
            matches=re.findall(r"\b(\d{1,2}\s+[A-Za-z]+\s+20\d{2})\b",clean(parent.get_text(" ",strip=True)))
            if len(matches)==1:
                try:d=datetime.strptime(matches[0],"%d %B %Y").date()
                except ValueError:break
                cutoff=datetime.combine(d+timedelta(days=1),time.min,tzinfo=tz)
                if cutoff<=now and cutoff>=now-timedelta(days=30):
                    result.append({"publisher":"RBA","currency_scope":"AUD","published_utc":None,
                                   "published_date":d.isoformat(),"date_precision":"date only (Sydney)",
                                   "sort_utc":cutoff.astimezone(timezone.utc).isoformat(),"headline":title,
                                   "topics":"; ".join(topics(title)),"source_url":url,
                                   "retrieved_utc":now.astimezone(timezone.utc).isoformat(),
                                   "id":sha256(("RBA|"+url+"|"+title).encode()).hexdigest()})
                break
            if len(matches)>1:break
            parent=parent.parent
    return dedup(result)
def dedup(rows):
    # Same publisher and URL is one item; do not merge distinct publishers or infer corroboration.
    seen=set();out=[]
    for r in sorted(rows,key=lambda x:x.get("sort_utc") or x["published_utc"],reverse=True):
        k=(r["publisher"],r["source_url"])
        if k not in seen:out.append(r);seen.add(k)
    return out
def collect():
    def task(name):
        try:
            url,raw=fetch(name);now=datetime.now(timezone.utc)
            rows=parse(name,raw,now)
            if not rows:raise ValueError("No recent dated entries")
            return rows[:40],{"publisher":name,"status":"RECEIVED","count":len(rows),"source":url,"sha256":sha256(raw).hexdigest()}
        except Exception as exc:
            if name=="BoJ":
                try:
                    url,raw=fetch(name,"https://www.boj.or.jp/en/whatsnew/index.htm")
                    rows=parse_boj_archive(raw,datetime.now(timezone.utc))
                    if rows:return rows[:40],{"publisher":name,"status":"RECEIVED_FALLBACK","count":len(rows),"source":url,"sha256":sha256(raw).hexdigest(),"note":"RSS unavailable; archive publication dates only"}
                except Exception:pass
            if name=="RBA":
                try:
                    url,raw=fetch(name,"https://www.rba.gov.au/media-releases/")
                    rows=parse_rba_archive(raw,datetime.now(timezone.utc))
                    if rows:return rows[:40],{"publisher":name,"status":"RECEIVED_FALLBACK","count":len(rows),"source":url,"sha256":sha256(raw).hexdigest(),"note":"RSS unavailable; archive publication dates only"}
                except Exception:pass
            return [],{"publisher":name,"status":"UNAVAILABLE","count":0,"source":FEEDS[name][1],"note":type(exc).__name__}
    with ThreadPoolExecutor(max_workers=3) as pool: result=list(pool.map(task,FEEDS))
    return dedup([r for rows,_ in result for r in rows]),[a for _,a in result]
