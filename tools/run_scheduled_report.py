"""Scheduled run: no report payloads printed to public CI logs or uploaded as artifacts."""
import os,sys
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard import scheduled as S
from fxdashboard.storage import Store
from fxdashboard import forward as F
from fxdashboard.public_market import fetch_ecb
def main():
    now=datetime.now(timezone.utc)
    dry=os.environ.get("FX_DRY_RUN")=="true"
    manual=os.environ.get("FX_MANUAL_RECOVERY")=="true"
    if dry and manual:raise ValueError("Conflicting execution modes")
    slots=S.slots(now)
    if dry:
        slots=[{"id":"test-only","slot":"test","local_date":now.date().isoformat(),"target_utc":now.isoformat()}]
    if not slots:
        print("No eligible report slot")
        if manual:raise RuntimeError("Manual recovery outside eligible window")
        return
    if not dry and os.environ.get("FX_REPORTS_ENABLED")!="true":
        print("Scheduled reports disabled")
        if manual:raise RuntimeError("Manual recovery disabled")
        return
    db=None
    try:
        if not dry:
            dsn=os.environ.get("FX_STORAGE_DSN")
            if not dsn:raise ValueError("Private database configuration required")
            db=Store.postgres(dsn,os.environ.get("FX_STORAGE_CA_CERT"))
        for slot in slots:
            existing=db.scheduled_read(slot["id"]) if db else None
            if existing:
                # A failed previous journal write can be retried, but uses actual new record time.
                p=existing
            else:
                if db and not any(s["id"]==slot["id"] for s in S.slots(datetime.now(timezone.utc))):
                    raise RuntimeError("Report acquisition window expired before collection")
                p=S.collect(Path(__file__).resolve().parents[1]/"data",slot)
            if db and not existing:
                if not S.report_usable(p):raise RuntimeError("Required currency observations missing; retry permitted")
                p["execution_origin"]="manual_recovery" if manual else "scheduled"
                p["timing_status"]=S.timing_status(slot,p["completed_utc"])
                if slot["slot"]=="us_premarket":
                    p["morning_comparison"]=S.compare(db.scheduled_read(slot["local_date"]+":eu_morning"),p)
                db.scheduled_put(slot["id"],p)
                p=db.scheduled_read(slot["id"])
            predictions=F.predictions(p)
            if db:
                for pred in predictions:db.prediction_put(pred)
                try:
                    levels,meta=fetch_ecb()
                    offset=0
                    while True:
                        page=db.prediction_list(500,offset)
                        for pred in page:
                            if len(db.outcome_list(pred["prediction_id"]))==3:continue
                            for outcome in F.outcomes(pred,levels,meta["fetched"]):
                                outcome["source_sha256"]=meta["sha256"]
                                db.outcome_put(outcome)
                        if len(page)<500:break
                        offset+=500
                except Exception as exc:
                    print("Outcome collection failed:",type(exc).__name__)
                    raise
            print("Execution mode:","dry_run" if dry else "manual_recovery" if manual else "scheduled")
            print("Durable report verified:",bool(db and db.scheduled_read(slot["id"])))
            print("Research model records:",len(predictions))
            print("Source coverage:",p.get("quality",{}).get("status","UNASSESSED"))
            if slot["slot"]=="us_premarket":
                completed=datetime.fromisoformat(p["completed_utc"]).astimezone(S.NY)
                print("Completed before US open:",(completed.hour,completed.minute)<(9,30))
            print("Report completed; component failures:",len(p["errors"]),"; currency rows:",len(p.get("currency",{}).get("scores",[])))
            if dry and not S.report_usable(p):raise RuntimeError("No usable reference rate data")
    finally:
        if db:db.close()
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("Report run failed:",type(e).__name__)
        raise SystemExit(1)
