"""Live parser coverage diagnostic. Existing manual decisions are comparison labels, not independent gold truth."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from concurrent.futures import ThreadPoolExecutor
from fxdashboard import central_bank as C, cb_nlp as N
def main():
    baseline=C.manual_rows(Path("data/cb_decisions.csv"))
    def check(c):
        try:
            d=C.collect(c,baseline.get(c));p=N.analyse(d)
            expected=baseline[c]["decision"] if d.date==baseline[c]["meeting_date"] else "not comparable"
            print(c,d.date,"decision",p["decision"],"manual",expected,"rate",p["rate_after"] or "unknown","coverage",p["coverage"],"score",p["score"],flush=True)
            return p["decision"] in ("unknown",expected) or expected=="not comparable"
        except Exception as e:
            print(c,"SOURCE ERROR",type(e).__name__,flush=True);return False
    with ThreadPoolExecutor(max_workers=3) as pool: ok=list(pool.map(check,C.BANKS))
    if not all(ok):raise SystemExit("A source or decision comparison requires review")
if __name__=="__main__":main()
