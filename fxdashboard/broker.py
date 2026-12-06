"""Safe broker diagnostics. Never display raw response bodies, headers or secrets."""
from __future__ import annotations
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
}

def safe_broker_error(exc):
    if isinstance(exc,BrokerConfigurationError):
        return str(exc)
    if isinstance(exc,requests.HTTPError) and exc.response is not None:
        status=exc.response.status_code
        code=None
        try:
            candidate=exc.response.json().get("errorCode")
            if isinstance(candidate,str) and candidate in SAFE_CODES:
                code=candidate
        except (ValueError,AttributeError):
            pass
        advice=SAFE_CODES.get(code)
        if not advice:
            advice={400:"Check the identifier, custom API-key password and encryption setting.",
                    401:"Check the demo API key, identifier and custom API-key password.",
                    403:"Check API key permissions, activation and account status.",
                    429:"Rate limit reached. Avoid repeated requests."}.get(status,"Check broker service availability.")
        return f"Capital.com demo API — HTTP {status}"+(f" ({code})" if code else "")+". "+advice
    if isinstance(exc,requests.Timeout):
        return "Capital.com demo API timed out. Check connectivity or retry later."
    if isinstance(exc,requests.ConnectionError):
        return "Could not connect to the Capital.com demo API."
    return "Capital.com operation failed ("+type(exc).__name__+"). Check the demo credentials and service status."
