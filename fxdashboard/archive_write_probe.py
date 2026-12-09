"""Explicit rollback-only database write probe; never persists a synthetic macro snapshot."""
import uuid
from datetime import datetime,timezone
from hashlib import sha256
from fxdashboard.storage import canonical,SCHEMA_VERSION

def write_probe(db):
    ident="acceptance-"+uuid.uuid4().hex
    stamp=datetime.now(timezone.utc).isoformat()
    body=canonical({"kind":"ROLLBACK_ONLY_ACCEPTANCE","observed_utc":stamp})
    digest=sha256(body.encode()).hexdigest()
    c=db.conn.cursor()
    try:
        c.execute(db.sql("INSERT INTO fx_research_snapshots VALUES (?,?,?,?,?,?,?)"),
                  (ident,"entry_macro_snapshot",stamp,stamp,SCHEMA_VERSION,digest,body))
        c.execute(db.sql("SELECT content_sha256,payload FROM fx_research_snapshots WHERE id=?"),(ident,))
        if tuple(c.fetchone())!=(digest,body):raise ValueError("Write roundtrip mismatch")
    finally:
        c.close()
        db.conn.rollback()
    with db.transaction():
        c=db.conn.cursor()
        try:
            c.execute(db.sql("SELECT id FROM fx_research_snapshots WHERE id=?"),(ident,))
            if c.fetchone() is not None:raise ValueError("Rollback failed")
        finally:c.close()
    return {"status":"PASS","scope":"INSERT_READ_ROLLBACK","durable_commit_verified":False,"observed_utc":stamp}
