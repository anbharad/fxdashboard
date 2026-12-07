import json
from datetime import datetime,timezone
import pytest
from fxdashboard import official_economics as O,economic_data as E
NOW=datetime(2026,12,7,tzinfo=timezone.utc)
def test_ons_rate_not_index():
    raw=json.dumps({"description":{"cdid":"D7G7"},"months":[{"date":"2026 Oct","value":"-0.2"}]}).encode()
    rows=O.parse_ons("GBP_CPI_YOY",raw,NOW)
    assert E.growth_rates(rows,NOW)[0]["yoy_pct"]==-0.2
    with pytest.raises(ValueError):O.parse_ons("GBP_UNEMPLOYMENT_ONS",raw,NOW)
def test_eurostat_strict_dimensions():
    dims={"freq":"M","s_adj":"SA","age":"TOTAL","unit":"PC_ACT","sex":"T","geo":"EA21","time":"2026-10"}
    j={"id":list(dims),"size":[1]*7,"dimension":{k:{"category":{"index":{v:0}}} for k,v in dims.items()},"value":{"0":6.6}}
    assert O.parse_eurostat(json.dumps(j).encode(),NOW)[0]["value"]==6.6
    j["dimension"]["geo"]["category"]["index"]={"EA20":0}
    with pytest.raises(ValueError):O.parse_eurostat(json.dumps(j).encode(),NOW)

def test_oecd_annual_rate_identity():
    raw=b"REF_AREA,FREQ,METHODOLOGY,MEASURE,UNIT_MEASURE,EXPENDITURE,ADJUSTMENT,TRANSFORMATION,TIME_PERIOD,OBS_VALUE\nJPN,M,N,CPI,PA,_T,N,GY,2026-10,2.4\n"
    rows=O.parse_oecd("JPY_OECD_CPI_YOY",raw,NOW)
    assert E.growth_rates(rows,NOW)[0]["yoy_pct"]==2.4
    with pytest.raises(ValueError):O.parse_oecd("CHF_OECD_CPI_YOY",raw,NOW)

def test_2018_separate_provenance():
    raw=b"REF_AREA,FREQ,METHODOLOGY,MEASURE,UNIT_MEASURE,EXPENDITURE,ADJUSTMENT,TRANSFORMATION,TIME_PERIOD,OBS_VALUE\nCHE,M,N,CPI,PA,_T,N,GY,2026-10,0.2\n"
    r=O.parse_oecd("CHF_OECD2018_CPI_YOY",raw,NOW)[0]
    assert "COICOP2018" in r["source"] and r["value"]==0.2
