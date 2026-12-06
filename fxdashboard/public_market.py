"""ECB reference rates: daily observations, not broker quotes or hourly candles."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
import pandas as pd
import requests
from fxsignal import intelligence as I
from fxsignal import macrodata

ECB_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
CCY = I.CCY

def parse_ecb(payload: bytes, now: pd.Timestamp) -> pd.DataFrame:
    """Convert units per EUR into log USD value per currency; retain common observations only."""
    now = pd.Timestamp(now)
    if now.tzinfo is None:
        raise ValueError("Timezone-aware acquisition timestamp required")
    root = ET.fromstring(payload)
    rows = {}
    for node in root.iter():
        if node.tag.rsplit("}",1)[-1] != "Cube" or "time" not in node.attrib:
            continue
        date = pd.Timestamp(node.attrib["time"])
        if date.tzinfo is not None or date != date.normalize():
            raise ValueError("Invalid ECB observation date")
        if date.date() > now.tz_convert("Europe/Berlin").date():
            continue
        rates = {"EUR": 1.0}
        for item in node:
            if item.attrib.get("currency") in CCY and item.attrib["currency"] != "EUR":
                rates[item.attrib["currency"]] = float(item.attrib["rate"])
        if any(c not in rates or not np.isfinite(rates[c]) or rates[c] <= 0 for c in CCY):
            continue
        if date in rows:
            raise ValueError("Duplicate ECB observation date")
        rows[date] = {c: float(np.log(rates["USD"]/rates[c])) for c in CCY}
    if not rows:
        raise ValueError("No complete ECB reference-rate observations")
    return pd.DataFrame.from_dict(rows,orient="index").reindex(columns=CCY).sort_index()

def fetch_ecb():
    response = requests.get(ECB_URL,timeout=25)
    response.raise_for_status()
    fetched = pd.Timestamp.now(tz="UTC")
    levels = parse_ecb(response.content,fetched)
    return levels, {"ccy":"ALL","factor":"ECB FX reference rates",
                    "status":"RECEIVED","obs":str(levels.index[-1].date()),
                    "source":"ECB 90-day XML","fetched":fetched.isoformat(),
                    "sha256":sha256(response.content).hexdigest(),
                    "note":"Daily observation date; no intraday bid/ask or OHLC."}

def public_snapshot(data_dir: Path, bls_key=None):
    """Independently fetch reference rates and macro observations. No synthetic fallback."""
    audit=[]
    try:
        levels, row=fetch_ecb()
        audit.append(row)
    except Exception as exc:
        levels=pd.DataFrame(columns=CCY,dtype=float)
        audit.append({"ccy":"ALL","factor":"ECB FX reference rates","status":"SOURCE_ERROR",
                      "source":"ECB 90-day XML","note":type(exc).__name__})
    cur,vc,vchg={},None,None
    try:
        macrodata.BLS_KEY=bls_key
        mb=macrodata.build(pd.Timestamp.now(tz="UTC"),data_dir)
        cur,vc,vchg=mb.currencies,mb.vix_close,mb.vix_5d_change
        audit.extend(mb.audit)
    except Exception as exc:
        audit.append({"ccy":"ALL","factor":"Macro build","status":"SOURCE_ERROR",
                      "source":"Inherited macro providers","note":type(exc).__name__})
    return pd.Timestamp.now(tz="UTC"),levels,cur,vc,vchg,pd.DataFrame(audit)
