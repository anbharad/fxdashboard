"""Swiss FSO annual price-release schedules; partial, provisional coverage."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from hashlib import sha256
from io import BytesIO
import re
from pypdf import PdfReader
from fxdashboard.economic_data import get

BASE="https://dam-api.bfs.admin.ch/hub/api/dam/assets/"
SOURCES={
    "Swiss Consumer Price Index (CPI)":BASE+"36353838/master",
    "Producer and Import Price Index":BASE+"36390871/master",
}
MONTHS="January February March April May June July August September October November December".split()
ZURICH=ZoneInfo("Europe/Zurich")
BERLIN=ZoneInfo("Europe/Berlin")

def parse_text(text, title, year, now, days=120):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone-aware clock required")
    text=" ".join(text.split())
    heading=f"Publication dates for the {title} in {year}"
    if text.count(heading)!=1:raise ValueError("Schedule heading missing or ambiguous")
    section=text.split(heading,1)[1].strip()
    if not re.match(r"The (?:CPI )?press release will be published at 8\.30 am on the following dates:",section):
        raise ValueError("Schedule time not verified")
    match=re.search(r"(?:CPI|Index) for Publication date\s+((?:(?:"+"|".join(MONTHS)+r")\s+\d{2}\.\d{2}\.\d{4}\s*){12})",section)
    if not match:raise ValueError("Incomplete annual schedule")
    pairs=re.findall(r"([A-Za-z]+)\s+(\d{2}\.\d{2}\.\d{4})",match[1])
    if [m for m,_ in pairs]!=MONTHS:raise ValueError("Unexpected month sequence")
    rows=[]
    for i,(month,date) in enumerate(pairs,1):
        dt=datetime.strptime(date,"%d.%m.%Y").replace(hour=8,minute=30,tzinfo=ZURICH)
        expected=(year+(i==12),i%12+1)
        if (dt.year,dt.month)!=expected:raise ValueError("Unexpected release month")
        if now<=dt<=now+timedelta(days=days):
            rows.append({"currency":"CHF","event":title,"date":dt.date().isoformat(),
                         "reference_period":f"{year}-{i:02d}","local_time":"08:30 Europe/Zurich",
                         "release_utc":dt.astimezone(timezone.utc).isoformat(),
                         "berlin_time":dt.astimezone(BERLIN).isoformat(),"status":"PROVISIONAL"})
    return rows

def parse(raw,title,now,days=120):
    if title not in SOURCES or not raw.startswith(b"%PDF-") or len(raw)>2_000_000:
        raise ValueError("Unexpected PDF source or size")
    pdf=PdfReader(BytesIO(raw))
    if len(pdf.pages)<2 or len(pdf.pages)>20:raise ValueError("Unexpected page count")
    rows=parse_text(pdf.pages[1].extract_text(),title,2026,now,days)
    for row in rows:
        row.update(source=SOURCES[title],retrieved_utc=now.astimezone(timezone.utc).isoformat(),sha256=sha256(raw).hexdigest())
    return rows

def collect(now,days=120):
    rows=[];details=[]
    for title,url in SOURCES.items():
        try:
            parsed=parse(get(url),title,now,days)
            rows.extend(parsed)
            details.append({"source":url,"status":"RECEIVED_PROVISIONAL" if parsed else "NO_MATCHING_EVENTS","count":len(parsed)})
        except Exception as exc:
            details.append({"source":url,"status":"UNAVAILABLE","note":type(exc).__name__})
    return sorted(rows,key=lambda r:r["release_utc"]),{"publisher":"Swiss FSO","currency":"CHF","count":len(rows),
        "status":"RECEIVED_PROVISIONAL" if rows else "UNAVAILABLE" if any(d["status"]=="UNAVAILABLE" for d in details) else "NO_MATCHING_EVENTS",
        "note":"2026 annual schedules only; CPI/PPI partial coverage; verify revisions and renew source IDs annually","sources":details}
