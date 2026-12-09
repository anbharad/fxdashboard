import pandas as pd
import pytest
from fxdashboard.entry_market import validate_frame
T=pd.Timestamp("2026-12-08T14:00:00Z")
def frame():
    idx=pd.date_range(end=T,periods=25,freq="5min")
    return pd.DataFrame({"open":1.1,"high":1.2,"low":1.0,"close":1.1,"bid_open":1.09,"ask_open":1.11},index=idx)
def test_current_open_quote_retained():
    assert len(validate_frame(frame(),"M5",T))==25
def test_future_rejected():
    f=frame();f.index+=pd.Timedelta(minutes=5)
    with pytest.raises(ValueError):validate_frame(f,"M5",T)
def test_stale_rejected():
    f=frame();f.index-=pd.Timedelta(hours=1)
    with pytest.raises(ValueError):validate_frame(f,"M5",T)
def test_crossed_rejected():
    f=frame();f["bid_open"]=1.2
    with pytest.raises(ValueError):validate_frame(f,"M5",T)
def test_workspace_smoke():
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    a=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    a.sidebar.radio(key="workspace").set_value("Manual Entry Research").run()
    assert not a.exception
    assert any("Manual Entry Research" in h.value for h in a.header)
