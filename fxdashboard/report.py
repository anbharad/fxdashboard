"""Descriptive intelligence, intentionally independent of the frozen entry engine."""
from __future__ import annotations

import numpy as np
import pandas as pd
from fxsignal import intelligence as I
from fxsignal.candles import resample_ny
from fxsignal.macro import CurrencyInputs, score_currency, vix_regime

FACTORS = (*I.FUND, "PRICE", *I.SENT)
HORIZONS = (1, 5, 20)
NOTICE = "Observation only. Historical v10-R tests found no predictive edge. Real-money trade authorization: DISABLED."

def closed_hourly(frames, as_of):
    """Use only completed, valid hourly candles."""
    as_of = pd.Timestamp(as_of)
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone aware")
    result = {}
    for pair, frame in frames.items():
        if frame is None or frame.empty:
            continue
        if not isinstance(frame.index, pd.DatetimeIndex) or frame.index.tz is None:
            raise ValueError("Hourly indexes must be timezone aware")
        d = frame.copy().sort_index()
        d = d[~d.index.duplicated(keep="last")]
        d = d.loc[d.index + pd.Timedelta(hours=1) <= as_of]
        cols = ["open", "high", "low", "close"]
        d = d.loc[np.isfinite(d[cols]).all(axis=1) & (d[cols] > 0).all(axis=1)]
        if not d.empty:
            result[pair] = d
    return result

def daily_levels(frames, as_of):
    """Common completed NY-roll closes; no forward fill or partial-day returns."""
    bars = closed_hourly(frames, as_of)
    series = {}
    for c, (pair, inverse) in I.USD_PAIRS.items():
        if pair not in bars:
            continue
        h = bars[pair]
        d = resample_ny(h, "D1")
        d = d.loc[(d.close_time <= as_of) & d.close_time.isin(h.index+pd.Timedelta(hours=1))]
        d = d.loc[d.close_time.dt.tz_convert("America/New_York").dt.dayofweek < 5]
        if not d.empty:
            series[c] = pd.Series(np.log(d.close.to_numpy()) * (-1 if inverse else 1),
                                  index=pd.DatetimeIndex(d.close_time))
    if len(series) != len(I.USD_PAIRS):
        return pd.DataFrame(columns=I.CCY, dtype=float)
    d = pd.DataFrame(series).dropna().sort_index()
    d["USD"] = 0.0
    return d.reindex(columns=I.CCY)

def observed_strength(levels):
    """Completed-session descriptive returns; distinct from the frozen v10-R feature."""
    price = pd.DataFrame(index=I.CCY)
    for k in HORIZONS:
        r = levels.diff(k)
        r = r.sub(r.mean(axis=1), axis=0)
        latest = r.iloc[-1] if len(r) else pd.Series(np.nan, index=I.CCY)
        price[f"RS{k}d"] = latest
        price[f"s{k}d"] = (latest / I.SIGMA[k]).clip(-2, 2)
    price["PRICE"] = sum(I.PRICE_W[k] * price[f"s{k}d"] for k in HORIZONS)
    return price

def score_context(currencies, vix_close, vix_change, price, weights, omit_growth=False):
    """Only explicit universal growth omission is allowed; other missing active factors block."""
    regime = vix_regime(vix_close, vix_change) if vix_close is not None and vix_change is not None else None
    rows = {}
    for c in I.CCY:
        s = score_currency(c, currencies.get(c, CurrencyInputs()), regime)
        rows[c] = {**s.factors, "PRICE": price.loc[c, "PRICE"]}
    t = pd.DataFrame.from_dict(rows, orient="index").reindex(columns=FACTORS)
    t = t.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    w = {k: float(weights.get(k, 0)) for k in FACTORS}
    if any(not np.isfinite(v) or v < 0 for v in w.values()):
        raise ValueError("Weights must be finite and nonnegative")
    requested = sum(w.values())
    if omit_growth and not t["GRO"].isna().all():
        raise ValueError("Growth omission requires all growth inputs unavailable")
    omitted = ["GRO"] if omit_growth and w["GRO"] > 0 else []
    active = {k:v for k,v in w.items() if v > 0 and k not in omitted}
    total = sum(active.values())
    eff = {k: v / total for k,v in active.items()} if total else {}
    t["Coverage"] = sum(t[k].notna().astype(float) * v for k,v in w.items()) / requested if requested else 0.0
    t["Combined"] = sum(t[k]*v for k,v in eff.items()) if eff else np.nan
    fundamental = [k for k in I.FUND if k not in omitted]
    t["Fundamental"] = t[fundamental].mean(axis=1, skipna=False)
    t["Market"] = t["PRICE"]
    t["Sentiment"] = t[list(I.SENT)].mean(axis=1, skipna=False)
    t["status"] = np.where(t.Combined.notna(), "Available", "Blocked")
    t["missing"] = [", ".join(k for k in eff if pd.isna(t.loc[c,k])) for c in t.index]
    t["Divergence"] = [I.divergence(f,m) for f,m in zip(t.Fundamental,t.Market)]
    t.attrs.update(effective_weights=eff, omitted=omitted, regime=regime)
    return t

def rank_pairs(scores):
    """Rank unique base/quote combinations, not trade directions."""
    pairs = []
    order = ["EUR","GBP","AUD","USD","CHF","JPY"]
    for i, base in enumerate(order):
        for quote in order[i+1:]:
            a,b = scores.get(base, np.nan),scores.get(quote, np.nan)
            diff = a-b
            pairs.append({"pair": f"{base}/{quote}", "score": diff,
                          "class": I.pair_class(diff),
                          "stronger currency": base if diff>0 else quote if diff<0 else "—"})
    return pd.DataFrame(pairs).sort_values("score",key=lambda x:x.abs(),ascending=False,na_position="last")

def technical(frames, as_of):
    rows=[]
    for pair,h in closed_hourly(frames,as_of).items():
        row={"pair":pair}
        for tf in ("D1","H4"):
            d=resample_ny(h,tf)
            d=d.loc[(d.close_time<=as_of)&d.close_time.isin(h.index+pd.Timedelta(hours=1))]
            row[tf+" bars"]=len(d)
            row[tf+" trend"]=I._trend(d.close)
        rows.append(row)
    return pd.DataFrame(rows)

def markdown_report(scores, pairs, as_of, price_as_of, source, model, audit, events, technical_table, price_label="Last common completed price session (UTC)"):
    """Portable Markdown, with explicit sources and unavailable values."""
    def table(df, cols):
        if df.empty: return "Unavailable."
        df=df.reindex(columns=cols)
        def val(x):
            if pd.isna(x): return "N/A"
            if isinstance(x,(float,np.floating)): return f"{x:+.3f}"
            return str(x).replace("|","\\|").replace("\n"," ")
        return "\n".join(["| "+" | ".join(cols)+" |","| "+" | ".join(["---"]*len(cols))+" |",
                          *["| "+" | ".join(val(x) for x in row)+" |" for row in df.itertuples(index=False,name=None)]])
    ts=pd.Timestamp(as_of).tz_convert("Europe/Berlin").isoformat()
    sc=scores.rename_axis("Currency").reset_index()
    ew=scores.attrs.get("effective_weights",{})
    return "\n\n".join(["# FX Dashboard — Daily Currency Intelligence",NOTICE,
        f"**Report time (Berlin):** {ts}\n\n**Data:** {source}\n\n**{price_label}:** {price_as_of or 'Unavailable'}\n\n**Model:** {model}",
        "Effective weights: "+(", ".join(f"{k} {v:.1%}" for k,v in ew.items()) or "None")+
        ". Explicit omissions: "+(", ".join(scores.attrs.get("omitted",[])) or "None"),
        "## Currency ranking",table(sc,["Currency","Fundamental","Market","Sentiment","Combined","Coverage","status","missing"]),
        "## Pair divergence (not trade signals)",table(pairs,["pair","score","class","stronger currency"]),
        "## Technical context",table(technical_table,["pair","D1 trend","H4 trend","D1 bars","H4 bars"]),
        "## Macro data audit",table(audit,["ccy","factor","status","value","obs","source"]),
        "## Upcoming events (manual calendar; empty does not mean no events)",table(events,["currency","kind","Berlin time"])])+"\n"
