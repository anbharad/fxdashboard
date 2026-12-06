from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
import pytest
import psycopg
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fxdashboard.storage_tls import connect,diagnostic,StorageConfigurationError

def certificate():
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Test CA")])
    now=datetime.now(timezone.utc)
    return (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(days=1))
        .not_valid_after(now+timedelta(days=1)).sign(key,hashes.SHA256()).public_bytes(serialization.Encoding.PEM).decode())

def test_certificate_lifecycle():
    pem=certificate();paths=[]
    def mock(dsn,**kw):
        assert kw["sslmode"]=="verify-full"
        p=Path(kw["sslrootcert"]);paths.append(p)
        assert p.read_text()==pem
        assert p.stat().st_mode & 0o077==0
        return "connection"
    with patch("psycopg.connect",side_effect=mock):
        assert connect("test",pem)=="connection"
    assert not paths[0].exists()

def test_invalid_certificate_no_network():
    with patch("psycopg.connect") as mock:
        with pytest.raises(StorageConfigurationError):connect("test","bad certificate")
        mock.assert_not_called()

def test_default_trust_keeps_verify_full():
    with patch("psycopg.connect") as mock:
        connect("test")
        assert mock.call_args.kwargs["sslmode"]=="verify-full"

def test_no_secret_diagnostic():
    assert "secret" not in diagnostic(psycopg.OperationalError("password authentication failed secret")).lower()
