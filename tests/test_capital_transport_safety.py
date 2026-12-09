import pytest
from fxsignal.connectors.capital import CapitalClient,OrderEndpointBlocked

def test_redirect_refused(monkeypatch):
    client=CapitalClient("fixture","fixture","fixture")
    class Response:status_code=302
    def request(*args,**kw):
        assert kw["allow_redirects"] is False
        return Response()
    monkeypatch.setattr("fxsignal.connectors.capital.requests.request",request)
    with pytest.raises(OrderEndpointBlocked):client.market("EUR/USD")

@pytest.mark.parametrize("path",["/api/v1/markets/../positions","/api/v1/markets/%2e%2e/positions"])
def test_path_escape_refused(path):
    client=CapitalClient("fixture","fixture","fixture")
    with pytest.raises(OrderEndpointBlocked):client._request("GET",path)

def test_relogin_retains_encryption(monkeypatch):
    client=CapitalClient("fixture","fixture","fixture")
    client._encrypted_login=True
    class Unauthorized:status_code=401
    class Success:status_code=200
    responses=iter([Unauthorized(),Success()])
    monkeypatch.setattr("fxsignal.connectors.capital.requests.request",lambda *a,**kw:next(responses))
    def login(encrypted=False):assert encrypted is True
    monkeypatch.setattr(client,"login",login)
    assert client._request("GET","/api/v1/ping").status_code==200
