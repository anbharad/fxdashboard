import numpy as np
import pandas as pd
from fxdashboard import report as R
from fxdashboard.providers import demo_snapshot
from fxsignal import intelligence as I

def test_demo_report_and_rank():
    now,frames,cur,vc,chg,audit=demo_snapshot()
    levels=R.daily_levels(frames,now)
    assert len(levels)>50 and len(levels.columns)==6
    assert (levels.index<=now).all()
    assert levels.index.tz is not None
    price=R.observed_strength(levels)
    assert price.PRICE.notna().all()
    assert abs(price.RS5d.sum())<1e-10
    t=R.score_context(cur,vc,chg,price,I.MODELS["M02 Hybrid 50/35/15 (proposed)"])
    assert t.loc["CHF","status"]=="Blocked"
    assert np.isfinite(t.loc["CHF","Market"])
    assert t.Combined.notna().sum()==5
    pairs=R.rank_pairs(t.Combined)
    assert len(pairs)==15
    assert pairs.score.notna().sum()==10
    md=R.markdown_report(t,pairs,now,levels.index[-1],"SYNTHETIC","M02",audit,pd.DataFrame(),R.technical(frames,now))
    assert "SYNTHETIC" in md and "N/A" in md and "DISABLED" in md and "Berlin" in md

def test_future_and_incomplete_hour_removed():
    now,frames,*_=demo_snapshot()
    data=R.closed_hourly(frames,now)
    for h in data.values():
        assert (h.index+pd.Timedelta(hours=1)<=now).all()

def test_missing_pair_blocks_market():
    now,frames,*_=demo_snapshot()
    frames.pop("USD/CHF")
    levels=R.daily_levels(frames,now)
    assert levels.empty
    assert R.observed_strength(levels).PRICE.isna().all()

def test_universal_missing_input_blocks_unless_explicit_pmi_omission():
    now,frames,cur,vc,chg,_=demo_snapshot()
    price=R.observed_strength(R.daily_levels(frames,now))
    for c in cur.values(): c.pmi=None
    w=I.MODELS["M02 Hybrid 50/35/15 (proposed)"]
    assert R.score_context(cur,vc,chg,price,w).Combined.isna().all()
    t=R.score_context(cur,vc,chg,price,w,omit_growth=True)
    assert t.Combined.notna().sum()==5
    assert abs(sum(t.attrs["effective_weights"].values())-1)<1e-9
    for c in cur.values(): c.y2_change_20d_bp=None
    assert R.score_context(cur,vc,chg,price,w,omit_growth=True).Combined.isna().all()

def test_zero_weights_do_not_produce_score():
    now,frames,cur,vc,chg,_=demo_snapshot()
    price=R.observed_strength(R.daily_levels(frames,now))
    assert R.score_context(cur,vc,chg,price,{}).Combined.isna().all()

def test_streamlit_demo_smoke():
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/"dashboard.py",default_timeout=45).run()
    assert not app.exception
    assert any("FX Dashboard" in t.value for t in app.title)
