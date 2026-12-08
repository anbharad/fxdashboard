"""Invalid account evidence must never produce a positive risk budget."""
import pytest
from fxsignal.risk import Account, OpenPosition, gate0, make_check, Instrument
from types import SimpleNamespace
import pandas as pd

@pytest.mark.parametrize("field,value",[
    ("balance",0),("equity",-1),("equity_high",0),
    ("start_day_equity",float("nan")),("start_week_equity",float("inf")),
    ("realized_today_pct",float("nan")),("realized_week_pct","0"),
    ("cost_reserve_pct",-0.1),("losses_today",-1),("trades_today",1.5),
    ("dd_reduced_active","false"),("balance",True),
])
def test_invalid_account_fails_closed(field,value):
    gate=gate0(Account(**{field:value}))
    assert not gate.passed and gate.regime=="HALT" and gate.b_day==gate.b_week==0

@pytest.mark.parametrize("position",[
    OpenPosition("EUR/USD",1,-0.5),
    OpenPosition("EUR/USD",0,0.5),
    OpenPosition("EUR/EUR",1,0.5),
    OpenPosition("UNKNOWN",1,0.5),
    OpenPosition("EUR/USD",1,float("nan")),
])
def test_invalid_exposure_fails_closed(position):
    assert not gate0(Account(open_positions=[position])).passed

def test_invalid_account_stops_before_quote_access():
    def forbidden(*args):raise AssertionError("Invalid account must not reach pricing")
    check=make_check("EUR/USD",1,"A",Account(balance=0),[],forbidden,forbidden,forbidden,Instrument())
    ctx=SimpleNamespace(setup=None,order_time=pd.Timestamp("2026-12-08T14:00:00Z"))
    ok,reason,detail=check(ctx)
    assert not ok and reason=="G0" and "balance" in detail["account_errors"]
