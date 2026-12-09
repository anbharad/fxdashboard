"""Shared read-only broker configuration and current quote evidence.
Current quotes are not historical entry-time prices. No order routing.
"""
import pandas as pd
from fxdashboard.broker import validate_credentials
from fxdashboard.capital_stream import collect
from fxsignal.risk import positive
from fxsignal.params import P

def configured_client(secret_section,client_factory,auth="Saved configuration"):
    cfg=dict(secret_section("capital"))
    if "api_key" not in cfg and "com" in cfg:cfg=dict(cfg["com"])
    if auth not in ("Saved configuration","Plain API-key password","Encrypted API-key password"):
        raise ValueError("Invalid authentication selection")
    if auth!="Saved configuration":cfg["encrypted"]=auth=="Encrypted API-key password"
    validate_credentials(cfg)
    demo=cfg.get("demo",True)
    client=client_factory(cfg["api_key"],cfg["identifier"],cfg["password"],demo=demo)
    client.login(encrypted=cfg.get("encrypted",False))
    return client,"DEMO" if demo else "LIVE_READ_ONLY"

def current_quote_evidence(pair,quotes,now):
    result={"source":"CAPITAL_WEBSOCKET","status":"UNVERIFIED","execution_permission":"NOT_GRANTED"}
    q=quotes.get(pair)
    if q is None:return result
    bid,ask,t=q
    if not isinstance(t,pd.Timestamp) or pd.isna(t) or t.tzinfo is None or not isinstance(now,pd.Timestamp) or pd.isna(now) or now.tzinfo is None:return result
    if not positive(bid) or not positive(ask) or ask<=bid or not pd.Timedelta(0)<=now-t<=pd.Timedelta(seconds=60):return result
    return dict(result,status="PASS",observed_utc=t.isoformat(),age_seconds=(now-t).total_seconds(),bid=bid,ask=ask)

def quote_callback(quotes,now):
    def get(pair):
        if current_quote_evidence(pair,quotes,now)["status"]!="PASS":raise LookupError("No current validated quote")
        return quotes[pair]
    return get
