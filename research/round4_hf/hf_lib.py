"""Ronda 4 (alta frecuencia) — datos y simulador compartidos. @quant.

Reglas en research/round4_hf/PREREG.md. Resumen:
- Señal con barras cerradas; entrada y salida en el OPEN de barras posteriores (índice entero).
- Costo 0,14% RT por trade; funding de cada cobro en (entrada, salida].
- Un trade por par a la vez; 1/6 del capital por par; PnL diario mark-to-market (convención @lead).
- Sharpe sobre la serie diaria mark-to-market (días vacíos = 0), √365.
Datos públicos Binance USDT-M (klines, funding) y Bybit V5 (OI 1h). Caché en ~/.cache/opentrading_round4.
"""
import math
import os
import pickle
import time
from statistics import NormalDist

import numpy as np
import pandas as pd
import requests

FAPI = "https://fapi.binance.com"
BYBIT = "https://api.bybit.com"
CACHE = os.path.expanduser("~/.cache/opentrading_round4")
PAIRS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")
START = pd.Timestamp("2020-01-01")
OOS_START = pd.Timestamp("2026-06-01")
COST = 0.0014
N_VARIANTS = 95
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXPLOIT6_CSV = os.path.join(ROOT, "research", "validation", "out", "exploit6_daily_returns.csv")


def _get(base, path, params):
    for attempt in range(6):
        try:
            r = requests.get(base + path, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            pass
        time.sleep(2 ** attempt)
    raise RuntimeError(f"GET failed {path} {params}")


def fetch_klines_15m(sym):
    rows, s = [], int(START.tz_localize("UTC").timestamp() * 1000)
    while True:
        b = _get(FAPI, "/fapi/v1/klines", {"symbol": sym, "interval": "15m", "startTime": s, "limit": 1500})
        if not b:
            break
        rows += b
        s = b[-1][0] + 15 * 60 * 1000
        if len(b) < 1500:
            break
        time.sleep(0.15)
    df = pd.DataFrame(rows).iloc[:, [0, 1, 2, 3, 4, 5, 9]]
    df.columns = ["t", "open", "high", "low", "close", "volume", "taker_buy"]
    df["t"] = pd.to_datetime(df["t"], unit="ms")
    df = df.set_index("t").astype(float)
    df = df[~df.index.duplicated()]
    now = pd.Timestamp.now("UTC").tz_localize(None).floor("15min")
    return df[df.index < now]  # drop forming bar


def fetch_funding(sym):
    rows, s = [], int(START.tz_localize("UTC").timestamp() * 1000)
    while True:
        b = _get(FAPI, "/fapi/v1/fundingRate", {"symbol": sym, "startTime": s, "limit": 1000})
        if not b:
            break
        rows += b
        s = b[-1]["fundingTime"] + 1
        if len(b) < 1000:
            break
        time.sleep(0.2)
    df = pd.DataFrame(rows)
    df["t"] = pd.to_datetime(df["fundingTime"], unit="ms").dt.floor("min")
    return df.set_index("t")["fundingRate"].astype(float)


def fetch_oi_bybit(sym):
    """Bybit V5 linear OI 1h, paginado hacia atrás por endTime."""
    rows = []
    end = int(pd.Timestamp.now("UTC").timestamp() * 1000)
    start_ms = int(START.tz_localize("UTC").timestamp() * 1000)
    while end > start_ms:
        b = _get(BYBIT, "/v5/market/open-interest", {"category": "linear", "symbol": sym,
                                                       "intervalTime": "1h", "limit": 200, "endTime": end})
        lst = (b.get("result") or {}).get("list") or []
        if not lst:
            break
        rows += lst
        oldest = min(int(x["timestamp"]) for x in lst)
        if oldest >= end:
            break
        end = oldest - 1
        time.sleep(0.12)
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows)
    df["t"] = pd.to_datetime(df["timestamp"].astype("int64"), unit="ms")
    s = df.set_index("t")["openInterest"].astype(float).sort_index()
    return s[~s.index.duplicated()]


def load(refresh=False, with_oi=True):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "round4_data.pkl")
    if os.path.exists(path) and not refresh:
        with open(path, "rb") as f:
            return pickle.load(f)
    data = {"k15": {}, "funding": {}, "oi": {}, "fetched_at": pd.Timestamp.now("UTC").isoformat()}
    for s in PAIRS:
        print("klines", s, flush=True)
        data["k15"][s] = fetch_klines_15m(s)
        print("funding", s, flush=True)
        data["funding"][s] = fetch_funding(s)
        if with_oi:
            print("oi", s, flush=True)
            try:
                data["oi"][s] = fetch_oi_bybit(s)
            except RuntimeError as e:
                print("oi failed", s, e, flush=True)
                data["oi"][s] = pd.Series(dtype=float)
    with open(path, "wb") as f:
        pickle.dump(data, f)
    return data


def resample(k15, rule):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum", "taker_buy": "sum"}
    out = k15.resample(rule, label="left", closed="left").agg(agg)
    # only complete bars: require the expected number of 15m sub-bars
    n = k15["close"].resample(rule, label="left", closed="left").count()
    need = int(pd.Timedelta(rule) / pd.Timedelta("15min"))
    return out[n == need].dropna()


# ----------------------------------------------------------------------------- simulation
def trades_from_signals(bars, sig, hold, funding):
    """bars: OHLC DataFrame (regular index). sig: array in {-1,0,+1}, decided at the CLOSE of bar i.
    Entry at open of bar i+1, exit at open of bar i+1+hold. hold may be an int or an array per bar.
    One position at a time. Returns DataFrame of trades with net return."""
    opens = bars["open"].to_numpy()
    idx = bars.index
    n = len(bars)
    sig = np.asarray(sig)
    holds = np.full(n, hold) if np.isscalar(hold) else np.asarray(hold)
    fund_t = funding.index.to_numpy() if len(funding) else np.array([], dtype="datetime64[ns]")
    fund_v = funding.to_numpy() if len(funding) else np.array([])
    days = idx.normalize()
    newday = np.r_[False, days[1:] != days[:-1]]
    nd_pos = np.flatnonzero(newday)
    out = []
    i, busy_until = 0, -1
    nz = np.flatnonzero(sig)
    for i in nz:
        if i <= busy_until:
            continue
        h = int(holds[i])
        e, x = i + 1, i + 1 + h
        if h <= 0 or x >= n:
            continue
        side = int(sig[i])
        t_in, t_out = idx[e], idx[x]
        gross = side * (opens[x] / opens[e] - 1.0)
        lo, hi = np.searchsorted(fund_t, t_in.to_datetime64(), "right"), np.searchsorted(fund_t, t_out.to_datetime64(), "right")
        fund = -side * fund_v[lo:hi].sum() if hi > lo else 0.0
        # mark-to-market legs per UTC day (convención @lead): precio de la primera barra de cada día nuevo
        legs, prev = {}, opens[e]
        for j in nd_pos[np.searchsorted(nd_pos, e, "right"):np.searchsorted(nd_pos, x, "right")]:
            d = days[j - 1]
            legs[d] = legs.get(d, 0.0) + side * (opens[j] - prev) / opens[e]
            prev = opens[j]
        legs[days[x]] = legs.get(days[x], 0.0) + side * (opens[x] - prev) / opens[e]
        legs[days[e]] = legs.get(days[e], 0.0) - COST / 2
        legs[days[x]] = legs.get(days[x], 0.0) - COST / 2
        for k in range(lo, hi):
            d = pd.Timestamp(fund_t[k]).normalize()
            legs[d] = legs.get(d, 0.0) - side * fund_v[k]
        out.append((t_in, t_out, side, gross, fund, gross + fund - COST, legs))
        busy_until = x - 1  # can signal again at the bar before exit -> entry at exit bar open
    return pd.DataFrame(out, columns=["t_in", "t_out", "side", "gross", "funding", "net", "legs"])


def daily_series(trades, n_pairs=len(PAIRS), cost_mult=1.0, start=START, end=None):
    end = end or pd.Timestamp.now("UTC").tz_localize(None).normalize()
    days = pd.date_range(start.normalize(), end, freq="D")
    if trades.empty:
        return pd.Series(0.0, index=days)
    # mark-to-market diario: cada trade aporta sus "legs" (variación de precio por día UTC, costos y funding)
    agg = {}
    for legs in trades["legs"]:
        for d, v in legs.items():
            agg[d] = agg.get(d, 0.0) + v
    s = pd.Series(agg, dtype=float).sort_index() / n_pairs
    if cost_mult != 1.0:  # costo extra se carga el día de salida
        s = s.add((-(cost_mult - 1.0) * COST / n_pairs) * pd.to_datetime(trades["t_out"]).dt.normalize().value_counts(), fill_value=0.0)
    return s.reindex(days, fill_value=0.0)


def sharpe(d):
    sd = d.std()
    return float(d.mean() / sd * math.sqrt(365)) if sd > 0 else 0.0


def max_dd(d):
    eq = (1 + d).cumprod()
    return float((eq / eq.cummax() - 1).min())


def deflated_sharpe(d, sr_trials_std, n_trials):
    """Bailey & López de Prado. d: daily returns; SR in per-period units."""
    d = d[d.index >= d.ne(0).idxmax()] if d.ne(0).any() else d
    T = len(d)
    if T < 30 or d.std() == 0:
        return 0.0
    sr = d.mean() / d.std()
    g3 = float(((d - d.mean()) ** 3).mean() / d.std() ** 3)
    g4 = float(((d - d.mean()) ** 4).mean() / d.std() ** 4)
    emc = 0.5772156649
    nd = NormalDist()
    n = max(n_trials, 2)
    sr0 = sr_trials_std * ((1 - emc) * nd.inv_cdf(1 - 1 / n) + emc * nd.inv_cdf(1 - 1 / (n * math.e)))
    denom = math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    return float(nd.cdf((sr - sr0) * math.sqrt(T - 1) / denom))


def summarize(trades, start=START, end=None):
    d = daily_series(trades, start=start, end=end)
    t = trades
    weeks = max(1e-9, (d.index[-1] - d.index[0]).days / 7)
    return {
        "trades": int(len(t)),
        "ops_week": round(len(t) / weeks, 2),
        "mean_net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else 0.0,
        "mean_gross_pct": round(float(t["gross"].mean() * 100), 4) if len(t) else 0.0,
        "win": round(float((t["net"] > 0).mean()), 3) if len(t) else 0.0,
        "pnl_port_pct": round(float(d.sum() * 100), 2),
        "sharpe": round(sharpe(d), 3),
        "maxdd_pct": round(max_dd(d) * 100, 2),
    }
