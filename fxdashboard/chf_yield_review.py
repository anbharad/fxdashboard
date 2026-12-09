"""Research-only CHF benchmark import; never supplies production macro scoring."""
import csv
import io
import re
import math
from datetime import date
from hashlib import sha256
import pandas as pd

COLUMNS=("date","yield_percent")
SOURCE="https://www.investing.com/rates-bonds/switzerland-2-year-bond-yield-historical-data"

def parse(raw, now, *, rights_confirmed=False):
    if not rights_confirmed:raise ValueError("Confirm permission to use this data")
    if now.tzinfo is None or now.utcoffset() is None:raise ValueError("Timezone-aware clock required")
    if not raw or len(raw)>1_000_000:raise ValueError("Invalid CSV size")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""))
    if tuple(reader.fieldnames or ())!=COLUMNS:raise ValueError("Expected date,yield_percent")
    points={}
    for row in reader:
        if None in row or any(v is None for v in row.values()):raise ValueError("Malformed CSV row")
        d=row["date"]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",d):raise ValueError("Use ISO dates")
        day=date.fromisoformat(d)
        if day>=now.tz_convert("Europe/Zurich").date() or day.weekday()>4 or day in points:
            raise ValueError("Duplicate, weekend, or incomplete/future observation")
        v=float(row["yield_percent"])
        if not math.isfinite(v) or not -5<=v<=25:raise ValueError("Invalid yield percent")
        points[day]=v
        if len(points)>3000:raise ValueError("Too many observations")
    if len(points)<60:raise ValueError("Need at least 60 observations")
    s=pd.Series(points,dtype=float).sort_index()
    s.index=pd.to_datetime(s.index)
    return s,{"source":SOURCE,"sha256":sha256(raw).hexdigest(),"status":"RESEARCH_ONLY",
              "series":"CHF 2Y government benchmark, user supplied","count":len(s),
              "latest_date":s.index[-1].date().isoformat(),"retrieved_utc":now.tz_convert("UTC").isoformat(),
              "rights":"USER_ATTESTED_NOT_INDEPENDENTLY_VERIFIED"}

def compare(candidate, reference):
    """Report differences on common dates; no automated equivalence approval."""
    for s in (candidate,reference):
        if not isinstance(s,pd.Series) or not isinstance(s.index,pd.DatetimeIndex) or s.index.tz is not None or not s.index.is_unique:
            raise ValueError("Expected unique timezone-naive daily series")
        if not all(math.isfinite(float(v)) for v in s):raise ValueError("Nonfinite observation")
    joined=pd.concat([candidate.rename("candidate"),reference.rename("reference")],axis=1,join="inner").sort_index()
    n=len(joined)
    if n<60:return {"status":"INSUFFICIENT_OVERLAP","overlap":n}
    delta=(joined.candidate-joined.reference)*100
    changes=joined.diff().dropna()*100
    corr=changes.candidate.corr(changes.reference)
    return {"status":"REVIEW_REQUIRED","overlap":n,
            "first":joined.index[0].date().isoformat(),"last":joined.index[-1].date().isoformat(),
            "mean_bias_bp":float(delta.mean()),"mean_absolute_error_bp":float(delta.abs().mean()),
            "max_absolute_error_bp":float(delta.abs().max()),
            "matched_interval_change_correlation":float(corr) if math.isfinite(corr) else None,
            "note":"Numerical agreement does not prove methodology, publication timing or licensing equivalence."}
