import pandas as pd
from fxdashboard.integrated_review import workflow
from fxdashboard.integrated_review_ui import parse_account
from fxsignal.risk import Account
import pytest
T=pd.Timestamp("2026-12-09T14:00:00Z")
def test_missing_macro_blocks():
    r=workflow(None,{},Account(),T,None,T)
    assert r["status"]=="BLOCKED" and r["execution_permission"]=="NOT_GRANTED"
def test_no_default_account():
    with pytest.raises(ValueError):parse_account("{}")
