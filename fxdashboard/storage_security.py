"""Protect only application-owned PostgreSQL tables, without deleting data."""
TABLES=("fx_schema","fx_research_snapshots","fx_scheduled_reports","fx_forward_predictions","fx_forward_outcomes")
def protect(cursor):
    # Fixed identifier allowlist; never accept table names from callers.
    cursor.execute("SELECT current_schema()")
    schema=cursor.fetchone()[0]
    from psycopg import sql
    cursor.execute("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated')")
    roles=[r[0] for r in cursor.fetchall()]
    for table in TABLES:
        ident=sql.Identifier(schema,table)
        cursor.execute(sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(ident))
        cursor.execute(sql.SQL("REVOKE ALL ON TABLE {} FROM PUBLIC").format(ident))
        for role in roles:
            cursor.execute(sql.SQL("REVOKE ALL ON TABLE {} FROM {}").format(ident,sql.Identifier(role)))
        cursor.execute("SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass(%s)",(ident.as_string(cursor),))
        if cursor.fetchone()!=(True,):raise RuntimeError("Archive row security not enabled")
        for role in roles:
            for privilege in ("SELECT","INSERT","UPDATE","DELETE","TRUNCATE","REFERENCES","TRIGGER"):
                cursor.execute("SELECT has_table_privilege(%s,%s,%s)",(role,ident.as_string(cursor),privilege))
                if cursor.fetchone()[0]:raise RuntimeError("Archive role access remains")

def verify(cursor):
    """Read-only check on every hosted application connection before archive access."""
    cursor.execute("SELECT current_schema()")
    schema=cursor.fetchone()[0]
    from psycopg import sql
    cursor.execute("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated')")
    roles=[r[0] for r in cursor.fetchall()]
    for table in TABLES:
        ident=sql.Identifier(schema,table).as_string(cursor)
        cursor.execute("SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass(%s)",(ident,))
        if cursor.fetchone()!=(True,):raise RuntimeError("Archive security verification failed")
        cursor.execute("SELECT EXISTS (SELECT 1 FROM pg_class c CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) a WHERE c.oid=to_regclass(%s) AND a.grantee=0)",(ident,))
        if cursor.fetchone()[0]:raise RuntimeError("Public archive grant remains")
        for role in roles:
            for privilege in ("SELECT","INSERT","UPDATE","DELETE","TRUNCATE","REFERENCES","TRIGGER"):
                cursor.execute("SELECT has_table_privilege(%s,%s,%s)",(role,ident,privilege))
                if cursor.fetchone()[0]:raise RuntimeError("Archive role access remains")
    return True
