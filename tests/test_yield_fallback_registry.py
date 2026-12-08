from types import SimpleNamespace
import pytest
from fxsignal import macrodata as M

def test_fred_dgs2_schema_and_missing(monkeypatch):
    monkeypatch.setattr(M, "_get", lambda url: SimpleNamespace(text="observation_date,DGS2\n2026-12-01,3.8\n2026-12-02,.\n2026-12-03,3.9\n"))
    s = M.us_2y_fred()
    assert len(s) == 2 and s.iloc[-1] == 3.9

def test_fred_wrong_series_rejected(monkeypatch):
    monkeypatch.setattr(M, "_get", lambda url: SimpleNamespace(text="observation_date,DGS10\n2026-12-01,4.0\n"))
    with pytest.raises(M.ValidationError):
        M.us_2y_fred()

def test_fred_duplicate_rejected(monkeypatch):
    monkeypatch.setattr(M, "_get", lambda url: SimpleNamespace(text="observation_date,DGS2\n2026-12-01,3.8\n2026-12-01,3.9\n"))
    with pytest.raises(M.ValidationError):
        M.us_2y_fred()


import pandas as pd

NOW = pd.Timestamp("2026-12-08 05:45", tz="UTC")

def history(end="2026-12-07", count=30):
    return pd.Series([3.5 + i/1000 for i in range(count)],
                     index=pd.bdate_range(end=end, periods=count))

def fail():
    raise ConnectionError("offline fixture")

@pytest.mark.parametrize("primary", ["outage", "stale", "short"])
def test_resolve_uses_fresh_alternative(monkeypatch, primary):
    loader = {"outage": fail, "stale": lambda: history("2026-11-25"),
              "short": lambda: history(count=10)}[primary]
    monkeypatch.setitem(M.Y2_FETCHERS, "USD", ("Treasury", loader))
    monkeypatch.setattr(M, "us_2y_fred", history)
    f, src, attempts = M.resolve_yield_history("USD", NOW)
    assert f.ok and "FRED" in src and len(attempts) == 2
    assert f.series.equals(history())

def test_healthy_primary_skips_fallback(monkeypatch):
    monkeypatch.setitem(M.Y2_FETCHERS, "USD", ("Treasury", history))
    monkeypatch.setattr(M, "us_2y_fred", lambda: pytest.fail("unexpected fallback"))
    f, src, attempts = M.resolve_yield_history("USD", NOW)
    assert f.ok and src == "Treasury" and len(attempts) == 1

def test_both_fail(monkeypatch):
    monkeypatch.setitem(M.Y2_FETCHERS, "USD", ("Treasury", fail))
    monkeypatch.setattr(M, "us_2y_fred", fail)
    f, src, attempts = M.resolve_yield_history("USD", NOW)
    assert not f.ok and len(attempts) == 2 and f.series is None

def test_stale_alternative_not_selected(monkeypatch):
    monkeypatch.setitem(M.Y2_FETCHERS, "USD", ("Treasury", fail))
    monkeypatch.setattr(M, "us_2y_fred", lambda: history("2026-11-25"))
    f, src, attempts = M.resolve_yield_history("USD", NOW)
    assert not f.ok and src == "Treasury" and len(attempts) == 2

def test_future_primary_not_used(monkeypatch):
    monkeypatch.setitem(M.Y2_FETCHERS, "USD", ("Treasury", lambda: history("2026-12-09")))
    monkeypatch.setattr(M, "us_2y_fred", fail)
    f, src, attempts = M.resolve_yield_history("USD", NOW)
    assert not f.ok and f.status == "INVALID"
