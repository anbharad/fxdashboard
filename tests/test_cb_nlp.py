from dataclasses import replace
import pytest
import pandas as pd
from fxdashboard import central_bank as C, cb_nlp as N

def doc(c,text,when="2026-10-28"):
    return C.Statement(c,C.BANKS[c][0],when,"https://"+C.BANKS[c][1]+"/fixture","fixture",text,"fixture-sha","2026-12-06T09:00:00Z","discovered")

@pytest.mark.parametrize("ccy,text,kind,rate",[
("USD","The Committee decided to maintain the target range for the federal funds rate at 3.75 to 4.00 percent.","hold","3.75 to 4.00 percent"),
("EUR","The Governing Council today decided to raise the three key ECB interest rates.","hike",""),
("GBP","The MPC voted by 7 to 2 to increase Bank Rate to 4.00%.","hike","4.00%"),
("JPY","The Policy Board decided to maintain the uncollateralized overnight call rate at around 1.25 percent.","hold","1.25 percent"),
("CHF","The SNB is reviewing monetary policy. The SNB decided to lower its policy rate to 0%.","cut","0%"),
("AUD","The Board decided to raise the cash rate target to 4.85 per cent.","hike","4.85 per cent"),
])
def test_bank_fixtures(ccy,text,kind,rate):
    p=N.analyse(doc(ccy,text))
    assert p["decision"]==kind and p["rate_after"]==rate

def test_negation_past_conditional_and_dissent():
    for s in ["The Committee would have decided to raise the target range for the federal funds rate.",
              "The Committee had decided to raise the target range for the federal funds rate at the last meeting.",
              "The Committee did not decide to raise the target range for the federal funds rate."]:
        assert N.analyse(doc("USD",s))["decision"]=="unknown"
    p=N.analyse(doc("USD","The Committee decided to maintain the target range for the federal funds rate. Further tightening is not necessary. Inflation remains elevated."))
    assert p["factors"]["guidance"]["direction"]=="unknown" and p["score"] is None

def test_conflicting_guidance_abstains():
    p=N.analyse(doc("USD","The Committee decided to maintain the target range for the federal funds rate. Further tightening may be appropriate. Further easing may be appropriate."))
    assert p["factors"]["guidance"]["direction"]=="unknown"

def test_hold_bias_and_approval():
    d=doc("USD","The Committee decided to maintain the target range for the federal funds rate. Further tightening may be appropriate. Inflation remains elevated. Upside risks to growth remain.")
    p=N.analyse(d)
    assert p["score"]==1 and p["method"]==N.VERSION
    cur,a=C.apply_approved({},pd.DataFrame(),{"USD":{"document":d,"proposal":p,"approved_utc":"2026-12-06T10:00:00Z"}},pd.Timestamp("2026-12-06T11:00:00Z"))
    assert cur["USD"].cb_hold_bias==1 and a.iloc[0].status=="REVIEWED_NLP"

def test_comparison_requires_older_same_bank():
    a=doc("AUD","The Board decided to raise the cash rate target to 4.85 per cent.")
    b=replace(a,date="2026-09-01",text="The Board decided to maintain the cash rate target at 4.60 per cent.")
    assert N.comparison(a,b)["decision_before"]=="hold"
    with pytest.raises(ValueError):N.comparison(b,a)

def test_fraction_and_boe_majority():
    p=N.analyse(doc("USD","The Committee decided to maintain the target range for the federal funds rate at 3-3/4 to 4 percent."))
    assert p["rate_after"]=="3-3/4 to 4 percent"
    p=N.analyse(doc("GBP","At its meeting ending on 4 November 2026, the Monetary Policy Committee (MPC) voted by a majority of 8–1 to increase Bank Rate by 0.25 percentage points, to 4%."))
    assert p["decision"]=="hike" and p["rate_after"]=="4%"

def test_boj_guideline_is_not_proof_of_hold():
    p=N.analyse(doc("JPY","The Bank will encourage the uncollateralized overnight call rate to remain at around 1.25 percent."))
    assert p["decision"]=="unknown" and p["rate_after"]=="1.25 percent"
