from pathlib import Path
from fxdashboard import supervisor as S
def test_exception_isolation():
    def bad():raise RuntimeError("private secret")
    values,errors,audit=S.execute({"a":lambda:42,"b":bad})
    assert values=={"a":42} and errors=={"b":"RuntimeError"}
    assert "private secret" not in str(audit)
    assert len(audit)==2
def test_partial_is_not_success():
    p={"errors":{},"economics":{"rows":[{"value":1}],"audit":[{"series":"a","status":"RECEIVED"},{"series":"b","status":"UNAVAILABLE"}]},
       "currency":{"price_date":"2026-12-04","scores":[{"Combined":None}],"audit":[{"status":"RECEIVED"}]}}
    q=S.assess(p)
    assert q["status"]=="DEGRADED" and q["trade_authorization"] is False
    assert next(a for a in q["agents"] if a["agent"]=="economics")["status"]=="PARTIAL"
    assert next(a for a in q["agents"] if a["agent"]=="currency")["status"]=="PARTIAL"
def test_empty_audit_fails_closed():
    q=S.assess({"news":{"rows":[],"audit":[]}})
    assert next(a for a in q["agents"] if a["agent"]=="news")["status"]=="UNAVAILABLE"
def test_supervisor_workspace():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    app.sidebar.radio[0].set_value("Intelligence supervisor").run()
    assert not app.exception
    assert any("Intelligence supervisor" in h.value for h in app.header)
