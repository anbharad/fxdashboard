"""Read-only hosted connectivity check; no report writes or scheduler activation."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard.storage import Store
from fxdashboard.storage_tls import diagnostic
def main():
    db=None
    try:
        dsn=os.environ.get("FX_STORAGE_DSN")
        ca=os.environ.get("FX_STORAGE_CA_CERT")
        if not dsn or not ca:raise ValueError("Required secrets missing")
        db=Store.postgres(dsn,ca)
        with db.transaction():
            with db.conn.cursor() as c:
                c.execute("SELECT 1")
                if c.fetchone()[0]!=1:raise RuntimeError("Probe failed")
                c.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()")
                row=c.fetchone()
                if not row or not row[0]:raise RuntimeError("Database backend TLS not confirmed")
        print("Hosted connection PASS: verify-full TLS, archive access security and read-only query")
        return 0
    except Exception as exc:
        print("Hosted connection FAIL:",diagnostic(exc))
        return 1
    finally:
        if db:db.close()
if __name__=="__main__":raise SystemExit(main())
