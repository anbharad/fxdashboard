from datetime import datetime, timezone, timedelta
from dataclasses import replace
from fxdashboard.source_resolver import Requirement, Observation, Candidate, resolve

NOW = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
REQ = Requirement("CHF_GOV_2Y", "percent", timedelta(days=3))
OBS = Observation(REQ.series, REQ.unit, -0.1, NOW-timedelta(days=1), NOW, "https://example.org/data")

def test_primary_preferred():
    def forbidden():
        raise AssertionError("Fallback should not run")
    value, audit = resolve(REQ, [Candidate("primary", True, lambda: OBS),
                                 Candidate("fallback", True, forbidden)], NOW)
    assert value == OBS and len(audit) == 1

def test_stale_primary_fallback():
    stale = replace(OBS, observed_at=NOW-timedelta(days=8))
    value, audit = resolve(REQ, [Candidate("primary", True, lambda: stale),
                                 Candidate("alternative", True, lambda: OBS)], NOW)
    assert value == OBS
    assert [a["status"] for a in audit] == ["STALE", "ACCEPTED"]

def test_wrong_maturity_and_units():
    candidates = [Candidate("10Y", True, lambda: replace(OBS, series="CHF_GOV_10Y")),
                  Candidate("bps", True, lambda: replace(OBS, unit="bps"))]
    value, audit = resolve(REQ, candidates, NOW)
    assert value is None and all(a["status"] == "NOT_EQUIVALENT" for a in audit)

def test_unapproved_source_not_called():
    calls = []
    value, audit = resolve(REQ, [Candidate("unlicensed", False, lambda: calls.append(1))], NOW)
    assert value is None and not calls and audit[0]["status"] == "NOT_APPROVED"

def test_future_publication_rejected():
    value, audit = resolve(REQ, [Candidate("future", True, lambda: replace(OBS, published_at=NOW+timedelta(seconds=1)))], NOW)
    assert value is None and audit[0]["status"] == "INVALID_TIME"

def test_invalid_values_and_network_error():
    def fail():
        raise TimeoutError()
    value, audit = resolve(REQ, [Candidate("network", True, fail),
                                 Candidate("nan", True, lambda: replace(OBS, value=float("nan"))),
                                 Candidate("valid", True, lambda: OBS)], NOW)
    assert value == OBS and [a["status"] for a in audit] == ["UNAVAILABLE", "UNAVAILABLE", "ACCEPTED"]
