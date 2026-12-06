"""Safe broker diagnostics. Never display raw response bodies, headers or secrets."""
from __future__ import annotations
import re
import requests

class BrokerConfigurationError(ValueError):
    pass

def validate_credentials(c):
    missing=[k for k in ("api_key","identifier","password") if not isinstance(c.get(k),str) or not c[k].strip()]
    if missing:
        raise BrokerConfigurationError("Missing or empty Capital.com secret fields: "+", ".join(missing))
    if c.get("demo",True) is not True:
        raise BrokerConfigurationError("This application requires demo = true. Live accounts are disabled.")
    if not isinstance(c.get("encrypted",False),bool):
        raise BrokerConfigurationError("Set encrypted = true or false (TOML boolean, without quotation marks).")
    if any(c[k]!=c[k].strip() for k in ("api_key","identifier","password")):
        raise BrokerConfigurationError("A credential has leading/trailing whitespace. Check the original values in Streamlit Secrets.")
    return c

SAFE_CODES = {
    "error.invalid.api.key": "Check the API key belongs to the DEMO environment, is enabled and has not expired.",
    "error.invalid.details": "Check the login identifier and custom API-key password (not the normal account password).",
    "error.invalid.credentials": "Check the login identifier and custom API-key password.",
    "error.invalid.password": "Check the custom API-key password and encrypted setting.",
    "error.invalid.encryption.key": "Check the encryption setting; obtain a fresh encryption key.",
    "error.invalid.encrypted.password": "Check the encryption setting and API-key password.",
    "error.security.api.key.invalid": "Check the demo API key and its validity.",
    "error.security.invalid-details": "Check the login identifier and custom API-key password.",
    "error.too.many.requests": "Rate limit reached; avoid repeated login attempts.",
    "error.null.api.key": "The API key header was empty. Check api_key in Secrets.",
    "error.null.identifier": "The identifier was empty. Use your Capital.com login email.",
    "error.null.password": "The password was empty. Use the custom API-key password.",
}
# Capital.com error codes are short dotted identifiers (e.g. error.invalid.details). Codes in this strict shape carry
# no user data and are shown even if not listed above; anything else stays hidden.
_CODE_RE = re.compile(r"^error(\.[a-z0-9]+(?:[-_][a-z0-9]+)*){1,6}$")


def _displayable_code(candidate):
    return isinstance(candidate, str) and len(candidate) <= 64 and bool(_CODE_RE.fullmatch(candidate))

def safe_broker_error(exc):
    if isinstance(exc,BrokerConfigurationError):
        return str(exc)
    if isinstance(exc,requests.HTTPError) and exc.response is not None:
        status=exc.response.status_code
        code=None
        shape=""
        try:
            body=exc.response.json()
            candidate=body.get("errorCode") if isinstance(body,dict) else None
            if isinstance(candidate,str) and (candidate in SAFE_CODES or _displayable_code(candidate)):
                code=candidate
            elif isinstance(body,dict):
                keys=[k for k in body if isinstance(k,str) and re.fullmatch(r"[A-Za-z_]{1,30}",k)][:5]
                shape=(" [response had no Capital.com error code" + (f"; JSON fields: {', '.join(keys)}" if keys else "; empty JSON")
                       + ("; errorCode present but not in Capital.com format" if candidate is not None else "") + "]")
            else:
                shape=" [response JSON was not an object]"
        except (ValueError,AttributeError):
            ctype=(exc.response.headers.get("Content-Type") or "none").split(";")[0].strip()[:40]
            n=len(exc.response.content or b"")
            shape=f" [non-JSON response: content-type {ctype}, {n} bytes]"
        advice=SAFE_CODES.get(code)
        if not advice:
            advice={400:"Check the identifier, custom API-key password and encryption setting.",
                    401:"Check the demo API key, identifier and custom API-key password.",
                    403:"Check API key permissions, activation and account status.",
                    429:"Rate limit reached. Avoid repeated requests."}.get(status,"Check broker service availability.")
        return f"Capital.com demo API — HTTP {status}"+(f" ({code})" if code else "")+". "+advice+shape
    if isinstance(exc,requests.Timeout):
        return "Capital.com demo API timed out. Check connectivity or retry later."
    if isinstance(exc,requests.ConnectionError):
        return "Could not connect to the Capital.com demo API."
    return "Capital.com operation failed ("+type(exc).__name__+"). Check the demo credentials and service status."

def demo_auth_probe(credentials, *, encrypted, check_session=False):
    """Explicit, demo-only probe. Key check alone does not authenticate a session."""
    from fxsignal.connectors.capital import CapitalClient
    c=validate_credentials(credentials)
    client=CapitalClient(c["api_key"],c["identifier"],c["password"],demo=True)
    rows=[]
    try:
        result=client.encryption_key()
        if not isinstance(result,dict) or not result.get("encryptionKey") or result.get("timeStamp") is None:
            rows.append({"check":"API key / encryption endpoint","status":"UNEXPECTED RESPONSE","detail":"Expected encryption metadata missing."})
            return rows
        rows.append({"check":"API key / encryption endpoint","status":"PASS","detail":"Demo endpoint returned encryption metadata. This does not verify the identifier or password."})
    except Exception as exc:
        rows.append({"check":"API key / encryption endpoint","status":"FAIL","detail":safe_broker_error(exc)})
        return rows
    if check_session:
        try:
            client.login(encrypted=encrypted)
            rows.append({"check":"Session login ("+("encrypted" if encrypted else "plain")+")","status":"PASS","detail":"Session accepted. Use this authentication method for market data."})
        except Exception as exc:
            rows.append({"check":"Session login ("+("encrypted" if encrypted else "plain")+")","status":"FAIL","detail":safe_broker_error(exc)})
    return rows
