"""Live official statement collection; no AI requests, credentials or score changes."""
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard import central_bank as C
if __name__=="__main__":
    baseline=C.manual_rows(Path("data/cb_decisions.csv"))
    def check(c):
        try:
            d=C.collect(c,baseline.get(c))
            print(c,d.date,d.discovery,d.url,"chars",len(d.text),flush=True)
            return d.discovery=="discovered"
        except Exception as e:
            print(c,"UNAVAILABLE",type(e).__name__,str(e)[:180],flush=True);return False
    with ThreadPoolExecutor(max_workers=3) as p: results=list(p.map(check,C.BANKS))
    print("Discovered",sum(results),"/",len(results),flush=True)
    if not all(results):raise SystemExit("Some official source adapters require review")
