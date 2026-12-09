import pandas as pd
import pytest
from fxdashboard.broker_metadata import inspect_market
T=pd.Timestamp("2026-12-09T16:29:43Z")
@pytest.mark.parametrize("fields,reason",[
    ({"updateTime":T.isoformat()},"UTC_TIMESTAMP_MISSING"),
    ({"updateTimeUTC":"16:29:43"},"UTC_TIMESTAMP_FORMAT"),
    ({"updateTimeUTC":"2026-12-09T16:27:00Z"},"STALE_QUOTE"),
    ({"updateTimeUTC":"2026-12-09T16:30:00Z"},"FUTURE_TIMESTAMP"),
    ({"updateTimeUTC":T.isoformat()},"VALID"),
    ({"updateTimeUTC":T.isoformat(),"bid":2},"INVALID_BID_ASK"),
])
def test_quote_reason(fields,reason):
    class Client:
        def market(self,p):
            return {"snapshot":{"bid":1.1,"offer":1.2,"marketStatus":"TRADEABLE",**fields}}
    r=inspect_market(Client(),"EUR/USD",T)
    assert r["quote_reason"]==reason
    assert r["checks"]["quote"]==("PASS" if reason=="VALID" else "FAIL")
    assert r["execution_permission"]=="NOT_GRANTED"
