"""Eurostat release-calendar adapter. Explicit timed releases only."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from zoneinfo import ZoneInfo
import re
from urllib.parse import urlparse
from fxdashboard.economic_data import get

LOCAL = ZoneInfo("Europe/Luxembourg")
BERLIN = ZoneInfo("Europe/Berlin")
SOURCE_PAGE = "https://ec.europa.eu/eurostat/news/euro-indicators/release-calendar"

def relevant(title):
    return bool(re.search(r"\b(?:inflation|HICP|GDP|gross domestic product|employment|unemployment|industrial production|industrial producer prices|retail trade|economic sentiment)\b", title, re.I))

def parse(raw, now, source, days=120):
    from icalendar import Calendar
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone-aware clock required")
    cal = Calendar.from_ical(raw)
    if cal.name != "VCALENDAR":
        raise ValueError("Expected VCALENDAR")
    rows = {}
    digest = sha256(raw).hexdigest()
    for e in cal.walk("VEVENT"):
        title = str(e.get("SUMMARY", "")).strip()
        if not relevant(title) or str(e.get("STATUS", "")).upper() in ("CANCELLED", "TENTATIVE"):
            continue
        if "DTSTART" not in e or "RRULE" in e or "RECURRENCE-ID" in e or "RDATE" in e:
            continue
        dt = e.decoded("DTSTART")
        if not isinstance(dt, datetime) or dt.tzinfo is None or dt.utcoffset() is None:
            continue
        utc = dt.astimezone(timezone.utc)
        if not now <= utc <= now + timedelta(days=days):
            continue
        local = utc.astimezone(LOCAL)
        row = {"currency": "EUR", "event": title, "date": local.date().isoformat(),
               "local_time": local.strftime("%H:%M") + " Europe/Luxembourg",
               "release_utc": utc.isoformat(), "berlin_time": utc.astimezone(BERLIN).isoformat(),
               "source": source, "retrieved_utc": now.astimezone(timezone.utc).isoformat(),
               "sha256": digest, "status": "SCHEDULED"}
        rows[(title, row["release_utc"])] = row
    return sorted(rows.values(), key=lambda r: r["release_utc"])

def collect(now, days=120, url=None):
    audit = {"publisher": "Eurostat", "currency": "EUR", "source": url or SOURCE_PAGE, "count": 0}
    if not url:
        return [], dict(audit, status="NOT_CONNECTED", note="Verified machine-readable feed URL required")
    try:
        parts = urlparse(url)
        if parts.scheme != "https" or parts.hostname != "ec.europa.eu" or parts.username or parts.password or parts.port not in (None, 443):
            raise ValueError("Expected official HTTPS Eurostat URL")
        rows = parse(get(url), now, url, days)
        return rows, dict(audit, status="RECEIVED" if rows else "NO_MATCHING_EVENTS", count=len(rows))
    except Exception as exc:
        return [], dict(audit, status="UNAVAILABLE", note=type(exc).__name__)
