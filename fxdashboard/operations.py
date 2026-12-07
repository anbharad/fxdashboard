"""Read-only operational diagnostics; never create synthetic production reports."""
from datetime import datetime,timedelta
from fxdashboard import scheduled as S
def report_health(db,now,days=7):
    rows=[]
    for slot in S.expected_slots(now,days):
        report=db.scheduled_read(slot["id"])
        target=datetime.fromisoformat(slot["target_utc"])
        deadline=target+timedelta(minutes=30 if slot["slot"]=="us_premarket" else 60)
        status=S.timing_status(slot,report["completed_utc"]) if report else "PENDING" if now<deadline else "MISSING"
        rows.append({"slot":slot["id"],"target_utc":slot["target_utc"],"status":status,
                     "completed_utc":report["completed_utc"] if report else None,
                     "execution_origin":report.get("execution_origin","legacy_unknown") if report else None,
                     "source_quality":report.get("quality",{}).get("status","UNASSESSED") if report else None})
    return rows
def integrity_counts(db):
    from fxdashboard.storage import Store
    tables=("fx_research_snapshots","fx_scheduled_reports","fx_forward_predictions","fx_forward_outcomes")
    counts={}
    with db.transaction():
        with db.conn.cursor() as c:
            for table in tables:
                c.execute("SELECT content_sha256,payload FROM "+table)
                n=0
                while True:
                    rows=c.fetchmany(100)
                    if not rows:break
                    for row in rows:Store.checked_payload(row);n+=1
                counts[table]=n
    return {"status":"VERIFIED","counts":counts,"notice":"Integrity scan only; not a backup or restore test."}
