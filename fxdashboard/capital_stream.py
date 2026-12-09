"""Bounded read-only Capital.com streaming quote acquisition.
Official protocol: https://open-api.capital.com/ . No order messages, no token logging.
"""
import json
import time
import pandas as pd
from fxsignal.risk import positive
from fxsignal.connectors.capital import epic_for
from fxsignal.params import P

URL="wss://api-streaming-capital.backend-capital.com/connect"

def parse_quote(message,epics,now):
    if not isinstance(message,dict) or message.get("destination")!="quote" or message.get("status")!="OK":
        return None
    p=message.get("payload")
    if not isinstance(p,dict) or p.get("epic") not in epics:return None
    bid,ask,stamp=p.get("bid"),p.get("ofr"),p.get("timestamp")
    if not positive(bid) or not positive(ask) or ask<=bid or type(stamp) is not int:
        return None
    try:t=pd.Timestamp(stamp,unit="ms",tz="UTC")
    except (ValueError,OverflowError):return None
    if not isinstance(now,pd.Timestamp) or now.tzinfo is None or pd.isna(now) or not pd.Timedelta(0)<=now-t<=pd.Timedelta(seconds=60):return None
    return p["epic"],(float(bid),float(ask),t)

def collect(client,pairs,clock,*,connect=None,timeout=12):
    """One bounded subscription; returns only validated quotes. No retries or background tasks."""
    if not 0<timeout<=20 or not set(pairs).issubset(P["universe_execute"]):raise ValueError("Invalid streaming request")
    epics={epic_for(p):p for p in pairs}
    if not epics:return {}
    if not isinstance(client.cst,str) or not client.cst or not isinstance(client.token,str) or not client.token:
        raise ValueError("Missing authenticated session")
    if connect is None:
        from websockets.sync.client import connect
    deadline=time.monotonic()+timeout
    found={}
    with connect(URL,open_timeout=timeout,close_timeout=1,max_size=65536,compression=None) as ws:
        ws.send(json.dumps({"destination":"marketData.subscribe","correlationId":"1",
            "cst":client.cst,"securityToken":client.token,"payload":{"epics":list(epics)}}))
        for _ in range(500):
            remaining=deadline-time.monotonic()
            if remaining<=0 or len(found)==len(epics):break
            try:raw=ws.recv(timeout=remaining)
            except TimeoutError:break
            try:message=json.loads(raw)
            except (ValueError,TypeError):continue
            q=parse_quote(message,epics,clock())
            if q:
                epic,quote=q
                pair=epics[epic]
                if pair not in found or quote[2]>found[pair][2]:found[pair]=quote
    return found

def apply_quotes(rows,quotes,now):
    """Preserve REST diagnostics, never combine REST prices with streaming timestamps."""
    for r in rows:
        if r.get("checks",{}).get("quote")=="PASS":
            r["quote_source"]="CAPITAL_REST"
            continue
        q=quotes.get(r["pair"])
        r["streaming_status"]="NO_VALID_QUOTE"
        if q is None or not isinstance(now,pd.Timestamp) or now.tzinfo is None:continue
        bid,ask,t=q
        if not positive(bid) or not positive(ask) or ask<=bid or not pd.Timedelta(0)<=now-t<=pd.Timedelta(seconds=60):continue
        if r.get("epic")!=epic_for(r["pair"]):continue
        r["rest_quote_reason"]=r.get("quote_reason")
        r["checks"]["quote"]="PASS"
        r["quote_reason"]="VALID"
        r["quote_source"]="CAPITAL_WEBSOCKET"
        r["quote_observed_utc"]=t.isoformat()
        r["quote_age_seconds"]=round((now-t).total_seconds(),3)
        r["streaming_status"]="PASS"
    return rows
