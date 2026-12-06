import pytest
from fxdashboard import performance as P
from fxdashboard.forward import CCY,MODELS_FIXED,VERSION
MODEL=next(k for k in MODELS_FIXED if k.startswith("M03"))
def fixture(ident="a",anchor="2026-12-07",end="2026-12-08"):
    p={"prediction_id":ident,"protocol":VERSION,"model":MODEL,"weights":MODELS_FIXED[MODEL],
       "report_id":"2026-12-04:eu_morning","recorded_utc":"2026-12-04T06:00:00Z",
       "scores":{c:i-2.5 for i,c in enumerate(CCY)}}
    o={"prediction_id":ident,"horizon":1,"anchor_date":anchor,"end_date":end,
       "retrieved_utc":"2027-01-15T17:00:00Z","relative_log_returns":{c:(i-2.5)/100 for i,c in enumerate(CCY)}}
    return p,o
def test_perfect_and_inverse():
    p,o=fixture()
    r=P.evaluate(p,o)
    assert r["rank_ic"]==pytest.approx(1)
    assert r["directional_accuracy"]==1
    assert r["spread_log_return"]==pytest.approx(.05)
    o["relative_log_returns"]={c:-v for c,v in o["relative_log_returns"].items()}
    assert P.evaluate(p,o)["rank_ic"]==pytest.approx(-1)
def test_blocked_and_constant():
    p,o=fixture();p["scores"]={c:None for c in CCY}
    assert P.evaluate(p,o)["rank_ic"] is None
    p["scores"]={c:1 for c in CCY}
    r=P.evaluate(p,o)
    assert r["rank_ic"] is None and r["spread_log_return"] is None
def test_overlap_and_pending():
    p,o=fixture()
    p2,o2=fixture("b")
    rows=P.summarize([p,p2],[o,o2])
    r=next(r for r in rows if r["horizon"]==1)
    assert r["matured"]==2 and r["nonoverlap_rank_n"]==1 and r["status"]=="INSUFFICIENT_SAMPLE"
    assert next(r for r in rows if r["horizon"]==20)["matured"]==0
def test_invalid_chronology_and_duplicate():
    p,o=fixture()
    with pytest.raises(ValueError):P.summarize([p],[o,o])
    o["anchor_date"]="2026-12-04"
    with pytest.raises(ValueError):P.evaluate(p,o)
def test_tied_extrema():
    p,o=fixture()
    p["scores"]={c:float(i//2) for i,c in enumerate(CCY)}
    assert P.evaluate(p,o)["spread_log_return"]==pytest.approx(.04)
def test_empty_store(tmp_path):
    from fxdashboard.storage import Store
    db=Store.sqlite(tmp_path/"p.db");db.init()
    assert P.load(db)["rows"]==[]
    db.close()
