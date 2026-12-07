"""Synthetic CI-only logical recovery rehearsal. No hosted credentials or artifacts."""
import os
import subprocess
import tempfile
from pathlib import Path
import psycopg
from fxdashboard.storage import Store
from fxdashboard.storage_security import verify
TABLES=("fx_schema","fx_research_snapshots","fx_scheduled_reports","fx_forward_predictions","fx_forward_outcomes")
def snapshot(db):
    result={}
    with db.transaction():
        with db.conn.cursor() as c:
            verify(c)
            for table in TABLES:
                c.execute("SELECT * FROM "+table+" ORDER BY 1,2" if table!="fx_schema" else "SELECT * FROM fx_schema ORDER BY 1")
                result[table]=sorted(c.fetchall())
                if table!="fx_schema":
                    c.execute("SELECT content_sha256,payload FROM "+table)
                    for row in c.fetchall():Store.checked_payload(row)
    return result
def rehearse(db):
    if os.environ.get("FX_ISOLATED_CI")!="true":raise RuntimeError("Isolated CI only")
    if db.conn.info.host!="127.0.0.1" or db.conn.info.dbname!="fx_ci" or db.conn.info.user!="fx_ci":raise RuntimeError("Unexpected test database")
    # Include a manual archive record so all payload tables are exercised.
    from datetime import datetime,timezone
    db.put("daily_report",datetime.now(timezone.utc),{"fixture":"recovery"})
    source=snapshot(db)
    env={**os.environ,"PGPASSWORD":"fx_ci","PGSSLMODE":"disable"}
    service=os.environ["FX_CI_POSTGRES_CONTAINER"]
    if not service or any(c not in "0123456789abcdef" for c in service):raise RuntimeError("Invalid CI container ID")
    args=["docker","exec","-i",service]
    cli=["-h","127.0.0.1","-p","5432","-U","fx_ci"]
    with tempfile.TemporaryDirectory() as d:
        path=str(Path(d)/"synthetic.dump")
        with open(path,"wb") as out:
            subprocess.run([*args,"pg_dump",*cli,"-Fc","fx_ci"],stdout=out,env=env,check=True,timeout=60)
        subprocess.run([*args,"createdb",*cli,"fx_restore_ci"],env=env,check=True,timeout=30)
        try:
            with open(path,"rb") as inp:
                subprocess.run([*args,"pg_restore",*cli,"--exit-on-error","-d","fx_restore_ci"],stdin=inp,env=env,check=True,timeout=60)
            restored=Store(psycopg.connect(host="127.0.0.1",port=5432,dbname="fx_restore_ci",user="fx_ci",password="fx_ci",sslmode="disable"),True)
            try:
                assert snapshot(restored)==source
                assert len(restored.prediction_list())==3
                assert sum(len(restored.outcome_list(p["prediction_id"])) for p in restored.prediction_list())==9
                assert len(restored.scheduled_list())==1
                assert len(restored.list("daily_report"))==1
            finally:restored.close()
        finally:subprocess.run([*args,"dropdb",*cli,"fx_restore_ci"],env=env,check=True,timeout=30)
    print("Isolated PostgreSQL recovery PASS: all five tables, exact rows, hashes, RLS and permissions")
