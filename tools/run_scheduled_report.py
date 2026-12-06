"""Scheduled run: no report payloads printed to public CI logs or uploaded as artifacts."""
import os,sys
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard import scheduled as S
from fxdashboard.storage import Store
def main():
    now=datetime.now(timezone.utc)
    dry=os.environ.get("FX_DRY_RUN")=="true"
    slots=S.slots(now)
    if dry:
        slots=[{"id":"test-only","slot":"test","local_date":now.date().isoformat(),"target_utc":now.isoformat()}]
    if not slots:
        print("No eligible report slot");return
    if not dry and os.environ.get("FX_REPORTS_ENABLED")!="true":
        print("Scheduled reports disabled");return
    db=None
    try:
        if not dry:
            dsn=os.environ.get("FX_STORAGE_DSN")
            if not dsn:raise ValueError("Private database configuration required")
            db=Store.postgres(dsn);db.init()
        for slot in slots:
            if db and db.scheduled_read(slot["id"]):
                print("Report already exists");continue
            p=S.collect(Path(__file__).resolve().parents[1]/"data",slot)
            if db:
                if slot["slot"]=="us_premarket":
                    p["morning_comparison"]=S.compare(db.scheduled_read(slot["local_date"]+":eu_morning"),p)
                db.scheduled_put(slot["id"],p)
            print("Report completed; component failures:",len(p["errors"]),"; currency rows:",len(p.get("currency",{}).get("scores",[])))
            if dry and not p.get("currency",{}).get("price_date"):raise RuntimeError("No reference rate data")
    finally:
        if db:db.close()
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("Report run failed:",type(e).__name__)
        raise SystemExit(1)
