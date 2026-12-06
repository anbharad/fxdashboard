from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard import economic_calendar as E
if __name__=="__main__":
    events,audit=E.collect()
    for a in audit:print("CALENDAR",a,flush=True)
    for r in events[:15]:print("EVENT",r,flush=True)
    if not events:raise SystemExit("No calendar sources available")
