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

def validate_universe(data,now):
    for pair in (*P["universe_execute"],"AUD/USD"):
        if pair not in data:raise ValueError("Missing market universe")
        for tf in ("M5","M15","H1"):
            validate_frame(getattr(data[pair],tf.lower()),tf,now)

def refresh_universe(client,now,previous):
    """Reuse only validated session-local history; re-fetch overlapping recent candles."""
    out={}
    for pair in (*P["universe_execute"],"AUD/USD"):
        frames=[]
        for tf in ("M5","M15","H1"):
            old=getattr(previous.get(pair),tf.lower(),None)
            start=now-HISTORY[tf]
            if old is not None and (not isinstance(old.index,pd.DatetimeIndex) or old.index.tz is None or not old.index.is_unique or not old.index.is_monotonic_increasing or (len(old) and old.index[-1]>now)):
                old=None
            if old is not None and len(old):
                old=old[old.index>=start]
                if len(old):
                    start=max(start,old.index[-1]-DUR[tf]*2)
            fresh=client.candles(pair,tf,start,now)
            if old is not None and len(old):
                fresh=pd.concat([old[old.index<start],fresh])
            frames.append(validate_frame(fresh,tf,now))
        out[pair]=PairData(*frames)
    return out
