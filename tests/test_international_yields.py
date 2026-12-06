from datetime import datetime,timezone
from fxdashboard import economic_data as E
def test_monthly_negative_yield_and_matched_spread():
    now=datetime(2026,12,6,tzinfo=timezone.utc)
    a=E.parse_fred(b"observation_date,IRLTLT01CHM156N\n2026-09-01,-0.2\n2026-10-01,-0.1\n",now,"CHF_10Y_MONTHLY")
    b=E.parse_fred(b"observation_date,IRLTLT01USM156N\n2026-09-01,4.0\n",now,"USD_10Y_MONTHLY")
    r=E.yield_differentials(a+b,now)[0]
    assert r["period"]=="2026-09" and r["spread_bp"]==420
    assert r["pair"]=="USD/CHF" and r["status"]=="RECEIVED"
def test_no_common_period():
    now=datetime(2026,12,6,tzinfo=timezone.utc)
    a=E.parse_fred(b"observation_date,IRLTLT01CHM156N\n2026-09-01,0.2\n",now,"CHF_10Y_MONTHLY")
    b=E.parse_fred(b"observation_date,IRLTLT01USM156N\n2026-10-01,4.0\n",now,"USD_10Y_MONTHLY")
    assert E.yield_differentials(a+b,now)==[]
