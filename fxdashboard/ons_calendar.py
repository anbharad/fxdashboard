"""Official ONS release-search API; confirmed upcoming economic releases only."""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from hashlib import sha256
import json,re
from fxdashboard.economic_data import get
URL="https://api.beta.ons.gov.uk/v1/search/releases"
UK=ZoneInfo("Europe/London")
BERLIN=ZoneInfo("Europe/Berlin")
def parse(raw,now,days=120):
    j=json.loads(raw)
    if not isinstance(j.get("releases"),list):raise ValueError("Unexpected ONS schema")
    rows=[]
    for r in j["releases"]:
        d=r["description"]
        title=d.get("title","")
        if not re.match(r"^(?:Consumer price inflation|Labour market overview|GDP monthly estimate|GDP first quarterly estimate|GDP quarterly national accounts|Producer price inflation)\b",title,re.I):continue
        if any(d.get(k) is True for k in ("cancelled","published","postponed")):continue
        if d.get("finalised") is not True:continue
        dt=datetime.fromisoformat(d["release_date"].replace("Z","+00:00"))
        if dt.tzinfo is None or not now<=dt<=now+timedelta(days=days):continue
        local=dt.astimezone(UK)
        rows.append({"currency":"GBP","event":title,"date":local.date().isoformat(),
                     "local_time":local.strftime("%H:%M")+" Europe/London",
                     "release_utc":dt.astimezone(timezone.utc).isoformat(),
                     "berlin_time":dt.astimezone(BERLIN).isoformat(),"source":URL,
                     "retrieved_utc":now.isoformat(),"sha256":sha256(raw).hexdigest(),
                     "status":"SCHEDULED"})
    return rows
def collect(now,days=120):
    rows=[];details=[]
    for query in ("consumer price inflation","labour market overview","GDP","producer price inflation"):
        try:
            raw=get(URL,{"query":query,"release-type":"type-upcoming","sort":"release_date_asc","limit":100})
            part=parse(raw,now,days)
            rows.extend(part);details.append({"query":query,"status":"RECEIVED","count":len(part)})
        except Exception as exc:details.append({"query":query,"status":"UNAVAILABLE","note":type(exc).__name__})
    rows=sorted({(r["event"],r["release_utc"]):r for r in rows}.values(),key=lambda r:r["release_utc"])
    status="RECEIVED" if rows and all(d["status"]=="RECEIVED" for d in details) else "PARTIAL" if rows else "UNAVAILABLE"
    return rows,{"publisher":"ONS","currency":"GBP","status":status,"count":len(rows),"source":URL,"queries":details}
