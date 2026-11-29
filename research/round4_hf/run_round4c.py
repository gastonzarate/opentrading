"""Ronda 4c — eventos raros, universo amplio (PREREG_4c.md, N acumulado 137). @quant.

    python research/round4_hf/run_round4c.py

Baja klines 1h + funding del pool (caché ~/.cache/opentrading_round4/round4c_data.pkl), corre H12-H18 y H1m.
Salida: out/results_4c.json, out/<H>_best_trades.csv, out/DONE_4c (también si falla, con el traceback).
"""
import itertools
import json
import os
import pickle
import time
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import run_round4 as R4
import run_round4b as R4B

OUT = R4.OUT
N_TOTAL = 137
CACHE = os.path.join(L.CACHE, "round4c_data.pkl")
LIST_FROM = pd.Timestamp("2021-01-01")


# ----------------------------------------------------------------------------- datos
def fetch_klines(sym, interval, start, limit_total=None):
    step = {"1h": 3600_000, "1d": 86400_000}[interval]
    rows, s = [], int(start.tz_localize("UTC").timestamp() * 1000)
    while True:
        b = L._get(L.FAPI, "/fapi/v1/klines", {"symbol": sym, "interval": interval, "startTime": s, "limit": 1500})
        if not b:
            break
        rows += b
        s = b[-1][0] + step
        if len(b) < 1500 or (limit_total and len(rows) >= limit_total):
            break
        time.sleep(0.12)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).iloc[:, [0, 1, 2, 3, 4, 7]]
    df.columns = ["t", "open", "high", "low", "close", "qvol"]
    df["t"] = pd.to_datetime(df["t"], unit="ms")
    df = df.set_index("t").astype(float)
    df = df[~df.index.duplicated()]
    now = pd.Timestamp.now("UTC").tz_localize(None).floor(interval.replace("1d", "1D"))
    return df[df.index < now]


def load():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    info = L._get(L.FAPI, "/fapi/v1/exchangeInfo", {})
    perps = [s for s in info["symbols"] if s.get("contractType") == "PERPETUAL" and s.get("quoteAsset") == "USDT"]
    trading = {s["symbol"] for s in perps if s["status"] == "TRADING"}
    tick = L._get(L.FAPI, "/fapi/v1/ticker/24hr", {})
    vol = sorted([(float(t["quoteVolume"]), t["symbol"]) for t in tick if t["symbol"] in trading], reverse=True)
    pool = list(dict.fromkeys(list(L.PAIRS) + [s for _, s in vol[:40]]))
    data = {"pool": pool, "h1": {}, "funding": {}, "listings": {}, "fetched_at": pd.Timestamp.now("UTC").isoformat()}
    for s in pool:
        print("1h", s, flush=True)
        data["h1"][s] = fetch_klines(s, "1h", L.START)
        data["funding"][s] = L.fetch_funding(s)
    for s in perps:  # H18: todos los perps listados desde 2021 (cualquier estado que siga en exchangeInfo)
        onb = pd.to_datetime(s.get("onboardDate", 0), unit="ms")
        if onb < LIST_FROM:
            continue
        sym = s["symbol"]
        try:
            k = fetch_klines(sym, "1d", onb.normalize(), limit_total=40)
            k = k.iloc[:40]
            f = L._get(L.FAPI, "/fapi/v1/fundingRate", {"symbol": sym, "startTime": int(onb.value // 10**6), "limit": 200})
            fs = pd.Series({pd.to_datetime(x["fundingTime"], unit="ms").floor("min"): float(x["fundingRate"]) for x in f}, dtype=float).sort_index()
            data["listings"][sym] = {"onboard": onb, "status": s["status"], "d1": k, "funding": fs}
        except Exception as e:  # noqa: BLE001
            print("listing fail", sym, e, flush=True)
    pickle.dump(data, open(CACHE, "wb"))
    return data


def universe_mask(D):
    """{sym: Series bool por día}: top-25 por volumen de 90 días previos al mes, con >=180 días de historia."""
    qv = pd.DataFrame({s: b["qvol"].resample("1D").sum() for s, b in D["h1"].items() if len(b)})
    first = {s: b.index[0] for s, b in D["h1"].items() if len(b)}
    months = pd.date_range(L.START, pd.Timestamp.now().normalize() + pd.offsets.MonthBegin(1), freq="MS")
    mem = pd.DataFrame(False, index=months, columns=qv.columns)
    for m in months:
        win = qv[(qv.index >= m - pd.Timedelta(days=90)) & (qv.index < m)].sum()
        elig = [s for s in qv.columns if first[s] <= m - pd.Timedelta(days=180)]
        top = win[elig].nlargest(25).index
        mem.loc[m, top] = True
    days = pd.date_range(L.START, pd.Timestamp.now().normalize(), freq="D")
    return mem.reindex(days, method="ffill")


def masked(D, s, b, sig):
    ok = D["umask"][s].reindex(b.index.normalize()).fillna(False).to_numpy()
    return np.where(ok, sig, 0)


# ----------------------------------------------------------------------------- hipótesis
def h12(D, k, h):
    for s, b in D["h1"].items():
        r4 = b["close"] / b["close"].shift(4) - 1
        sd = r4.rolling(720).std().shift(1)
        v4 = b["qvol"].rolling(4).sum()
        med = v4.rolling(720).median().shift(1)
        sig = ((r4 <= -k * sd) & (v4 >= 3 * med)).astype(int).to_numpy()
        yield s, b, masked(D, s, b, sig), h


def h14(D, p, mode):
    for s, b in D["h1"].items():
        c = b["close"]
        sig = np.zeros(len(b), dtype=int)
        idx = b.index
        sun = np.flatnonzero((idx.dayofweek == 6) & (idx.hour == 21))
        pos = pd.Series(np.arange(len(b)), index=idx)
        hist = []
        for i in sun:
            fri = idx[i] - pd.Timedelta(hours=48)
            if fri not in pos.index:
                continue
            r = c.iloc[i] / c.iloc[pos[fri]] - 1
            if len(hist) >= 20:
                thr = np.percentile(np.abs(hist[-52:]), p)
                if abs(r) > thr:
                    sig[i] = int(np.sign(r)) * (1 if mode == "follow" else -1)
            hist.append(r)
        yield s, b, masked(D, s, b, sig), 24


def h15(D, N, h):
    for s, b in D["h1"].items():
        d = b.resample("1D").agg({"high": "max", "low": "min", "close": "last"}).dropna()
        hi, lo = d["high"].rolling(N).max().shift(1), d["low"].rolling(N).min().shift(1)
        ds = pd.Series(np.where(d["close"] > hi, 1, np.where(d["close"] < lo, -1, 0)), index=d.index)
        last = (b.index.hour == 23)
        sig = np.where(last, ds.reindex(b.index.normalize()).fillna(0).to_numpy(), 0).astype(int)
        yield s, b, masked(D, s, b, sig), h


def h16(D, X, h):
    for s, b in D["h1"].items():
        if s in ("BTCUSDT", "ETHUSDT"):
            continue
        r24 = b["close"] / b["close"].shift(24) - 1
        sig = -(r24 >= X).astype(int).to_numpy()
        yield s, b, masked(D, s, b, sig), h


def h18_trades(D, d, Dd):
    out = []
    for sym, x in D["listings"].items():
        k = x["d1"]
        if len(k) < d + Dd + 1:
            continue
        sig = np.zeros(len(k), dtype=int)
        sig[d - 1] = -1
        t = L.trades_from_signals(k, sig, Dd, x["funding"])
        if len(t):
            t["sym"] = sym
            out.append(t)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["t_in", "t_out", "side", "gross", "funding", "net", "legs"])


def h1m_trades(D6, o, k=3.5, h=24, cost=0.0009):
    out = []
    for s, b, sig, _ in R4B.h1b(D6, k, h):
        op, lo_, cl = b["open"].to_numpy(), b["low"].to_numpy(), b["close"].to_numpy()
        idx, n = b.index, len(b)
        f = D6["funding"][s].sort_index()
        busy = -1
        for i in np.flatnonzero(sig):
            if i <= busy or i + 1 + h >= n:
                continue
            lim = cl[i] * (1 - o)
            if not lo_[i + 1] < lim:  # cruzar, no tocar
                continue
            x = i + 1 + h
            gross = op[x] / lim - 1
            fund = -f[(f.index > idx[i + 1]) & (f.index <= idx[x])].sum()
            net = gross + fund - cost
            out.append((idx[i + 1], idx[x], 1, gross, fund, net, {idx[x].normalize(): net}))
            busy = x - 1
    return pd.DataFrame(out, columns=["t_in", "t_out", "side", "gross", "funding", "net", "legs"])


GRID = {
    "H12": (h12, list(itertools.product([3, 4], [24, 48])), 25),
    "H14": (h14, list(itertools.product([80, 90], ["follow", "fade"])), 25),
    "H15": (h15, list(itertools.product([10, 20], [48, 96])), 25),
    "H16": (h16, list(itertools.product([0.10, 0.15, 0.20], [24, 48])), 25),
    "H18": (None, list(itertools.product([1, 3], [7, 14])), 10),
    "H1m": (None, [(0.001,), (0.003,)], 6),
}
assert 113 + sum(len(v[1]) for v in GRID.values()) == N_TOTAL


def set_weight(n):
    L.daily_series.__defaults__ = (n, 1.0, L.START, None)


def run(D, D6, hid, fn, params):
    if hid == "H18":
        return h18_trades(D, *params)
    if hid == "H1m":
        return h1m_trades(D6, *params)
    parts = []
    for s, b, sig, hold in fn(D, *params):
        t = L.trades_from_signals(b, sig, hold, D["funding"][s])
        if len(t):
            t["sym"] = s
            parts.append(t)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["t_in", "t_out", "side", "gross", "funding", "net", "legs"])


def wf(rows, end, train=730, test=182, first=pd.Timestamp("2022-01-01")):
    parts, segs, s0 = [], [], first
    win = R4B.window
    while s0 < end:
        s1 = min(s0 + pd.Timedelta(days=test), end)
        a = s0 - pd.Timedelta(days=train)
        sc = [L.sharpe(L.daily_series(win(r["_t"], a, s0), start=a, end=s0 - pd.Timedelta("1D"))) for r in rows]
        j = int(np.argmax(sc))
        tt = win(rows[j]["_t"], s0, s1)
        parts.append(tt)
        segs.append({"start": str(s0.date()), "params": rows[j]["params"], "trades": int(len(tt))})
        s0 = s1
    return pd.concat(parts, ignore_index=True), segs


def main():
    os.makedirs(OUT, exist_ok=True)
    D = load()
    D["umask"] = universe_mask(D)
    raw = L.load()
    D6 = {"funding": raw["funding"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}}
    D6["bull"] = R4B.bull_by_day(L.resample(raw["k15"]["BTCUSDT"], "1D"))
    bull = D6["bull"]
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    old = json.load(open(os.path.join(OUT, "results.json")))["hyp"]
    old_b = json.load(open(os.path.join(OUT, "results_4b.json")))["hyp"]
    all_sr = [g["sharpe"] / np.sqrt(365) for h in list(old.values()) + list(old_b.values()) for g in h["grid"]]
    new_sr = []
    end = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    is_end = L.OOS_START - pd.Timedelta("1D")
    mid = L.START + (L.OOS_START - L.START) / 2
    res_all = {"fetched_at": D["fetched_at"], "pool": D["pool"], "n_listings": len(D["listings"]), "n_total": N_TOTAL, "hyp": {}}
    for hid, (fn, grid, w) in GRID.items():
        set_weight(w)
        rows = []
        for params in grid:
            t = run(D, D6, hid, fn, params)
            t = t.sort_values("t_in").reset_index(drop=True) if len(t) else t
            m = L.summarize(t[t["t_in"] < L.OOS_START], end=is_end)
            all_sr.append(m["sharpe"] / np.sqrt(365))
            new_sr.append(m["sharpe"] / np.sqrt(365))
            rows.append({"params": list(params), "is": m, "_t": t})
            print(hid, params, m, flush=True)
        best = max(rows, key=lambda r: r["is"]["sharpe"])
        t = best["_t"]
        t_is, t_oos = t[t["t_in"] < L.OOS_START], t[t["t_in"] >= L.OOS_START]
        top2 = t_is["net"].nlargest(2).index
        d_full = L.daily_series(t)
        wf_t, segs = wf(rows, end)
        wfs = pd.Timestamp("2022-01-01")
        isbull = bull.reindex(pd.to_datetime(t_is["t_in"]).dt.normalize()).fillna(False).to_numpy()
        conc = 0
        if len(t_is):
            ev = pd.concat([pd.Series(1, index=t_is["t_in"]), pd.Series(-1, index=t_is["t_out"])]).sort_index()
            conc = int(ev.cumsum().max())
        res_all["hyp"][hid] = {
            "weight_1_over": w,
            "grid": [{"params": r["params"], **r["is"]} for r in rows],
            "best_params": best["params"], "is": best["is"],
            "h1": L.summarize(t_is[t_is["t_in"] < mid], end=mid),
            "h2": L.summarize(t_is[t_is["t_in"] >= mid], start=mid.normalize(), end=is_end),
            "is_cost_x2_pnl_pct": round(float(L.daily_series(t_is, cost_mult=2, end=is_end).sum() * 100), 2),
            "is_pnl_ex_top2_pct": round(float(t_is.drop(top2)["net"].sum() * 100 / w), 2),
            "grid_sign_positive": int(sum(r["is"]["pnl_port_pct"] > 0 for r in rows)),
            "grid_worst_sharpe": min(r["is"]["sharpe"] for r in rows),
            "bull_net_pct": round(float(t_is["net"][isbull].mean() * 100), 3) if isbull.any() else None,
            "bear_net_pct": round(float(t_is["net"][~isbull].mean() * 100), 3) if (~isbull).any() else None,
            "bull_trades": int(isbull.sum()), "max_concurrent": conc,
            "years_is_pnl_pct": {str(y): round(float(g["net"].sum() * 100 / w), 2) for y, g in t_is.groupby(pd.to_datetime(t_is["t_in"]).dt.year)},
            "oos": L.summarize(t_oos, start=L.OOS_START),
            "wf_full": L.summarize(wf_t, start=wfs),
            "wf_cut_2026_05_31": L.summarize(wf_t[wf_t["t_in"] < L.OOS_START], start=wfs, end=is_end),
            "wf_segments": segs,
            "corr_exploit6": round(float(d_full.corr(e6.reindex(d_full.index).fillna(0))), 3),
            "_d_is": L.daily_series(t_is, end=is_end),
        }
        t.drop(columns="legs").to_csv(os.path.join(OUT, f"{hid}_best_trades.csv"), index=False)
    assert len(all_sr) == N_TOTAL, len(all_sr)
    sd_all, sd_new = float(np.std(all_sr)), float(np.std(new_sr))
    for r in res_all["hyp"].values():
        d = r.pop("_d_is")
        r["dsr"] = round(L.deflated_sharpe(d, sd_all, N_TOTAL), 3)
        r["dsr_std4c"] = round(L.deflated_sharpe(d, sd_new, N_TOTAL), 3)
    json.dump(res_all, open(os.path.join(OUT, "results_4c.json"), "w"), indent=1, default=str)
    open(os.path.join(OUT, "DONE_4c"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    print("done")


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_4c"), "w").write("FAIL\n" + traceback.format_exc())
        raise
