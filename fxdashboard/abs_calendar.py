"""ABS calendar: provisional official release times, not consensus forecasts."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from hashlib import sha256
import re
from bs4 import BeautifulSoup
from fxdashboard.economic_data import get

SOURCE = "https://www.abs.gov.au/release-calendar/future-releases"
CANBERRA = ZoneInfo("Australia/Sydney")
BERLIN = ZoneInfo("Europe/Berlin")

def parse(raw, now, days=120):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone-aware clock required")
    soup = BeautifulSoup(raw, "html.parser")
    result = {}
    for stamp in soup.select("time[datetime]"):
        # Require a unique heading and timestamp within the same local card.
        card = stamp.parent
        for _ in range(5):
            if card is None:
                break
            headings = card.find_all("h3")
            stamps = card.select("time[datetime]")
            if len(stamps) > 1 or len(headings) > 1:
                break
            if len(headings) == len(stamps) == 1:
                title = " ".join(headings[0].stripped_strings)
                if not re.match(r"^(?:Consumer Price Index|Monthly CPI Indicator|Labour Force, Australia|Wage Price Index|Australian National Accounts: National Income|International Trade in Goods|Producer Price Indexes|Retail Trade, Australia)\b", title, re.I):
                    break
                try:
                    dt = datetime.fromisoformat(stamp["datetime"].replace("Z", "+00:00"))
                except ValueError:
                    break
                if dt.tzinfo is None or not now <= dt <= now + timedelta(days=days):
                    break
                local = dt.astimezone(CANBERRA)
                # Cross-check the displayed date/time against the machine-readable timestamp.
                display = " ".join(stamp.stripped_strings)
                try:
                    displayed = datetime.strptime(display.rsplit(" ", 1)[0], "%A %d %B %Y %I:%M%p")
                except ValueError:
                    break
                if displayed != local.replace(tzinfo=None) or display.rsplit(" ",1)[-1] != local.tzname():
                    break
                utc = dt.astimezone(timezone.utc).isoformat()
                result[(title, utc)] = {"currency":"AUD","event":title,"date":local.date().isoformat(),
                    "local_time":local.strftime("%H:%M")+" Australia/Sydney",
                    "release_utc":utc,"berlin_time":dt.astimezone(BERLIN).isoformat(),
                    "source":SOURCE,"retrieved_utc":now.astimezone(timezone.utc).isoformat(),
                    "sha256":sha256(raw).hexdigest(),"status":"PROVISIONAL"}
                break
            card = card.parent
    return sorted(result.values(), key=lambda r:r["release_utc"])

def collect(now, days=120):
    audit = {"publisher":"ABS","currency":"AUD","source":SOURCE,"count":0}
    try:
        rows = parse(get(SOURCE), now, days)
        return rows, dict(audit, status="RECEIVED_PROVISIONAL" if rows else "NO_MATCHING_EVENTS",
                          count=len(rows), note="Current calendar view only; dates may change; coverage not complete")
    except Exception as exc:
        return [], dict(audit, status="UNAVAILABLE", note=type(exc).__name__)
