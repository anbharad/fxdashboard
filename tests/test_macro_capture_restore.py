import pandas as pd
import pytest
from fxdashboard.macro_archive import payload,restore
from fxdashboard.macro_snapshot import Snapshot
from fxdashboard.entry_workflow import synthetic_macro
from fxdashboard.macro_capture_job import eligible
T=pd.Timestamp("2026-02-10T05:10:00Z")
def test_restore_same_day():
    s=Snapshot(T,T+pd.Timedelta(minutes=2),synthetic_macro(),[])
    r=restore(payload(s),T+pd.Timedelta(hours=2))
    assert r.macro.currencies["EUR"].y2_change_20d_bp.value==20
def test_restore_wrong_day():
    with pytest.raises(ValueError):restore(payload(Snapshot(T,T,synthetic_macro(),[])),T+pd.Timedelta(days=1))
@pytest.mark.parametrize("time,expected",[("2026-02-10T05:05Z",True),("2026-07-07T04:05Z",True),("2026-02-10T05:35Z",False),("2026-02-14T05:05Z",False)])
def test_berlin_collection_window(time,expected):
    assert eligible(pd.Timestamp(time))==expected
