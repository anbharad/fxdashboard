from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard import news as N
if __name__=="__main__":
    rows,audit=N.collect()
    for a in audit:print("FEED",a,flush=True)
    print("HEADLINES",len(rows),flush=True)
    if not rows:raise SystemExit("No usable official news sources")
