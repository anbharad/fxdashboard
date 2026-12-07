from datetime import datetime,timezone
import pytest
from fxdashboard.broker_gold import parse_market,collect
NOW=datetime(2026,12,7,tzinfo=timezone.utc)
def raw():
    return {"instrument":{"epic":"GOLD","name":"Gold","currency":"USD"},
            "snapshot":{"bid":3800,"offer":3801,"marketStatus":"TRADEABLE"}}
def test_quote_validation():
    r=parse_market(raw(),NOW)
    assert r["mid"]==3800.5 and r["spread"]==1
    assert r["market_status"]=="TRADEABLE"
    for field,value in (("epic","EURUSD"),("currency","EUR")):
        x=raw();x["instrument"][field]=value
        with pytest.raises(ValueError):parse_market(x,NOW)
    x=raw();x["snapshot"]["bid"]=3900
    with pytest.raises(ValueError):parse_market(x,NOW)
def test_readonly_calls():
    calls=[]
    class Mock:
        def __init__(self,*args,**kw):calls.append(("init",kw))
        def login(self,**kw):calls.append(("login",kw))
        def market(self,epic):calls.append(("market",epic));return raw()
    r=collect({"api_key":"fixture","identifier":"fixture","password":"fixture","demo":True},Mock)
    assert calls==[("init",{"demo":True}),("login",{"encrypted":False}),("market","GOLD")]
    assert r["environment"]=="Demo"
