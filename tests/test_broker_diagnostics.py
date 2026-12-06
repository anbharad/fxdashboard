import requests
import pytest
from fxdashboard.broker import validate_credentials, safe_broker_error, BrokerConfigurationError

def response(status,body):
    r=requests.Response()
    r.status_code=status
    r._content=body.encode()
    return requests.HTTPError("sensitive raw response",response=r)

def test_broker_error_is_sanitized():
    msg=safe_broker_error(response(401,'{"errorCode":"error.invalid.api.key","password":"SECRET"}'))
    assert "HTTP 401" in msg and "error.invalid.api.key" in msg
    assert "SECRET" not in msg and "sensitive raw response" not in msg

def test_unknown_code_is_not_echoed():
    msg=safe_broker_error(response(403,'{"errorCode":"arbitrary-secret"}'))
    assert "HTTP 403" in msg and "arbitrary-secret" not in msg

def test_demo_configuration_and_missing_values():
    c=dict(api_key="test-key",identifier="test@example.com",password="test-password",demo=True)
    assert validate_credentials(c)==c
    with pytest.raises(BrokerConfigurationError):
        validate_credentials(dict(c,demo=False))
    with pytest.raises(BrokerConfigurationError):
        validate_credentials(dict(c,demo=False,allow_live_readonly="true"))
    with pytest.raises(BrokerConfigurationError):
        validate_credentials(dict(c,demo="false"))
    live=dict(c,demo=False,allow_live_readonly=True)
    assert validate_credentials(live)==live
    with pytest.raises(BrokerConfigurationError):
        validate_credentials(dict(c,password=""))
    with pytest.raises(BrokerConfigurationError):
        validate_credentials(dict(c,encrypted="false"))

def test_key_probe_never_logs_in(monkeypatch):
    from fxdashboard.broker import demo_auth_probe
    from fxsignal.connectors import capital
    class Client:
        def __init__(self,*args,demo):
            assert demo is True
        def encryption_key(self):
            return {"encryptionKey":"fixture","timeStamp":123}
        def login(self,encrypted=False):
            raise AssertionError("Key-only probe must not log in")
    monkeypatch.setattr(capital,"CapitalClient",Client)
    c=dict(api_key="fixture",identifier="fixture@example.com",password="fixture",demo=True)
    rows=demo_auth_probe(c,encrypted=False)
    assert len(rows)==1 and rows[0]["status"]=="PASS"

def test_probe_session_method_and_sanitized_failure(monkeypatch):
    from fxdashboard.broker import demo_auth_probe
    from fxsignal.connectors import capital
    attempts=[]
    class Client:
        def __init__(self,*args,demo):
            assert demo is True
        def encryption_key(self):
            return {"encryptionKey":"fixture","timeStamp":123}
        def login(self,encrypted=False):
            attempts.append(encrypted)
            if not encrypted: raise response(401,'{"errorCode":"unknown-secret"}')
    monkeypatch.setattr(capital,"CapitalClient",Client)
    c=dict(api_key="fixture",identifier="fixture@example.com",password="fixture",demo=True)
    rows=demo_auth_probe(c,encrypted=False,check_session=True)
    assert rows[-1]["status"]=="FAIL" and "HTTP 401" in rows[-1]["detail"]
    assert "unknown-secret" not in str(rows)
    rows=demo_auth_probe(c,encrypted=True,check_session=True)
    assert rows[-1]["status"]=="PASS" and attempts==[False,True]

def test_probe_key_failure_stops_before_session(monkeypatch):
    from fxdashboard.broker import demo_auth_probe
    from fxsignal.connectors import capital
    class Client:
        def __init__(self,*args,demo): pass
        def encryption_key(self): raise response(401,'{}')
        def login(self,encrypted=False): pytest.fail("No login after failed key probe")
    monkeypatch.setattr(capital,"CapitalClient",Client)
    rows=demo_auth_probe(dict(api_key="key",identifier="email",password="pw"),encrypted=False,check_session=True)
    assert len(rows)==1 and rows[0]["status"]=="FAIL"


def test_capital_shaped_unknown_code_is_shown_but_other_strings_hidden():
    msg=safe_broker_error(response(401,'{"errorCode":"error.invalid.session.token"}'))
    assert "HTTP 401" in msg and "error.invalid.session.token" in msg
    for bad in ("error.invalid details","error.x@y.com","error."+"a"*80,"Error.Invalid","mypassword123"):
        assert bad not in safe_broker_error(response(401,'{"errorCode":"%s"}'%bad))


def test_no_code_reports_shape_only():
    msg=safe_broker_error(response(401,'{"status":"FAILED","message":"secret detail for mr@x.com"}'))
    assert "no Capital.com error code" in msg and "status, message" in msg
    assert "secret detail" not in msg and "mr@x.com" not in msg
    msg=safe_broker_error(response(401,''))
    assert "non-JSON response" in msg and "0 bytes" in msg


def test_camelcase_capital_codes_are_shown():
    for code in ("error.invalid.apiKey","error.security.API-key.invalid","error.null.accountId"):
        assert code in safe_broker_error(response(401,'{"errorCode":"%s"}'%code))


def test_live_readonly_probe_uses_live_server_and_allowlist_blocks_orders():
    from fxsignal.connectors.capital import CapitalClient, OrderEndpointBlocked, LIVE
    cl=CapitalClient("k","id","pw",demo=False)
    assert cl.base==LIVE
    for m,p in (("POST","/api/v1/positions"),("POST","/api/v1/workingorders"),("GET","/api/v1/accounts"),("DELETE","/api/v1/positions/1")):
        with pytest.raises(OrderEndpointBlocked):
            cl._request(m,p)


def test_probe_passes_demo_flag_through(monkeypatch):
    from fxdashboard.broker import demo_auth_probe
    from fxsignal.connectors import capital
    seen=[]
    class Client:
        def __init__(self,*args,demo):
            seen.append(demo)
        def encryption_key(self):
            return {"encryptionKey":"fixture","timeStamp":123}
    monkeypatch.setattr(capital,"CapitalClient",Client)
    rows=demo_auth_probe(dict(api_key="k",identifier="e",password="p",demo=False,allow_live_readonly=True),encrypted=False)
    assert seen==[False] and rows[0]["status"]=="PASS" and "LIVE" in rows[0]["detail"]
