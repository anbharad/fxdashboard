from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard import intermarket as M
if __name__=="__main__":
    series,fx,audit=M.collect()
    for a in audit:print("INTERMARKET",a,flush=True)
    rows=M.correlations(series,fx,audit)
    valid=[r for r in rows if r["correlation"] is not None]
    print("SERIES",len(series),"FX_DATES",len(fx),"VALID_CORRELATIONS",len(valid),flush=True)
    if not series or fx.empty or not valid:raise SystemExit("Insufficient live intermarket data")
