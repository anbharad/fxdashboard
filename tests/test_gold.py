from datetime import datetime,timezone
from io import BytesIO
from openpyxl import Workbook
import pytest
from fxdashboard import gold as G
NOW=datetime(2026,12,7,tzinfo=timezone.utc)
def workbook(units="$/toz",duplicate=False):
    w=Workbook();s=w.active;s.title="Monthly Prices"
    s.append(["World Bank Commodity Price Data"])
    s.append(["","Gold"]);s.append(["",units])
    for p,v in [("2025M11",100),("2026M10",110),("2026M11",121),("2026M12",999)]:
        s.append([p,v])
    if duplicate:s.append(["2026M11",121])
    b=BytesIO();w.save(b);return b.getvalue()
def test_monthly_gold_completed_exact_periods():
    r=G.parse(workbook(),NOW)
    assert r["period"]=="2026-11" and r["value"]==121
    assert r["mom_pct"]==10 and r["yoy_pct"]==21
    assert r["status"]=="RECEIVED"
    assert "history" not in G.summary(r)
def test_invalid_units_and_duplicates():
    with pytest.raises(ValueError):G.parse(workbook("EUR/kg"),NOW)
    with pytest.raises(ValueError):G.parse(workbook(duplicate=True),NOW)

def test_troy_ounce_unit_variants():
    for unit in ("(US$/troy ounce)","$/t.oz","($/oz)"):
        assert G.parse(workbook(unit),NOW)["units"]=="USD/troy oz"
