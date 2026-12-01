"""Familia Investigación #21 · D1-D2 ajuste de dificultad de BTC. Reglas: PREREG_INV21_difficulty.md (fbef815).
Reutiliza costos, métricas, walk-forward y DSR de research/inv18_stbl/run_inv18_stbl.py.
Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv21_difficulty/run_inv21_difficulty.py → out/results.json y DONE."""
import json, os, sys
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "inv18_stbl"))
import run_inv18_stbl as K  # noqa: E402
OUT = os.path.join(HERE, "out")
N_VIGENTE = 909
REPS = int(os.environ.get("INV21_REPS", "200"))
OOS, END, IS_END, CUT, RT = K.OOS, K.END, K.IS_END, K.CUT, K.RT
IS_START = pd.Timestamp("2020-01-01")
rng = np.random.default_rng(21)


def load_events(idx):
    a = json.load(open(os.path.join(HERE, "diff_adj.json")))
    e = pd.DataFrame(a, columns=["ts", "h", "d", "ratio"])
    e["t"] = pd.to_datetime(e["ts"], unit="s").dt.normalize()
    e = e[(e["t"] >= IS_START) & (e["t"] <= END) & (e["t"].isin(idx))].sort_values("t")
    e["lr"] = np.log(e["ratio"])
    return e


def signals(e, kind):
    if kind == "D1":
        return [(t, -1 if lr > 0 else 1) for t, lr in zip(e["t"], e["lr"]) if lr != 0]
    isl = e[e["t"] <= IS_END]["lr"]; lo, hi = isl.quantile(1 / 3), isl.quantile(2 / 3)
    return [(t, -1 if lr >= hi else 1) for t, lr in zip(e["t"], e["lr"]) if lr >= hi or lr <= lo]


def trades(ev, r, f, H, cm=1.0, idx=None):
    pos = {d: i for i, d in enumerate(r.index)}
    out = []; daily = pd.Series(0.0, index=r.index)
    for t, s in ev:
        i = pos[t]; seg = slice(i + 1, i + 1 + H)
        rr = r.iloc[seg]
        if len(rr) < H or rr.isna().any(): continue
        g = s * rr.values
        d = g - s * f.iloc[seg].values
        d[0] -= RT * cm / 2; d[-1] -= RT * cm / 2
        daily.iloc[seg] += d
        out.append((t, s, float(d.sum()), float(g.sum())))
    return out, daily


def tstats(tr, a, z):
    x = [v for v in tr if a <= v[0] <= z]
    if not x: return {"trades": 0}
    n = np.array([v[2] for v in x]); g = np.array([v[3] for v in x])
    wk = max(1e-9, (z - a).days / 7)
    return {"trades": len(x), "ops_week": round(len(x) / wk, 2), "net_per_trade_pct": round(n.mean() * 100, 3),
            "gross_per_trade_pct": round(g.mean() * 100, 3), "hit": round(float((n > 0).mean()), 3), "sum_net_pct": round(n.sum() * 100, 2),
            "shorts": int(sum(1 for v in x if v[1] < 0)), "longs": int(sum(1 for v in x if v[1] > 0))}


def main():
    os.makedirs(OUT, exist_ok=True)
    D, C, Q = K.load_market()
    rb = C["BTCUSDT"].pct_change(fill_method=None); fb = K.daily_funding(D, "BTCUSDT", C.index)
    re_ = C["ETHUSDT"].pct_change(fill_method=None); fe = K.daily_funding(D, "ETHUSDT", C.index)
    beta = (rb.rolling(60, min_periods=40).cov(re_) / re_.rolling(60, min_periods=40).var()).shift(1).fillna(1.0)
    rres = rb - beta * re_; fres = fb - beta * fe  # BTC − β·ETH (costo de la pata extra en cm)
    e = load_events(C.index)
    res = {"n_vigente": N_VIGENTE, "events_IS": int((e["t"] <= IS_END).sum()), "events_OOS": int((e["t"] >= OOS).sum()), "variants": {}}
    days_is = rb.index[(rb.index >= IS_START) & (rb.index <= IS_END - pd.Timedelta(days=7))]
    bts = {}
    for kind in ("D1", "D2"):
        ev = signals(e, kind)
        for H in (3, 7):
            name = f"{kind}_H{H}"
            tr, daily = trades(ev, rb, fb, H); bts[name] = pd.DataFrame({"pnl": daily})
            tis = [v for v in tr if v[0] <= IS_END]; isd = daily.loc[IS_START:IS_END]
            realm = np.mean([v[2] for v in tis]); dirs = [v[1] for v in tis]
            pm = []
            for _ in range(REPS):
                pe = list(zip(rng.choice(days_is, size=len(dirs), replace=False), dirs))
                pm.append(np.mean([v[2] for v in trades(pe, rb, fb, H)[0]]))
            top = sorted(v[2] for v in tis)
            res["variants"][name] = {
                "IS": {**tstats(tr, IS_START, IS_END), "sharpe_daily": round(K.sharpe(isd), 3), "maxdd_pct": round(K.max_dd(isd) * 100, 2)},
                "OOS": tstats(tr, OOS, END),
                "placebo_p": round(float(np.mean([p >= realm for p in pm])), 3), "placebo_mean_pct": round(float(np.mean(pm)) * 100, 3),
                "sin_top10_IS_net_per_trade_pct": round(float(np.mean(top[:-10])) * 100, 3), "halves_IS_pct": K.halves(isd),
                "pre2025_IS": tstats(tr, IS_START, CUT - pd.Timedelta("1D")), "y2025_26_IS": tstats(tr, CUT, IS_END),
                "cost2_IS": tstats(trades(ev, rb, fb, H, 2.0)[0], IS_START, IS_END),
                "ctrl_ETH_IS": tstats(trades(ev, re_, fe, H)[0], IS_START, IS_END),
                "ctrl_BTC_minus_bETH_IS": tstats(trades(ev, rres, fres, H, 2.0)[0], IS_START, IS_END)}
            print(name, json.dumps(res["variants"][name]["IS"]), flush=True)
    sr = [K.sharpe(bts[n].loc[IS_START:IS_END, "pnl"]) for n in bts]
    sd = float(np.std(sr, ddof=1)); res["sr_std_ann_IS"] = round(sd, 3); res["sr_IS"] = dict(zip(bts, [round(x, 3) for x in sr]))
    for n in bts: res["variants"][n]["dsr"] = round(K.dsr(bts[n].loc[IS_START:END, "pnl"], sd, N_VIGENTE), 4)
    names = list(bts)
    w, segs = K.wf([bts[n].reindex(C.index).fillna(0.0) for n in names], IS_START + pd.Timedelta(days=730))
    res["wf"] = {"variants": names, "sharpe": round(K.sharpe(w["pnl"]), 3), "pnl_pct": round(w["pnl"].sum() * 100, 2), "segments": segs}
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    open(os.path.join(OUT, "DONE"), "w").write("ok")
    print(json.dumps({k: v for k, v in res.items() if k != "variants"}, indent=1))


if __name__ == "__main__":
    main()
