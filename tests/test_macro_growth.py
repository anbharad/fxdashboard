from datetime import datetime,timezone
from fxdashboard import economic_data as E
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
def test_exact_quarter_growth():
    raw=b"observation_date,JPNRGDPEXP\n2025-07-01,100\n2026-04-01,104\n2026-07-01,105\n"
    r=E.growth_rates(E.parse_fred(raw,NOW,"JPY_REAL_GDP"),NOW)[0]
    assert r["yoy_pct"]==5 and r["qoq_pct"]==0.9615
def test_monthly_missing_year_ago():
    raw=b"observation_date,JPNCPALTT01IXNBM\n2025-08-01,100\n2026-09-01,104\n"
    r=E.growth_rates(E.parse_fred(raw,NOW,"JPY_CPI"),NOW)[0]
    assert r["yoy_pct"] is None and r["qoq_pct"] is None
