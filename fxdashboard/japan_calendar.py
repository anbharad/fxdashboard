"""Japan CPI schedule with separately documented normal release time."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from hashlib import sha256
import re
from bs4 import BeautifulSoup
from fxdashboard.economic_data import get

SOURCE="https://www.stat.go.jp/english/data/cpi/1582.htm"
TIME_SOURCE="https://www.stat.go.jp/english/data/cpi/1585.html"
TOKYO=ZoneInfo("Asia/Tokyo")
BERLIN=ZoneInfo("Europe/Berlin")
MONTHS="January February March April May June July August September October November December".split()

def parse(raw, timing_raw, now, days=120):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone-aware clock required")
    timing=" ".join(BeautifulSoup(timing_raw,"html.parser").stripped_strings)
    if not re.search(r"8:30\s*A\.M\.",timing,re.I) or "Ku-area of Tokyo" not in timing:
        raise ValueError("Official normal release time not verified")
    soup=BeautifulSoup(raw,"html.parser")
    result=[]
    for table in soup.select("table"):
        header=" ".join(table.stripped_strings)
        if not all(x in header for x in ("Japan","Ku-area of Tokyo","Survey month","Date of release")):
            continue
        years=[None,None]
        previous=[None,None]
        for tr in table.select("tr"):
            cells=[" ".join(td.stripped_strings) for td in tr.find_all("td",recursive=False)]
            if len(cells) not in (4,5):continue
            for i,title in enumerate(("Japan national CPI","Tokyo preliminary CPI")):
                m=re.fullmatch(r"([A-Za-z]+)\s+(\d{1,2})(?:,\s*(20\d{2}))?",cells[2*i+1])
                if not m or m[1] not in MONTHS:continue
                month=MONTHS.index(m[1])+1
                if m[3]:years[i]=int(m[3])
                elif years[i] is None:continue
                elif previous[i] is not None and month<previous[i]:
                    # Require an explicit year at a rollover, rather than invent one.
                    years[i]=None
                    continue
                previous[i]=month
                try:dt=datetime(years[i],month,int(m[2]),8,30,tzinfo=TOKYO)
                except ValueError:continue
                if not now<=dt<=now+timedelta(days=days):continue
                result.append({"currency":"JPY","event":title,"date":dt.date().isoformat(),
                    "local_time":"08:30 Asia/Tokyo (normal published time)",
                    "release_utc":dt.astimezone(timezone.utc).isoformat(),
                    "berlin_time":dt.astimezone(BERLIN).isoformat(),"source":SOURCE,
                    "timing_source":TIME_SOURCE,"retrieved_utc":now.astimezone(timezone.utc).isoformat(),
                    "sha256":sha256(raw).hexdigest(),"timing_sha256":sha256(timing_raw).hexdigest(),
                    "status":"PROVISIONAL"})
    return sorted({(r["event"],r["release_utc"]):r for r in result}.values(),key=lambda r:r["release_utc"])

def collect(now,days=120):
    audit={"publisher":"Japan Statistics Bureau","currency":"JPY","source":SOURCE,"count":0}
    try:
        rows=parse(get(SOURCE),get(TIME_SOURCE),now,days)
        return rows,dict(audit,count=len(rows),status="RECEIVED_PROVISIONAL" if rows else "NO_MATCHING_EVENTS",
                         note="CPI only; normal published time, not event-specific confirmation")
    except Exception as exc:return [],dict(audit,status="UNAVAILABLE",note=type(exc).__name__)
