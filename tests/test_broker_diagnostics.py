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
        validate_credentials(dict(c,password=""))
    with pytest.raises(BrokerConfigurationError):
        validate_credentials(dict(c,encrypted="false"))
