"""Deterministic, fail-closed resolver for equivalent numeric observations.

Independent of trading rules. Only explicitly approved, equivalent sources
may be registered by callers. No network access or order execution here.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite
from typing import Callable

@dataclass(frozen=True)
class Requirement:
    series: str
    unit: str
    max_age: timedelta

@dataclass(frozen=True)
class Observation:
    series: str
    unit: str
    value: float
    observed_at: datetime
    published_at: datetime
    source_url: str

@dataclass(frozen=True)
class Candidate:
    name: str
    approved: bool
    load: Callable[[], Observation]

def aware(dt):
    return isinstance(dt, datetime) and dt.tzinfo is not None and dt.utcoffset() is not None

def resolve(requirement, candidates, now):
    """Try sources in approved priority order. Return observation and audit."""
    if not aware(now) or requirement.max_age <= timedelta(0):
        raise ValueError("Invalid resolution clock or freshness limit")
    audit = []
    for candidate in candidates:
        row = {"source": candidate.name}
        if not candidate.approved:
            audit.append(dict(row, status="NOT_APPROVED"))
            continue
        try:
            obs = candidate.load()
            if not isinstance(obs, Observation):
                raise ValueError("Invalid observation")
            if (obs.series, obs.unit) != (requirement.series, requirement.unit):
                audit.append(dict(row, status="NOT_EQUIVALENT"))
                continue
            if isinstance(obs.value, bool) or not isinstance(obs.value, (int, float)) or not isfinite(obs.value):
                raise ValueError("Invalid numeric value")
            if not aware(obs.observed_at) or not aware(obs.published_at):
                raise ValueError("Missing timezone")
            if not obs.source_url.startswith("https://"):
                raise ValueError("Missing HTTPS provenance")
            if not obs.observed_at <= obs.published_at <= now:
                audit.append(dict(row, status="INVALID_TIME"))
                continue
            if now - obs.observed_at > requirement.max_age:
                audit.append(dict(row, status="STALE", observed_at=obs.observed_at.isoformat()))
                continue
            audit.append(dict(row, status="ACCEPTED", source_url=obs.source_url,
                              observed_at=obs.observed_at.isoformat(),
                              published_at=obs.published_at.isoformat()))
            return obs, audit
        except Exception as exc:
            audit.append(dict(row, status="UNAVAILABLE", reason=type(exc).__name__))
    return None, audit
