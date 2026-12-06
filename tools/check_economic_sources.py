from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard import economic_data as E
if __name__=="__main__":
    rows,audit=E.collect()
    for a in audit:print("ECONOMIC",a,flush=True)
    print("OBSERVATIONS",len(rows),flush=True)
    if not rows:raise SystemExit("No usable economic series")
