"""Read-only, bounded single-pair diagnostic data; no filesystem cache or order calls."""
import pandas as pd
import numpy as np
from fxsignal.signal import PairData
from fxsignal.params import P
from fxsignal.candles import DUR
from fxsignal.live import HISTORY

def validate_frame(frame,tf,now):
    if not isinstance(frame.index,pd.DatetimeIndex) or frame.index.tz is None or not frame.index.is_unique or not frame.index.is_monotonic_increasing:
        raise ValueError("Invalid candle index")
    cols=["open","high","low","close","bid_open","ask_open"]
    if not set(cols).issubset(frame.columns):raise ValueError("Missing quote columns")
    f=frame[cols].astype(float)
    if f.empty or not np.isfinite(f.to_numpy()).all() or (f<=0).any().any():
        raise ValueError("Invalid candle prices")
    if (f.ask_open<=f.bid_open).any() or (f.high<f[["open","close","low"]].max(axis=1)).any() or (f.low>f[["open","close","high"]].min(axis=1)).any():
        raise ValueError("Invalid OHLC or spread")
    if (f.index>now).any():raise ValueError("Future candle")
    if ((f.index.as_unit("ns").asi8 % DUR[tf].value)!=0).any():raise ValueError("Misaligned candle")
    closed=f[f.index+DUR[tf]<=now]
    if len(closed)<21 or now-(closed.index[-1]+DUR[tf])>DUR[tf]*2:
        raise ValueError("Insufficient or stale completed candles")
    return f if tf=="M5" else closed

def collect(client,pair,now):
    if pair not in P["universe_execute"] or now.tzinfo is None:raise ValueError("Unsupported pair or clock")
    data={}
    for p in dict.fromkeys((pair,"EUR/USD",*({"USD/JPY":["USD/JPY"],"USD/CHF":["EUR/CHF"]}.get(pair,[])))):
        frames=[]
        for tf in ("M5","M15","H1"):
            frames.append(validate_frame(client.candles(p,tf,now-HISTORY[tf],now),tf,now))
        data[p]=PairData(*frames)
    return data


def collect_universe(client,now):
    """Explicit demo-only caller; bounded existing history windows for seven pairs."""
    data={}
    for pair in (*P["universe_execute"],"AUD/USD"):
        data[pair]=PairData(*(validate_frame(client.candles(pair,tf,now-HISTORY[tf],now),tf,now) for tf in ("M5","M15","H1")))
    return data
