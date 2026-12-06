"""Timestamp-validated user-supplied first-release surprises, not a predictive index."""
import pandas as pd
import numpy as np
REQUIRED=("currency","indicator","period","units","release_utc","consensus_asof_utc","actual","consensus","actual_source","consensus_source")
def calculate(frame):
    if not set(REQUIRED)<=set(frame.columns):raise ValueError("Missing columns: "+", ".join(k for k in REQUIRED if k not in frame.columns))
    out=frame[list(REQUIRED)].copy()
    for k in ("release_utc","consensus_asof_utc"):
        if not out[k].astype(str).str.contains(r"(?:Z|[+-]\d{2}:\d{2})$",regex=True).all():raise ValueError("Timezone offsets required: "+k)
        out[k]=pd.to_datetime(out[k],utc=True,errors="raise")
    if (out.consensus_asof_utc>=out.release_utc).any():raise ValueError("Consensus must precede release")
    if (out.release_utc>pd.Timestamp.now(tz="UTC")).any():raise ValueError("Future actual release")
    if out.duplicated(["currency","indicator","period","units","release_utc"]).any():raise ValueError("Duplicate release")
    for k in ("currency","indicator","period","units","actual_source","consensus_source"):
        if out[k].isna().any() or out[k].astype(str).str.strip().eq("").any():raise ValueError("Missing provenance: "+k)
    for k in ("actual","consensus"):
        out[k]=pd.to_numeric(out[k],errors="raise")
        if not np.isfinite(out[k]).all():raise ValueError("Non-finite release data")
    return out.assign(surprise=out.actual-out.consensus).sort_values("release_utc",ascending=False)
