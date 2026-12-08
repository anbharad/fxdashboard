"""Diagnostic only: no macro or trading inputs are modified."""
import json
import re
import csv
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from fxdashboard.eurostat_calendar import parse

EU = "https://ec.europa.eu/eurostat/news/euro-indicators/release-calendar"
SNB = "https://data.snb.ch/api/cube/rendeiduebd/data/csv/en"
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
                        if re.search(r"\.ics(?:[?#]|$)|(?:/|[?&])ical(?:[/?&=]|$)", a["href"], re.I)})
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
        raw, url, kind = fetch(SNB, {"fromDate": (datetime.now(timezone.utc).date() - timedelta(days=45)).isoformat()})
        lines = raw.decode("utf-8-sig").splitlines()
        records = list(csv.reader(lines, delimiter=";"))
        dates = [r[0] for r in records if r and re.fullmatch(r"\d{4}-\d{2}-\d{2}", r[0])]
        latest = max(dates, default=None)
        age = (datetime.now(timezone.utc).date() - datetime.fromisoformat(latest).date()).days if latest else None
        report["snb"] = {"status": "SCHEMA_REVIEW_REQUIRED", "source": url, "content_type": kind,
                         "sha256": sha256(raw).hexdigest(), "line_count": len(lines), "latest_dataset_date": latest, "dataset_age_days": age,
                         "header_sample": [line[:300] for line in lines[:20]],
                         "tail_sample": [line[:300] for line in lines[-12:]]}
    except Exception as exc:
        report["snb"] = {"status": "UNAVAILABLE", "error": type(exc).__name__}
    try:
        raw, url, kind = fetch("https://www.abs.gov.au/release-calendar/future-releases")
        soup = BeautifulSoup(raw, "html.parser")
        samples = []
        for tag in soup.select("time, h2, h3, [datetime]"):
            text = " ".join(tag.stripped_strings)
            if text or tag.get("datetime"):
                samples.append({"tag": tag.name, "text": text[:180],
                                "datetime": tag.get("datetime"),
                                "parent": " ".join(tag.parent.stripped_strings)[:240]})
        from fxdashboard.abs_calendar import parse as parse_abs
        parsed = parse_abs(raw, datetime.now(timezone.utc))
        report["abs"] = {"parsed_events": parsed[:15], "parsed_count": len(parsed), "status": "SCHEMA_REVIEW_REQUIRED", "source": url,
                         "sha256": sha256(raw).hexdigest(), "samples": samples[:70]}
    except Exception as exc:
        report["abs"] = {"status": "UNAVAILABLE", "error": type(exc).__name__}
    try:
        raw, url, kind = fetch("https://fred.stlouisfed.org/graph/fredgraph.csv",
                               {"id": "DGS2", "cosd": (datetime.now(timezone.utc).date()-timedelta(days=90)).isoformat()})
        rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
        dates = [r.get("observation_date") or r.get("DATE") for r in rows if r.get("DGS2") not in (None, "", ".")]
        latest = max((d for d in dates if d), default=None)
        report["fred_dgs2"] = {"status": "SCHEMA_REVIEW_REQUIRED", "source": url,
                               "sha256": sha256(raw).hexdigest(), "latest_observation": latest,
                               "count": len(dates)}
    except Exception as exc:
        report["fred_dgs2"] = {"status": "UNAVAILABLE", "error": type(exc).__name__}
    try:
        from fxdashboard.japan_calendar import collect as japan_collect
        rows, audit = japan_collect(datetime.now(timezone.utc))
        report["japan_cpi"] = {"audit": audit, "events": rows[:12]}
    except Exception as exc:
        report["japan_cpi"] = {"status": "UNAVAILABLE", "error": type(exc).__name__}
    try:
        from fxdashboard.swiss_calendar import collect as swiss_collect
        rows, audit = swiss_collect(datetime.now(timezone.utc))
        report["swiss_prices"] = {"audit": audit, "events": rows}
        from fxdashboard.swiss_calendar import SOURCES, parse as parse_swiss
        from pypdf import PdfReader
        from io import BytesIO
        for title, source in SOURCES.items():
            try:
                payload, _, _ = fetch(source)
                pdf = PdfReader(BytesIO(payload))
                sample = pdf.pages[1].extract_text()[:2500] if len(pdf.pages)>1 else ""
                try:
                    parsed = parse_swiss(payload,title,datetime.now(timezone.utc))
                    result = {"count":len(parsed)}
                except ValueError as exc:
                    result = {"error":str(exc)}
                report["swiss_prices"].setdefault("parser_details",[]).append({"title":title,"sample":sample,"result":result})
            except Exception as exc:
                report["swiss_prices"].setdefault("parser_details",[]).append({"title":title,"error":type(exc).__name__})
    except Exception as exc:
        report["swiss_prices"] = {"status": "UNAVAILABLE", "error": type(exc).__name__}
    try:
        raw, url, kind = fetch("https://showmytrades.com/api/public/calendar/v1",
                               {"currency":"USD,EUR,GBP,JPY,CHF,AUD","impact":"high,medium","days":30,"format":"json"})
        payload = json.loads(raw)
        report["showmytrades"] = {"status":"SCHEMA_REVIEW_REQUIRED","source":url,
            "sha256":sha256(raw).hexdigest(),"content_type":kind,
            "top_level_keys":list(payload) if isinstance(payload,dict) else [],
            "sample":str(payload)[:12000]}
    except Exception as exc:
        report["showmytrades"] = {"status":"UNAVAILABLE","error":type(exc).__name__}
    from fxdashboard.supplementary_calendar import collect as supplementary_collect
    rows, audit = supplementary_collect(datetime.now(timezone.utc))
    report["supplementary_calendar"] = {"audit": audit, "events": rows[:10]}
    print(json.dumps(report, indent=2, ensure_ascii=False))
if __name__ == "__main__":
    main()
