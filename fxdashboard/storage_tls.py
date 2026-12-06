"""Certificate-verified PostgreSQL connections and non-secret diagnostic categories."""
import os
import tempfile
from pathlib import Path
import psycopg
from cryptography import x509

class StorageConfigurationError(ValueError):
    pass

def connect(dsn,ca_certificate=None):
    if not isinstance(dsn,str) or not dsn.strip():
        raise StorageConfigurationError("Missing connection configuration")
    options={"sslmode":"verify-full","connect_timeout":8}
    if not ca_certificate:
        # Keep libpq default trust or an explicitly configured DSN trust path.
        return psycopg.connect(dsn,**options)
    if not isinstance(ca_certificate,str) or len(ca_certificate)>65536:
        raise StorageConfigurationError("Invalid CA certificate format")
    pem=ca_certificate.strip().encode("ascii",errors="replace")+b"\n"
    try:
        certificates=x509.load_pem_x509_certificates(pem)
        if not certificates:raise ValueError("Empty certificate bundle")
    except ValueError:
        raise StorageConfigurationError("Invalid PEM CA certificate") from None
    # Private, unique directory per connection. libpq consumes CA during handshake.
    with tempfile.TemporaryDirectory(prefix="fx-ca-") as directory:
        path=Path(directory)/"root.crt"
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as stream:stream.write(pem)
        return psycopg.connect(dsn,**options,sslrootcert=str(path))

def diagnostic(exc):
    """Return only fixed messages. Never echo connection exceptions or configuration."""
    if isinstance(exc,StorageConfigurationError):
        return "Invalid database configuration or PEM certificate. Check storage secrets."
    state=getattr(exc,"sqlstate",None)
    if state=="28P01" or state=="28000":return "Database authentication rejected. Check pooler username and database password."
    if state=="42501":return "Database permissions insufficient for requested operation."
    if state=="3D000":return "Configured database does not exist."
    if isinstance(exc,psycopg.OperationalError):
        msg=str(exc).lower()
        if any(x in msg for x in ("certificate","ssl error","sslmode","tls","root.crt")):
            return "TLS verification failed. Check CA certificate, server hostname and connection URI."
        if any(x in msg for x in ("password authentication","tenant or user not found","authentication failed")):
            return "Database authentication rejected. Check pooler username and database password."
        if any(x in msg for x in ("timeout","timed out","could not translate host","network is unreachable","connection refused")):
            return "Database network connection failed. Check session pooler hostname, port and availability."
    return "Database operation failed. Check configuration and permissions; sensitive details suppressed."
