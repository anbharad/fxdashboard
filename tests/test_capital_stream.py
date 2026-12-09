import pandas as pd
import pytest
import json
from fxdashboard.capital_stream import parse_quote,collect,apply_quotes,URL
T=pd.Timestamp("2026-12-09T16:30:00Z")
def msg(**kw):
    return {"destination":"quote","status":"OK","payload":{"epic":"EURUSD","bid":1.1,"ofr":1.2,"timestamp":int(T.timestamp()*1000),**kw}}
@pytest.mark.parametrize("changes",[{"timestamp":int(T.timestamp())},{"timestamp":int((T-pd.Timedelta(seconds=61)).timestamp()*1000)},{"timestamp":int((T+pd.Timedelta(seconds=1)).timestamp()*1000)},{"bid":True},{"ofr":1.0},{"epic":"GBPUSD"}])
def test_reject(changes):
    assert parse_quote(msg(**changes),{"EURUSD"},T) is None
def test_valid():
    assert parse_quote(msg(),{"EURUSD"},T)==("EURUSD",(1.1,1.2,T))
def test_bounded_subscription():
    class Client:cst="fixture";token="fixture"
    class Socket:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def send(self,s):
            d=json.loads(s)
            assert d["destination"]=="marketData.subscribe" and d["payload"]["epics"]==["EURUSD"]
        def recv(self,timeout):return json.dumps(msg())
    def connect(url,**kwargs):
        assert url==URL
        return Socket()
    assert collect(Client(),["EUR/USD"],lambda:T,connect=connect)=={"EUR/USD":(1.1,1.2,T)}
def test_fallback_preserves_rest_failure():
    r={"pair":"EUR/USD","epic":"EURUSD","checks":{"quote":"FAIL","size_mapping":"UNVERIFIED"},"quote_reason":"UTC_TIMESTAMP_MISSING","execution_permission":"NOT_GRANTED"}
    apply_quotes([r],{"EUR/USD":(1.1,1.2,T)},T)
    assert r["quote_source"]=="CAPITAL_WEBSOCKET" and r["rest_quote_reason"]=="UTC_TIMESTAMP_MISSING"
    assert r["execution_permission"]=="NOT_GRANTED" and r["checks"]["size_mapping"]=="UNVERIFIED"
