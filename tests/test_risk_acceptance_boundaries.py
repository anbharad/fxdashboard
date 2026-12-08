"""Frozen risk boundary regression checks; no changes to strategy parameters."""
import pytest
from fxsignal.risk import Account, OpenPosition, gate0
from fxsignal.params import P

@pytest.mark.parametrize("field,key",[("realized_today_pct","P22_max_daily_loss"),("realized_week_pct","P22_max_weekly_loss")])
def test_exact_loss_limit_blocks(field,key):
    assert not gate0(Account(**{field:-P[key]})).passed

def test_trade_count_limit_blocks():
    assert not gate0(Account(trades_today=P["P22_max_trades_day"])).passed

def test_cost_reserve_consumes_budget():
    assert not gate0(Account(cost_reserve_pct=P["P22_max_daily_loss"])).passed

def test_buffered_open_risk_consumes_budget():
    assert not gate0(Account(open_positions=[OpenPosition("EUR/USD",1,P["P22_max_daily_loss"] / P["P24_open_risk_buffer"])] )).passed
