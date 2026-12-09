"""Pre-cutoff macro capture, disabled by default; no backdating or payload logging."""
import pandas as pd
from fxsignal.timeutil import berlin_dt

def eligible(now):
    if now.tzinfo is None:raise ValueError("Timezone-aware clock required")
    local=now.tz_convert("Europe/Berlin")
    return local.weekday()<5 and (6,0)<=(local.hour,local.minute)<(6,35)

def run(db,builder,data_dir,clock):
    from fxdashboard.macro_archive import persist,latest_today
    from fxdashboard.macro_snapshot import capture
    now=clock()
    if not eligible(now):return "OUTSIDE_WINDOW"
    if latest_today(db,now) is not None:return "ALREADY_CAPTURED"
    snap=capture(builder,data_dir,clock)
    cutoff=berlin_dt(now.tz_convert("Europe/Berlin").date(),"06:45")
    if snap.completed>cutoff or clock()>=cutoff:return "MISSED_CUTOFF"
    persist(db,snap)
    recorded=latest_today(db,clock())
    if recorded is None or recorded.completed!=snap.completed:raise RuntimeError("Durable cutoff evidence not confirmed")
    return "STORED_RESEARCH_ONLY"
