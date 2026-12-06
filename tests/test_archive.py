from datetime import datetime,timezone
import pandas as pd
import pytest
from fxdashboard.archive import candidates,currency_bundle
from fxdashboard.storage import Store
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
def test_archive_allowlist_and_timestamps(tmp_path):
    state={"economic_series":([{"retrieved_utc":NOW.isoformat(),"value":1}],[]),
           "calendar_snapshot":([{"date":"2026-12-09"}],[]),
           "calendar_collected_utc":NOW.isoformat(),"broker_probe":{"password":"secret"},
           "fx_snapshot":"secret","official_news":([{"retrieved_utc":NOW.isoformat(),"headline":"Official"}],[])}
    result=candidates(state)
    assert set(result)=={"macro_observations","calendar","news_metadata"}
    assert "secret" not in str(result)
    db=Store.sqlite(tmp_path/"archive.db");db.init()
    for k,v in result.items():
        ident,new=db.put(k,v["asof_utc"],v["payload"])
        assert new and db.read(ident)==v["payload"]
        assert db.put(k,v["asof_utc"],v["payload"])==(ident,False)
    db.close()
def test_public_currency_bundle():
    table=pd.DataFrame({"Combined":[float("nan"),1]},index=["USD","EUR"])
    pairs=pd.DataFrame({"pair":["EUR/USD"]})
    audit=pd.DataFrame({"ccy":["USD"],"status":["MISSING"],"unexpected_secret":["secret"]})
    source="ECB daily reference rates + macro sources; not intraday prices"
    b=currency_bundle(NOW,source,"research",{"PRICE":1},{"PRICE":1},[],"2026-12-04",table,pairs,audit,"report")
    assert b["currency_snapshot"]["payload"]["scores"][0]["Combined"] is None
    assert "secret" not in str(b)
    with pytest.raises(ValueError):currency_bundle(NOW,"Capital.com", "research",{}, {},[],None,table,pairs,audit,"report")
def test_calendar_requires_collection_time():
    assert not candidates({"calendar_snapshot":([{"date":"2026-12-09"}],[])})
