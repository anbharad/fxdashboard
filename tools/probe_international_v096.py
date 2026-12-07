"""Diagnostic only: no macro or trading inputs are modified."""
import json
from datetime import datetime, timezone
from hashlib import sha256
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from fxdashboard.eurostat_calendar import parse

EU = "https://ec.europa.eu/eurostat/web/main/subscribe/ics.format"
SNB = "https://data.snb.ch/api/cube/rendoblid/data/csv/en"
def fetch(url, params=None):
    with requests.get(url, params=params, timeout=(10, 30), stream=True) as response:
        response.raise_for_status()
        if urlparse(response.url).hostname != urlparse(url).hostname:
            raise ValueError("Unexpected final host")
        chunks = bytearray()
        for chunk in response.iter_content(65536):
            chunks.extend(chunk)
            if len(chunks) > 5_000_000:
                raise ValueError("Payload too large")
        return bytes(chunks), response.url, response.headers.get("Content-Type", "")

def main():
    report = {}
    try:
        raw, url, kind = fetch(EU)
        soup = BeautifulSoup(raw, "html.parser")
        links = sorted({urljoin(url, a["href"]) for a in soup.select("a[href]")
                        if ".ics" in a["href"].lower() or "ical" in a["href"].lower()})
        scripts = sorted({urljoin(url, s["src"]) for s in soup.select("script[src]")
                          if "calendar" in s["src"].lower() or "subscribe" in s["src"].lower()})
        report["eurostat"] = {"status": "DISCOVERY_ONLY", "source": url, "content_type": kind,
                              "sha256": sha256(raw).hexdigest(), "candidate_links": links[:30],
                              "candidate_scripts": scripts[:30]}
        for candidate in links[:5]:
            if urlparse(candidate).scheme != "https" or urlparse(candidate).hostname != "ec.europa.eu":
                continue
            try:
                payload, final, typ = fetch(candidate)
                if not payload.lstrip().startswith(b"BEGIN:VCALENDAR"):
                    continue
                rows = parse(payload, datetime.now(timezone.utc), final)
                report["eurostat"]["feed_probe"] = {"source": final, "timed_events": len(rows),
                    "sha256": sha256(payload).hexdigest(), "status": "TIMED_EVENTS_FOUND" if rows else "NO_TIMED_EVENTS"}
                break
            except Exception as exc:
                report["eurostat"]["feed_error"] = type(exc).__name__
    except Exception as exc:
        report["eurostat"] = {"status": "UNAVAILABLE", "error": type(exc).__name__}
    try:
        raw, url, kind = fetch(SNB, {"fromDate": "2026-11-01"})
        lines = raw.decode("utf-8-sig").splitlines()
        report["snb"] = {"status": "SCHEMA_REVIEW_REQUIRED", "source": url, "content_type": kind,
                         "sha256": sha256(raw).hexdigest(), "line_count": len(lines),
                         "header_sample": [line[:300] for line in lines[:20]],
                         "tail_sample": [line[:300] for line in lines[-12:]]}
    except Exception as exc:
        report["snb"] = {"status": "UNAVAILABLE", "error": type(exc).__name__}
    print(json.dumps(report, indent=2, ensure_ascii=False))
if __name__ == "__main__":
    main()
