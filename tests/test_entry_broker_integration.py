import pandas as pd
import pytest
from fxdashboard.entry_broker import configured_client,current_quote_evidence,quote_callback
T=pd.Timestamp("2026-12-09T20:17:20Z")
@pytest.mark.parametrize("demo",[True,False])
def test_configured_environment(demo):
    class Client:
        def __init__(self,*args,**kw):assert kw["demo"] is demo
        def login(self,encrypted):assert encrypted is False
    cfg={"api_key":"fixture","identifier":"fixture","password":"fixture","demo":demo,"allow_live_readonly":True,"encrypted":True}
    _,env=configured_client(lambda _:cfg,Client,"Plain API-key password")
    assert env==("DEMO" if demo else "LIVE_READ_ONLY")
    assert cfg["encrypted"] is True
def test_unauthorized_live_rejected():
    with pytest.raises(ValueError):configured_client(lambda _:{"api_key":"x","identifier":"x","password":"x","demo":False},None)
def test_current_quote_freshness():
    q={"EUR/USD":(1.1,1.2,T)}
    assert current_quote_evidence("EUR/USD",q,T)["status"]=="PASS"
    assert quote_callback(q,T)("EUR/USD")==q["EUR/USD"]
    with pytest.raises(LookupError):quote_callback(q,T+pd.Timedelta(seconds=61))("EUR/USD")
def test_future_quote_rejected():
    assert current_quote_evidence("EUR/USD",{"EUR/USD":(1.1,1.2,T+pd.Timedelta(seconds=1))},T)["status"]=="UNVERIFIED"
