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
