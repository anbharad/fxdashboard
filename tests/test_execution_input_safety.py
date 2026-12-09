import pandas as pd
import pytest
from types import SimpleNamespace
from fxsignal.risk import Account, gate0, make_check, Instrument
from fxsignal.signal import execution_quote, conv_to_eur
T=pd.Timestamp("2026-12-08T14:00:00Z")
def test_weekly_open_risk_denominator():
    from fxsignal.risk import OpenPosition
    a=Account(start_day_equity=2000,start_week_equity=1000,open_positions=[OpenPosition("EUR/USD",1,0.5)])
    assert gate0(a).b_week==pytest.approx(1.4)
@pytest.mark.parametrize("bid,ask",[(1.1,1.0),(1.0,1.0),(0,1),(float("nan"),1.1),(1,float("inf"))])
def test_bad_quote_rejected(bid,ask):
    c=make_check("EUR/USD",1,"A",Account(),[],lambda t:(bid,ask),lambda *a:1,lambda q:1,Instrument())
    ok,reason,_=c(SimpleNamespace(setup=None,order_time=T))
    assert not ok and reason=="QUOTE"
@pytest.mark.parametrize("delta",[-61,1])
def test_invalid_live_quote_time(delta):
    d={"EUR/USD":SimpleNamespace(m5=pd.DataFrame())}
    with pytest.raises(ValueError):
        execution_quote(d,"EUR/USD",T,T,lambda p:(1,1.1,T+pd.Timedelta(seconds=delta)))
def test_no_live_quote_for_old_entry():
    d={"EUR/USD":SimpleNamespace(m5=pd.DataFrame())}
    with pytest.raises(LookupError):
        execution_quote(d,"EUR/USD",T,T+pd.Timedelta(minutes=5),lambda p:None)
def test_conversion_asof_and_stale():
    frame=pd.DataFrame({"close":[1.0,2.0]},index=[T-pd.Timedelta(minutes=5),T])
    d={"EUR/USD":SimpleNamespace(m5=frame)}
    assert conv_to_eur(d,T)("USD")==1
    assert conv_to_eur(d,T+pd.Timedelta(minutes=5))("USD")==0.5
    assert conv_to_eur(d,T+pd.Timedelta(minutes=11))("USD") is None
