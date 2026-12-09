"""Append-only research snapshots. SQLite for local tests; optional PostgreSQL for durable deployment.
No credentials, account data, or raw provider payloads should be included.
"""
from __future__ import annotations
import json
import sqlite3
from datetime import datetime,timezone
from hashlib import sha256
from contextlib import contextmanager
import math
SCHEMA_VERSION=1
KINDS={"macro_observations","currency_snapshot","daily_report","cb_evidence","calendar","news_metadata","intermarket_context","entry_macro_snapshot","entry_research_review","paper_trade_observation"}
MAX_PAYLOAD=2_000_000

def canonical(payload):
    return json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def timestamp(v):
    t=datetime.fromisoformat(str(v).replace("Z","+00:00"))
    if t.tzinfo is None:raise ValueError("Timezone-aware timestamp required")
    return t.astimezone(timezone.utc).isoformat()

class Store:
    def __init__(self,connection,postgres=False):
        self.conn=connection;self.postgres=postgres
    @classmethod
    def sqlite(cls,path):
        conn=sqlite3.connect(path,timeout=10)
        conn.execute("PRAGMA foreign_keys=ON")
        return cls(conn)
    @classmethod
    def postgres(cls,dsn,ca_certificate=None,*,initialize=False):
        from fxdashboard.storage_tls import connect
        db=cls(connect(dsn,ca_certificate),True)
        try:
            if initialize:db.init()
            else:
                from fxdashboard.storage_security import verify
                with db.transaction():
                    with db.conn.cursor() as c:verify(c)
            return db
        except BaseException:
            db.close();raise
    def close(self):self.conn.close()
    def sql(self,s):return s.replace("?","%s") if self.postgres else s
    @contextmanager
    def transaction(self):
        try:
            yield
            self.conn.commit()
        except BaseException:
            self.conn.rollback()
            raise
    def init(self):
        with self.transaction():
            c=self.conn.cursor()
            c.execute("CREATE TABLE IF NOT EXISTS fx_schema (version INTEGER PRIMARY KEY)")
            c.execute("SELECT version FROM fx_schema")
            versions=[r[0] for r in c.fetchall()]
            if versions and versions!=[SCHEMA_VERSION]:raise ValueError("Unsupported database schema version")
            if not versions:c.execute(self.sql("INSERT INTO fx_schema(version) VALUES (?) ON CONFLICT DO NOTHING"),(SCHEMA_VERSION,))
            c.execute("""CREATE TABLE IF NOT EXISTS fx_research_snapshots (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, asof_utc TEXT NOT NULL,
                recorded_utc TEXT NOT NULL, schema_version INTEGER NOT NULL,
                content_sha256 TEXT NOT NULL, payload TEXT NOT NULL)""")
            c.execute("CREATE INDEX IF NOT EXISTS fx_snapshot_kind_time ON fx_research_snapshots(kind,asof_utc)")
            c.execute("""CREATE TABLE IF NOT EXISTS fx_scheduled_reports (
                slot_id TEXT PRIMARY KEY, completed_utc TEXT NOT NULL,
                content_sha256 TEXT NOT NULL, payload TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS fx_forward_predictions (
                prediction_id TEXT PRIMARY KEY, recorded_utc TEXT NOT NULL,
                content_sha256 TEXT NOT NULL, payload TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS fx_forward_outcomes (
                prediction_id TEXT NOT NULL, horizon INTEGER NOT NULL,
                content_sha256 TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(prediction_id,horizon),
                FOREIGN KEY(prediction_id) REFERENCES fx_forward_predictions(prediction_id))""")
            if self.postgres:
                from fxdashboard.storage_security import protect,verify
                protect(c);verify(c)
            c.close()
    def prediction_put(self,p):
        p=dict(p)
        if "recorded_utc" in p:raise ValueError("Caller cannot backdate prediction")
        now=datetime.now(timezone.utc).isoformat()
        if timestamp(p["report_completed_utc"])>now:raise ValueError("Future report")
        p["recorded_utc"]=now
        body=canonical(p)
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("INSERT INTO fx_forward_predictions VALUES (?,?,?,?) ON CONFLICT DO NOTHING"),
                      (p["prediction_id"],now,sha256(body.encode()).hexdigest(),body))
            inserted=c.rowcount==1;c.close()
        return inserted
    def prediction_list(self,limit=500,offset=0):
        if not 1<=limit<=500 or offset<0:raise ValueError("Invalid page")
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("SELECT content_sha256,payload FROM fx_forward_predictions ORDER BY recorded_utc DESC,prediction_id LIMIT ? OFFSET ?"),(limit,offset))
            rows=c.fetchall();c.close()
        return [self.checked_payload(r) for r in rows]
    @staticmethod
    def checked_payload(row):
        if sha256(row[1].encode()).hexdigest()!=row[0]:raise ValueError("Journal integrity mismatch")
        return json.loads(row[1])
    def outcome_put(self,p):
        if p["horizon"] not in (1,5,20):raise ValueError("Invalid horizon")
        body=canonical(p)
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("SELECT recorded_utc FROM fx_forward_predictions WHERE prediction_id=?"),(p["prediction_id"],))
            row=c.fetchone()
            if row is None:raise ValueError("Unknown prediction")
            from zoneinfo import ZoneInfo
            record_date=datetime.fromisoformat(row[0]).astimezone(ZoneInfo("Europe/Berlin")).date().isoformat()
            retrieved=datetime.fromisoformat(timestamp(p["retrieved_utc"]))
            from datetime import date
            anchor=date.fromisoformat(p["anchor_date"]);end=date.fromisoformat(p["end_date"])
            if not date.fromisoformat(record_date)<anchor<end<=retrieved.astimezone(ZoneInfo("Europe/Berlin")).date() or retrieved>datetime.now(timezone.utc):
                raise ValueError("Invalid outcome chronology")
            c.execute(self.sql("INSERT INTO fx_forward_outcomes VALUES (?,?,?,?) ON CONFLICT DO NOTHING"),
                      (p["prediction_id"],p["horizon"],sha256(body.encode()).hexdigest(),body))
            inserted=c.rowcount==1;c.close()
        return inserted
    def outcome_list(self,prediction_id):
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("SELECT content_sha256,payload FROM fx_forward_outcomes WHERE prediction_id=? ORDER BY horizon"),(prediction_id,))
            rows=c.fetchall();c.close()
        return [self.checked_payload(r) for r in rows]
    def scheduled_read(self,slot_id):
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("SELECT content_sha256,payload FROM fx_scheduled_reports WHERE slot_id=?"),(slot_id,))
            row=c.fetchone();c.close()
        if row is None:return None
        if sha256(row[1].encode()).hexdigest()!=row[0]:raise ValueError("Scheduled report integrity mismatch")
        return json.loads(row[1])
    def scheduled_put(self,slot_id,payload):
        if payload.get("report_id")!=slot_id:raise ValueError("Report ID mismatch")
        completed=timestamp(payload["completed_utc"])
        if completed>datetime.now(timezone.utc).isoformat():raise ValueError("Future report")
        body=canonical(payload)
        if len(body.encode())>MAX_PAYLOAD:raise ValueError("Report too large")
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("INSERT INTO fx_scheduled_reports VALUES (?,?,?,?) ON CONFLICT DO NOTHING"),
                      (slot_id,completed,sha256(body.encode()).hexdigest(),body))
            inserted=c.rowcount==1;c.close()
        return inserted
    def scheduled_list(self,limit=20):
        if not 1<=limit<=100:raise ValueError("Invalid limit")
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("SELECT slot_id,completed_utc FROM fx_scheduled_reports ORDER BY completed_utc DESC LIMIT ?"),(limit,))
            rows=[dict(zip(("slot_id","completed_utc"),r)) for r in c.fetchall()];c.close()
        return rows
    def put(self,kind,asof,payload):
        if kind not in KINDS:raise ValueError("Unknown snapshot kind")
        asof=timestamp(asof);now=datetime.now(timezone.utc).isoformat()
        if asof>now:raise ValueError("Future snapshot")
        body=canonical(payload)
        if len(body.encode("utf-8"))>MAX_PAYLOAD:raise ValueError("Snapshot exceeds size limit")
        digest=sha256(body.encode()).hexdigest()
        ident=sha256(canonical([SCHEMA_VERSION,kind,asof,digest]).encode()).hexdigest()
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("INSERT INTO fx_research_snapshots VALUES (?,?,?,?,?,?,?) ON CONFLICT DO NOTHING"),
                      (ident,kind,asof,now,SCHEMA_VERSION,digest,body))
            inserted=c.rowcount==1;c.close()
        return ident,inserted
    def list(self,kind,limit=50):
        if kind not in KINDS or not 1<=limit<=100:raise ValueError("Invalid query")
        with self.transaction():
            c=self.conn.cursor()
            c.execute(self.sql("SELECT id,kind,asof_utc,recorded_utc,content_sha256 FROM fx_research_snapshots WHERE kind=? ORDER BY asof_utc DESC,id LIMIT ?"),(kind,limit))
            rows=[dict(zip(("id","kind","asof_utc","recorded_utc","content_sha256"),r)) for r in c.fetchall()]
            c.close()
        return rows
    def read(self,ident):
        with self.transaction():
            c=self.conn.cursor();c.execute(self.sql("SELECT content_sha256,payload FROM fx_research_snapshots WHERE id=?"),(ident,))
            row=c.fetchone();c.close()
        if row is None:return None
        if sha256(row[1].encode()).hexdigest()!=row[0]:raise ValueError("Snapshot integrity mismatch")
        return json.loads(row[1])
