"""Manual broker gold CFD quote observation. No archive, trading or scoring."""
import math
from datetime import datetime,timezone
from fxdashboard.broker import validate_credentials,env_label
from fxsignal.connectors.capital import CapitalClient

def parse_market(raw,now):
    if now.tzinfo is None:raise ValueError("Timezone-aware acquisition required")
    instrument=raw["instrument"]
    snap=raw["snapshot"]
    if str(instrument.get("epic","")).upper()!="GOLD":
        raise ValueError("Unexpected instrument identity")
    name=str(instrument.get("name",""))
    if "gold" not in name.lower():raise ValueError("Unexpected instrument name")
    currency=instrument.get("currency")
    if currency!="USD":raise ValueError("Expected USD gold quotation")
    bid,offer=float(snap["bid"]),float(snap["offer"])
    if not all(math.isfinite(v) and v>0 for v in (bid,offer)) or bid>offer:
        raise ValueError("Invalid bid/offer")
    mid=(bid+offer)/2
    return {"instrument":name,"epic":"GOLD","currency":"USD","bid":bid,"ask":offer,
            "mid":mid,"spread":offer-bid,"spread_bps":10000*(offer-bid)/mid,
            "market_status":str(snap.get("marketStatus","UNKNOWN")),
            "retrieved_utc":now.astimezone(timezone.utc).isoformat(),
            "notice":"Broker gold CFD quote; not an exchange spot benchmark. Retrieval time is not quote time. Quote may be delayed or market closed."}

def collect(credentials,client_factory=CapitalClient):
    c=validate_credentials(credentials)
    client=client_factory(c["api_key"],c["identifier"],c["password"],demo=c.get("demo",True))
    client.login(encrypted=c.get("encrypted",False))
    result=parse_market(client.market("GOLD"),datetime.now(timezone.utc))
    result["environment"]=env_label(c)
    return result
