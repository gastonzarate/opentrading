"""Ronda 4 · alta frecuencia — corre las 11 hipótesis pre-registradas (PREREG.md, N=95). @quant.

    python research/round4_hf/run_round4.py            # usa caché
    python research/round4_hf/run_round4.py --refresh  # vuelve a bajar datos

Salida: research/round4_hf/out/results.json, out/<H>_best_daily.csv, out/DONE.
La variante elegida de cada hipótesis es la de mejor Sharpe diario ANTES de OOS_START (2026-06-01);
el OOS se reporta solo para esa variante.
"""
import argparse
import itertools
import json
import os

import numpy as np
import pandas as pd

import hf_lib as L

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def zret(b, win):
    r = b["close"].pct_change()
    return r, r / r.rolling(win).std().shift(1)


def hours_of(b):
    return b.index.hour.to_numpy()


# ----------------------------------------------------------------------------- hypotheses
def h1(D, k, h, side):
    for s in L.PAIRS:
        b = D["h1"][s]
        _, z = zret(b, 168)
        sig = np.where(z <= -k, 1, np.where((z >= k) & (side == "both"), -1, 0))
        yield s, b, sig, h


def h2(D, k, h):
    for s in L.PAIRS:
        b = D["h4"][s]
        _, z = zret(b, 180)
        yield s, b, np.where(z <= -k, 1, np.where(z >= k, -1, 0)), h


def _session(D, s, start_h, end_h, p, mode, exit_h):
    b = D["h1"][s]
    hr = hours_of(b)
    o, c = b["open"], b["close"]
    # session return known at the close of bar starting (end_h-1)
    sess = c / o.shift(end_h - start_h - 1) - 1
    dec = pd.Series(hr == end_h - 1, index=b.index)
    ref = sess[dec].abs()
    thr = ref.rolling(90, min_periods=60).quantile(p / 100).shift(1).reindex(b.index)
    ok = dec & (sess.abs() > thr)
    direction = np.sign(sess) * (1 if mode == "mom" else -1)
    sig = np.where(ok, direction, 0).astype(int)
    return b, sig, exit_h - end_h


def h3(D, p, exit_h):
    for s in L.PAIRS:
        b, sig, hold = _session(D, s, 7, 13, p, "mom", exit_h)
        yield s, b, sig, hold


def h4(D, p, exit_h):
    for s in L.PAIRS:
        b, sig, hold = _session(D, s, 0, 7, p, "rev", exit_h)
        yield s, b, sig, hold


def h5(D, u, win):
    for s in L.PAIRS:
        b = D["h1"][s]
        f = D["funding"][s].sort_index()
        close_t = b.index + pd.Timedelta("1h")
        last_f = f.reindex(close_t, method="ffill").to_numpy()  # funding settled at or before decision time
        hr_close = close_t.hour
        if win == "pre":      # decide at T-2h, enter T-2h, exit T
            dec, hold = (hr_close % 8) == 6, 2
        elif win == "post":   # decide at T, enter T, exit T+2h
            dec, hold = (hr_close % 8) == 0, 2
        else:                 # enter T-2h, exit T+2h
            dec, hold = (hr_close % 8) == 6, 4
        sig = np.where(dec & (last_f >= u), -1, np.where(dec & (last_f <= -u), 1, 0))
        yield s, b, sig, hold


def h6(D, Ld, k):
    for s in L.PAIRS:
        b = D["h1"][s]
        fwd = b["open"].shift(-1) / b["open"] - 1  # return of holding bar i (open i -> open i+1)
        df = pd.DataFrame({"r": fwd, "day": b.index.normalize(), "hr": b.index.hour})
        piv = df.pivot_table(index="day", columns="hr", values="r")
        m = piv.rolling(Ld, min_periods=int(Ld * 0.8)).mean().shift(1)  # only previous days
        rk_hi = m.rank(axis=1, ascending=False)
        rk_lo = m.rank(axis=1, ascending=True)
        want = pd.DataFrame(0, index=m.index, columns=m.columns)
        want[(rk_hi <= k) & (m > 0)] = 1
        want[(rk_lo <= k) & (m < 0)] = -1
        st = want.stack()
        st.index = [d + pd.Timedelta(hours=int(h)) for d, h in st.index]
        target = st.reindex(b.index).fillna(0).to_numpy()  # desired position during bar i
        sig = np.roll(target, -1)  # decide at close of bar i-1 -> enter at open of bar i
        sig[-1] = 0
        yield s, b, sig.astype(int), 1


def h7(D, v, r, h):
    for s in L.PAIRS:
        b = D["k15"][s]
        vz = b["volume"] / b["volume"].rolling(672).median().shift(1)
        _, z = zret(b, 672)
        sig = np.where((vz >= v) & (z <= -r), 1, np.where((vz >= v) & (z >= r), -1, 0))
        yield s, b, sig, h


def h8(D, x, y):
    for s in L.PAIRS:
        b = D["h1"][s]
        oi = D["oi"].get(s)
        if oi is None or len(oi) < 2000:
            continue
        close_t = b.index + pd.Timedelta("1h")
        oi_c = oi.reindex(close_t, method="ffill", tolerance=pd.Timedelta("1h")).to_numpy()
        oi_o = oi.reindex(b.index, method="ffill", tolerance=pd.Timedelta("1h")).to_numpy()
        doi = oi_c / oi_o - 1
        _, z = zret(b, 168)
        z = z.to_numpy()
        sig = np.where((doi <= -x / 100) & (z <= -y), 1, np.where((doi <= -x / 100) & (z >= y), -1, 0))
        yield s, b, sig, 4


def h9(D, R, exit_mode):
    for s in L.PAIRS:
        b = D["k15"][s]
        day = b.index.normalize()
        minute = b.index.hour * 60 + b.index.minute
        in_rng = minute < R * 60
        hi = b["high"].where(in_rng).groupby(day).transform("max")
        lo = b["low"].where(in_rng).groupby(day).transform("min")
        brk = np.where(~in_rng & (b["close"] > hi), 1, np.where(~in_rng & (b["close"] < lo), -1, 0))
        brk = pd.Series(brk, index=b.index)
        first = brk.ne(0) & (brk.ne(0).groupby(day).cumsum() == 1)
        sig = np.where(first, brk, 0)
        bars_to_eod = (96 - (minute // 15) - 1).astype(int)
        hold = bars_to_eod if exit_mode == "eod" else np.full(len(b), 32)
        hold = np.maximum(hold, 0)
        yield s, b, sig, hold


def h10(D, Lh, H):
    closes = pd.DataFrame({s: D["h1"][s]["close"] for s in L.PAIRS}).dropna()
    ret = closes / closes.shift(Lh) - 1
    dec = ((closes.index.hour + 1) % 4) == 0
    ok = ret.notna().all(axis=1)
    worst = ret[ok].idxmin(axis=1).reindex(ret.index)
    best = ret[ok].idxmax(axis=1).reindex(ret.index)
    for s in L.PAIRS:
        b = D["h1"][s].reindex(closes.index)
        sig = np.where(dec & (worst == s) & ret.notna().all(axis=1), 1,
                       np.where(dec & (best == s) & ret.notna().all(axis=1), -1, 0))
        yield s, b, sig, H


def h11(D, k, h):
    btc = D["h1"]["BTCUSDT"]
    rb, zb = zret(btc, 168)
    for s in L.PAIRS[1:]:
        b = D["h1"][s].reindex(btc.index)
        ra = b["close"].pct_change()
        beta = (ra.rolling(720).cov(rb) / rb.rolling(720).var()).shift(1)
        lag_up = (zb >= k) & (ra < 0.5 * beta * rb)
        lag_dn = (zb <= -k) & (ra > 0.5 * beta * rb)
        sig = np.where(lag_up, 1, np.where(lag_dn, -1, 0))
        yield s, b.dropna(), pd.Series(sig, index=btc.index).reindex(b.dropna().index).fillna(0).to_numpy(), h


GRID = {
    "H1": (h1, list(itertools.product([2.5, 3, 3.5], [2, 4, 8], ["long", "both"]))),
    "H2": (h2, list(itertools.product([2, 2.5, 3], [1, 2, 3]))),
    "H3": (h3, list(itertools.product([60, 75, 90], [20, 24]))),
    "H4": (h4, list(itertools.product([60, 75, 90], [13, 16]))),
    "H5": (h5, list(itertools.product([0.0001, 0.0003, 0.0005], ["pre", "post", "both"]))),
    "H6": (h6, list(itertools.product([180, 365], [1, 2]))),
    "H7": (h7, list(itertools.product([3, 4, 5], [2, 3], [4, 8, 16]))),
    "H8": (h8, list(itertools.product([1, 2, 3], [1.5, 2, 2.5]))),
    "H9": (h9, list(itertools.product([2, 4], ["eod", "8h"]))),
    "H10": (h10, list(itertools.product([1, 4, 12], [4, 8]))),
    "H11": (h11, list(itertools.product([2, 3, 4], [1, 2]))),
}
assert sum(len(v[1]) for v in GRID.values()) == L.N_VARIANTS


def run_variant(D, fn, params):
    parts = []
    for s, b, sig, hold in fn(D, *params):
        t = L.trades_from_signals(b, sig, hold, D["funding"][s])
        t["pair"] = s
        parts.append(t)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(
        columns=["t_in", "t_out", "side", "gross", "funding", "net", "pair"])


def regime_split(trades, btc_daily):
    sma = btc_daily["close"].rolling(200).mean()
    bull = (btc_daily["close"] > sma).shift(1)  # regime known at the start of the day
    day = trades["t_in"].dt.normalize()
    reg = bull.reindex(day).to_numpy()
    out = {}
    for name, mask in (("bull", reg == True), ("bear", reg == False)):  # noqa: E712
        t = trades[mask]
        out[name] = {"trades": int(len(t)), "mean_net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else 0.0,
                     "sum_net_pct": round(float(t["net"].sum() * 100 / len(L.PAIRS)), 2)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    raw = L.load(refresh=a.refresh)
    D = {"k15": raw["k15"], "funding": raw["funding"], "oi": raw["oi"],
         "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS},
         "h4": {s: L.resample(raw["k15"][s], "4h") for s in L.PAIRS}}
    btc_daily = L.resample(raw["k15"]["BTCUSDT"], "1D")
    e6 = None
    if os.path.exists(L.EXPLOIT6_CSV):
        e6 = pd.read_csv(L.EXPLOIT6_CSV, index_col=0, parse_dates=True).iloc[:, 0]

    is_end = L.OOS_START - pd.Timedelta("1D")
    all_is_sr, results = [], {"fetched_at": raw["fetched_at"], "n_variants": L.N_VARIANTS, "hyp": {}}
    for hid, (fn, grid) in GRID.items():
        rows = []
        for params in grid:
            t = run_variant(D, fn, params)
            t_is = t[t["t_in"] < L.OOS_START]
            m = L.summarize(t_is, end=is_end)
            all_is_sr.append(m["sharpe"] / np.sqrt(365))
            rows.append({"params": list(params), "is": m, "_t": t})
            print(hid, params, m, flush=True)
        best = max(rows, key=lambda r: r["is"]["sharpe"])
        t = best["_t"]
        t_is, t_oos = t[t["t_in"] < L.OOS_START], t[t["t_in"] >= L.OOS_START]
        mid = L.START + (L.OOS_START - L.START) / 2
        d_is = L.daily_series(t_is, end=is_end)
        d_full = L.daily_series(t)
        top2 = t_is["net"].nlargest(2).index
        res = {
            "grid": [{"params": r["params"], **r["is"]} for r in rows],
            "best_params": best["params"],
            "is": best["is"],
            "oos": L.summarize(t_oos, start=L.OOS_START),
            "h1": L.summarize(t_is[t_is["t_in"] < mid], end=mid),
            "h2": L.summarize(t_is[t_is["t_in"] >= mid], start=mid.normalize(), end=is_end),
            "is_cost_x2_pnl_pct": round(float(L.daily_series(t_is, cost_mult=2, end=is_end).sum() * 100), 2),
            "is_pnl_ex_top2_pct": round(float(t_is.drop(top2)["net"].sum() * 100 / len(L.PAIRS)), 2),
            "grid_sign_positive": int(sum(r["is"]["pnl_port_pct"] > 0 for r in rows)),
            "regimes_is": regime_split(t_is, btc_daily),
            "corr_exploit6": (round(float(d_full.corr(e6.reindex(d_full.index).fillna(0))), 3)
                              if e6 is not None else None),
            "_d_is": d_is,
        }
        results["hyp"][hid] = res
        d_full.to_csv(os.path.join(OUT, f"{hid}_best_daily.csv"), header=["ret"])
        t.drop(columns="legs").to_csv(os.path.join(OUT, f"{hid}_best_trades.csv"), index=False)

    sr_std = float(np.std(all_is_sr))
    for hid, res in results["hyp"].items():
        res["dsr"] = round(L.deflated_sharpe(res.pop("_d_is"), sr_std, L.N_VARIANTS), 3)
    with open(os.path.join(OUT, "results.json"), "w") as f:
        json.dump(results, f, indent=1, default=str)
    open(os.path.join(OUT, "DONE"), "w").write(pd.Timestamp.now("UTC").isoformat())
    print("done")


if __name__ == "__main__":
    main()
