"""Isolated CI-only PostgreSQL acceptance fixture. Never point at a hosted database."""
import sys,os
from pathlib import Path
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from hashlib import sha256
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import psycopg
from fxdashboard.storage import Store,canonical
from fxdashboard import forward as F,performance as P
from fxsignal.intelligence import CCY

def main():
    if os.environ.get("FX_ISOLATED_CI")!="true":raise RuntimeError("Isolated CI fixture only")
    # Explicit local-only connection; TLS is tested independently in hosted acceptance.
    conn=psycopg.connect(host="127.0.0.1",port=5432,dbname="fx_ci",user="fx_ci",password="fx_ci",sslmode="disable")
    db=Store(conn,True)
    try:
        with db.transaction():
            with db.conn.cursor() as c:
                c.execute("CREATE ROLE anon NOLOGIN")
                c.execute("CREATE ROLE authenticated NOLOGIN")
        db.init()
        with db.transaction():
            with db.conn.cursor() as c:
                c.execute("GRANT SELECT ON fx_scheduled_reports TO anon")
        db.init()
        with db.transaction():
            with db.conn.cursor() as c:
                c.execute("SELECT has_table_privilege('anon','fx_scheduled_reports','SELECT')")
                assert c.fetchone()==(False,)
                c.execute("SELECT relrowsecurity FROM pg_class WHERE oid='fx_scheduled_reports'::regclass")
                assert c.fetchone()==(True,)
        print("Isolated archive security PASS: RLS and anonymous grant removal")
        now=datetime.now(timezone.utc)
        stamp=(now-timedelta(days=40)).isoformat()
        d=(now-timedelta(days=41)).date().isoformat()
        report={"report_id":d+":eu_morning","slot":{"slot":"eu_morning","local_date":d},
                "completed_utc":stamp,"currency":{"snapshot_utc":stamp,"price_date":d,
                "scores":[{"currency":c,"CB":i/10,"2Y":i/10,"INF":i/10,"GRO":i/10,"PRICE":i/10,"RSK":i/10,"POS":i/10}
                          for i,c in enumerate(CCY)]}}
        assert db.scheduled_put(report["report_id"],report)
        assert not db.scheduled_put(report["report_id"],report)
        assert db.scheduled_read(report["report_id"])==report
        preds=F.predictions(report);assert len(preds)==3
        for p in preds:
            assert db.prediction_put(p)
            assert not db.prediction_put(p)
        actual=db.prediction_list()
        assert len(actual)==3
        assert all(datetime.fromisoformat(p["recorded_utc"])>=now for p in actual)
        # Test fixture only: age synthetic predictions in isolated database to simulate matured intervals.
        # This is deliberately unavailable in production application code.
        recorded=(now-timedelta(days=39)).isoformat()
        for p in actual:
            p["recorded_utc"]=recorded
            body=canonical(p)
            with db.transaction():
                with db.conn.cursor() as c:
                    c.execute("UPDATE fx_forward_predictions SET recorded_utc=%s, content_sha256=%s,payload=%s WHERE prediction_id=%s",
                              (recorded,sha256(body.encode()).hexdigest(),body,p["prediction_id"]))
        cutoff=pd.Timestamp(datetime.fromisoformat(recorded).astimezone(ZoneInfo("Europe/Berlin")).date())
        idx=pd.bdate_range(cutoff+pd.Timedelta(days=1),periods=24)
        levels=pd.DataFrame({c:[i*j/10000 for j in range(len(idx))] for i,c in enumerate(CCY)},index=idx)
        for p in db.prediction_list():
            rows=F.outcomes(p,levels,now.isoformat())
            assert len(rows)==3
            for o in rows:
                assert db.outcome_put(o)
                assert not db.outcome_put(o)
            assert len(db.outcome_list(p["prediction_id"]))==3
        result=P.load(db)
        assert result["prediction_count"]==3 and len(result["rows"])==9
        assert all(r["matured"]==1 and abs(r["mean_rank_ic"]-1)<1e-10 and r["status"]=="INSUFFICIENT_SAMPLE" for r in result["rows"])
        # Synthetic macro archive roundtrip; no hosted credentials or live market data.
        from fxdashboard.macro_archive import persist,restore
        from fxdashboard.macro_snapshot import Snapshot
        from fxdashboard.entry_workflow import synthetic_macro
        t=pd.Timestamp("2026-02-10T05:10:00Z")
        snap=Snapshot(t,t+pd.Timedelta(minutes=2),synthetic_macro(),[])
        ident,inserted=persist(db,snap)
        assert inserted and persist(db,snap)==(ident,False)
        restored=restore(db.read(ident),t+pd.Timedelta(hours=2))
        assert restored.macro.currencies["EUR"].y2_change_20d_bp.value==20
        print("Isolated macro archive PASS: roundtrip and duplicate prevention")
        # Rehearse a real logical backup/restore on the isolated CI server only.
        from tools.check_postgres_recovery import rehearse
        rehearse(db)
        # Tampering must be detected.
        with db.transaction():
            with db.conn.cursor() as c:
                c.execute("UPDATE fx_forward_predictions SET payload='{}' WHERE prediction_id=%s",(actual[0]["prediction_id"],))
        try:db.prediction_list()
        except ValueError:pass
        else:raise AssertionError("Tampered payload not detected")
        print("Isolated PostgreSQL pipeline PASS: report, 3 models, 9 outcomes, 9 metrics, duplicate prevention, tamper detection")
    finally:db.close()
if __name__=="__main__":main()
