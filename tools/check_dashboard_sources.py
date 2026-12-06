"""Run real public source checks without credentials; print only sanitized status metadata."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard.public_market import public_snapshot
from fxdashboard.report import observed_strength

if __name__=="__main__":
    now,levels,cur,vc,vchg,audit=public_snapshot(Path("data"))
    print("Acquisition UTC:",now.isoformat())
    print("ECB common observations:",len(levels))
    print("ECB last observation:",str(levels.index[-1].date()) if len(levels) else "unavailable")
    print(audit.reindex(columns=["ccy","factor","status","obs","source"]).to_string(index=False))
    if len(levels)<21 or not observed_strength(levels).PRICE.notna().all():
        raise SystemExit("ECB source did not return sufficient common reference rates")
    macro=audit[audit.factor.astype(str).str.startswith("F-")]
    if macro.empty or not macro.status.isin(["FRESH","DELAYED","KNOWN_GAP"]).any():
        raise SystemExit("No usable macro source observations")
    print("Public integration smoke passed; individual missing sources remain visible.")
