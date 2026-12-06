import json
from datetime import datetime,timezone
from pathlib import Path
import pytest
from fxdashboard import economic_data as E
from fxdashboard.storage import Store
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
def test_bls_period_validation():
    raw=json.dumps({"status":"REQUEST_SUCCEEDED","Results":{"series":[{"seriesID":"LNS14000000","data":[{"year":"2026","period":"M11","value":"4.2"},{"year":"2026","period":"M12","value":"5"},{"year":"2026","period":"M13","value":"4.5"}]}]}}).encode()
    rows=E.parse_bls(raw,NOW)
    assert len(rows)==1 and rows[0]["period"]=="2026-11" and rows[0]["value"]==4.2
    assert "revisions possible" in rows[0]["vintage"]
def test_gdp():
    r=E.parse_gdp(b"observation_date,GDPC1\n2026-07-01,23500\n2026-10-01,23600\n",NOW)
    assert len(r)==1 and r[0]["period"]=="2026Q3"
def test_persistence_roundtrip(tmp_path):
    p=tmp_path/"archive.db"
    db=Store.sqlite(p);db.init()
    payload={"rows":[{"value":4.2}]}
    ident,new=db.put("macro_observations",NOW,payload)
    assert new and db.put("macro_observations",NOW,payload)==(ident,False)
    db.close()
    db=Store.sqlite(p);db.init()
    assert db.list("macro_observations")[0]["id"]==ident
    assert db.read(ident)==payload
    db.close()
def test_storage_guards(tmp_path):
    db=Store.sqlite(tmp_path/"x.db");db.init()
    with pytest.raises(ValueError):db.put("unknown",NOW,{})
    with pytest.raises(ValueError):db.put("daily_report","2026-12-06",{})
    with pytest.raises(ValueError):db.put("daily_report",NOW,{"bad":float("nan")})
    ident,_=db.put("daily_report",NOW,{"report":"test"})
    db.conn.execute("UPDATE fx_research_snapshots SET payload='{}' WHERE id=?",(ident,));db.conn.commit()
    with pytest.raises(ValueError):db.read(ident)
    db.close()
def test_new_workspaces():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    for label in ("Economic data intelligence","Research archive"):
        app.sidebar.radio[0].set_value(label).run()
        assert not app.exception
        assert any(label in h.value for h in app.header)
