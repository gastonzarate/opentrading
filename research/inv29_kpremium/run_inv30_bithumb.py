"""Familia Investigación #30 · BL1 listados KRW de Bithumb → perp cubierto con β·BTC. Reglas: PREREG_INV30_bithumb.md.
Reutiliza trades/tstats de run_inv29_kpremium.py (mismo esquema de costos, funding y β) y K (inv18) para Sharpe, WF y DSR.
Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv29_kpremium/run_inv30_bithumb.py → out30/results.json y out30/DONE."""
import json, os, sys
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_inv29_kpremium as P  # noqa: E402
K = P.K
OUT = os.path.join(HERE, "out30")
N_VIGENTE = 961
REPS = int(os.environ.get("INV30_REPS", "200"))
OOS, END, IS_END, CUT = K.OOS, K.END, K.IS_END, K.CUT
rng = np.random.default_rng(30)
VARIANTS = [(side, H) for side in (+1, -1) for H in (1, 3)]
LAG0 = 0


def load():
    D, C, Q = K.load_market()
    idx = C.index
    eps = json.load(open(os.path.join(HERE, "data", "bithumb_count.json")))["episodios"]
    # Las velas diarias de Bithumb son días KST: candle_date_time_utc[:10] es el día KST − 1 (15:00 UTC). Se usa el día KST
    # (= fecha UTC + 1), que nunca es anterior al listado (corrección de mirada al futuro, ver enmienda en el pre-registro).
    eps = [(f"{t}USDT", pd.Timestamp(d) + pd.Timedelta(days=1)) for t, d in eps if f"{t}USDT" in C.columns]
    syms = sorted({s for s, _ in eps})
    R = C[syms].pct_change(fill_method=None)
    F = pd.DataFrame({s: K.daily_funding(D, s, idx) for s in syms})
    rb = C["BTCUSDT"].pct_change(fill_method=None); fb = K.daily_funding(D, "BTCUSDT", idx)
    beta = pd.DataFrame({c: R[c].rolling(60, min_periods=40).cov(rb) / rb.rolling(60, min_periods=40).var() for c in syms}).shift(1).fillna(1.0)
    elig = R.notna() & R.notna().cumsum().ge(7)
    sma = C["BTCUSDT"].rolling(200, min_periods=200).mean()
    return dict(C=C, R=R, F=F, rb=rb, fb=fb, beta=beta, elig=elig, bull=(C["BTCUSDT"] > sma), eps=eps)


def events(M, lag=LAG0):
    idx = set(M["R"].index)
    return [(d + pd.Timedelta(days=lag), s, d) for s, d in M["eps"] if d + pd.Timedelta(days=lag) in idx]


def main():
    os.makedirs(OUT, exist_ok=True)
    M = load(); idx = M["R"].index
    res = {"n_vigente": N_VIGENTE, "tokens": len({s for s, _ in M["eps"]}), "variants": {}}
    bts, starts = {}, {}
    bull, bear = M["bull"].to_dict(), (~M["bull"]).to_dict()
    ev = events(M)
    for side, H in VARIANTS:
        name = f"BL1_{'seguir' if side > 0 else 'revertir'}_H{H}"
        tr, daily = P.trades(ev, M, side, H)
        start = min(v[0] for v in tr); starts[name] = start; bts[name] = pd.DataFrame({"pnl": daily})
        isd = daily.loc[start:IS_END]; tis = [v for v in tr if v[0] <= IS_END]
        realm = np.mean([v[2] for v in tis])
        cnt = pd.Series([v[1] for v in tis]).value_counts()
        el = {c: idx[(M["elig"][c] & (idx <= IS_END - pd.Timedelta(days=H + 1))).values] for c in cnt.index}
        pm = []
        for _ in range(REPS):
            pe = [(d, c, d) for c, n in cnt.items() for d in rng.choice(el[c], size=min(n, len(el[c])), replace=False)]
            pm.append(np.mean([v[2] for v in P.trades(pe, M, side, H)[0]]))
        top = sorted(v[2] for v in tis)
        evIS = [e for e in ev if e[0] <= IS_END]
        rob = {"H2": P.tstats(P.trades(ev, M, side, 2)[0], start, IS_END).get("net_per_trade_pct"),
               "lag1": P.tstats(P.trades(events(M, 1), M, side, H)[0], start, IS_END).get("net_per_trade_pct")}
        res["variants"][name] = {
            "IS": {**P.tstats(tr, start, IS_END), "sharpe_daily": round(K.sharpe(isd), 3), "maxdd_pct": round(K.max_dd(isd) * 100, 2)},
            "OOS": P.tstats(tr, OOS, END), "is_start": str(start.date()),
            "cost2_IS": P.tstats(P.trades(evIS, M, side, H, 2.0)[0], start, IS_END), "robustez_net_per_trade_pct": rob,
            "sin_top10_IS_net_per_trade_pct": round(float(np.mean(top[:-10])) * 100, 3), "halves_IS_pct": K.halves(isd),
            "placebo_p": round(float(np.mean([p >= realm for p in pm])), 3), "placebo_mean_pct": round(float(np.mean(pm)) * 100, 3),
            "pre2025_IS": P.tstats(tr, start, CUT - pd.Timedelta("1D")), "y2025_26_IS": P.tstats(tr, CUT, IS_END),
            "btc_bull_IS": P.tstats(tr, start, IS_END, bull), "btc_bear_IS": P.tstats(tr, start, IS_END, bear),
            "episodes_IS": len(tis), "tokens_with_events": int(cnt.size)}
        print(name, json.dumps(res["variants"][name]["IS"]), "placebo", res["variants"][name]["placebo_p"], flush=True)
    sr = [K.sharpe(bts[n].loc[starts[n]:IS_END, "pnl"]) for n in bts]
    sd = float(np.std(sr, ddof=1)); res["sr_std_ann_IS"] = round(sd, 3); res["sr_IS"] = dict(zip(bts, [round(x, 3) for x in sr]))
    for n in bts: res["variants"][n]["dsr"] = round(K.dsr(bts[n].loc[starts[n]:END, "pnl"], sd, N_VIGENTE), 4)
    names = list(bts); first = max(starts.values()) + pd.Timedelta(days=730)
    w, segs = K.wf([bts[n].reindex(idx).fillna(0.0) for n in names], first)
    res["wf"] = {"variants": names, "sharpe": round(K.sharpe(w["pnl"]), 3), "pnl_pct": round(w["pnl"].sum() * 100, 2), "segments": segs}
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    open(os.path.join(OUT, "DONE"), "w").write("ok")


if __name__ == "__main__":
    main()
