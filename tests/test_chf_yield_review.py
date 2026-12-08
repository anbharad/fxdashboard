import pandas as pd
import pytest
from fxdashboard import chf_yield_review as C
NOW=pd.Timestamp("2026-12-08T20:30:00Z")
DATES=pd.bdate_range(end="2026-12-07",periods=65)
RAW=("date,yield_percent\n"+"\n".join(f"{d.date()},{0.2+i/1000}" for i,d in enumerate(DATES))).encode()
def test_import_research_only():
    s,a=C.parse(RAW,NOW,rights_confirmed=True)
    assert len(s)==65 and a["status"]=="RESEARCH_ONLY"
def test_permission_required():
    with pytest.raises(ValueError):C.parse(RAW,NOW)
@pytest.mark.parametrize("extra",[b"\n2026-12-07,0.3",b"\n2026-12-08,0.3",b"\n2026-12-06,0.3",b"\n2026-12-04,nan"])
def test_bad_row(extra):
    with pytest.raises(ValueError):C.parse(RAW+extra,NOW,rights_confirmed=True)
def test_comparison_never_approves():
    s,_=C.parse(RAW,NOW,rights_confirmed=True)
    a=C.compare(s,s+0.01)
    assert a["status"]=="REVIEW_REQUIRED" and a["mean_absolute_error_bp"]==pytest.approx(1)
def test_short_overlap():
    s,_=C.parse(RAW,NOW,rights_confirmed=True)
    assert C.compare(s,s.iloc[:59])["status"]=="INSUFFICIENT_OVERLAP"
