"""Familia Investigación #29 · KP1 prima coreana propia por alt → perp cubierto con β·BTC. Reglas: PREREG_INV29_kpremium.md (a4ef610).
Reutiliza costos, métricas, walk-forward y DSR de research/inv18_stbl/run_inv18_stbl.py y el esquema de trades de Inv #24 (MR2), con lado ±1.
Baja primero las velas OOS de Upbit (data/oos/KRW-*.json, 2026-04 → 2026-10-31).
Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv29_kpremium/run_inv29_kpremium.py → out/results.json y out/DONE."""
import json, os, sys, time, urllib.request
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "inv18_stbl"))
import run_inv18_stbl as K  # noqa: E402
OUT = os.path.join(HERE, "out")
DATA = os.path.join(HERE, "data")
N_VIGENTE = 925
REPS = int(os.environ.get("INV29_REPS", "200"))
OOS, END, IS_END, CUT, RT = K.OOS, K.END, K.IS_END, K.CUT, K.RT
rng = np.random.default_rng(29)
VARIANTS = [(side, k) for side in (+1, -1) for k in (3, 5)]
H0, LAG0 = 2, 1


def get(url):
    for _ in range(5):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=20))
        except Exception:
            time.sleep(1.5)
    return []


def upbit(market):
    rows = json.load(open(os.path.join(DATA, f"{market}.json")))
    os.makedirs(os.path.join(DATA, "oos"), exist_ok=True)
    p = os.path.join(DATA, "oos", f"{market}.json")
    if not os.path.exists(p):
        b = get(f"https://api.upbit.com/v1/candles/days?market={market}&count=200&to=2026-11-01T00:00:00Z"); time.sleep(0.12)
        json.dump([(r["candle_date_time_utc"][:10], r["trade_price"], r["candle_acc_trade_price"]) for r in b], open(p, "w"))
    rows = rows + json.load(open(p))
    df = pd.DataFrame(rows, columns=["d", "px", "vol"]).drop_duplicates("d").set_index("d").sort_index()
    df.index = pd.to_datetime(df.index)
    return df


def load():
    D, C, Q = K.load_market()
    idx = C.index
    bu = upbit("KRW-BTC")["px"].reindex(idx)
    ref = bu / C["BTCUSDT"]
    DEV, VOL = {}, {}
    for f in sorted(os.listdir(DATA)):
        if not (f.startswith("KRW-") and f.endswith(".json")) or f == "KRW-BTC.json": continue
        t = f[4:-5]; s = f"{t}USDT"
        if s not in C.columns: continue
        u = upbit(f"KRW-{t}").reindex(idx)
        if u["px"].notna().sum() < 120: continue
        prem = u["px"] / C[s] / ref - 1
        DEV[s] = prem - prem.rolling(30, min_periods=20).median().shift(1)
        VOL[s] = u["vol"]
    DEV, VOL = pd.DataFrame(DEV), pd.DataFrame(VOL)
    syms = list(DEV.columns)
    R = C[syms].pct_change(fill_method=None)
    F = pd.DataFrame({s: K.daily_funding(D, s, idx) for s in syms})
    rb = C["BTCUSDT"].pct_change(fill_method=None); fb = K.daily_funding(D, "BTCUSDT", idx)
    beta = pd.DataFrame({c: R[c].rolling(60, min_periods=40).cov(rb) / rb.rolling(60, min_periods=40).var() for c in syms}).shift(1).fillna(1.0)
    elig = (VOL >= 1e9) & DEV.notna() & R.notna()
    sma = C["BTCUSDT"].rolling(200, min_periods=200).mean()
    return dict(C=C, R=R, F=F, rb=rb, fb=fb, beta=beta, DEV=DEV, elig=elig, bull=(C["BTCUSDT"] > sma))


def events(M, k, lag=LAG0):
    """Lista (t_entrada, sym, d_señal). t_entrada = d + lag días (cierre)."""
    ev, idx = [], M["DEV"].index
    hit = (M["DEV"] >= k / 100) & M["elig"]
    for c in hit.columns:
        last = None
        for d in idx[hit[c].values]:
            if last is None or (d - last).days >= 7:
                t = d + pd.Timedelta(days=lag)
                if t in idx: ev.append((t, c, d))
                last = d
    return ev


def trades(ev, M, side, H, cm=1.0):
    R, F, rb, fb, beta = M["R"], M["F"], M["rb"], M["fb"], M["beta"]
    out = []; daily = pd.Series(0.0, index=R.index); pos = {d: i for i, d in enumerate(R.index)}
    for t, c, d0 in ev:
        i = pos[t]; seg = slice(i + 1, i + 1 + H)
        r = R[c].iloc[seg]
        if len(r) < H or r.isna().any(): continue
        b = beta[c].iloc[i]
        g = side * (r.values - b * rb.iloc[seg].fillna(0).values)
        fu = -side * (F[c].iloc[seg].fillna(0).values - b * fb.iloc[seg].fillna(0).values)  # largo paga funding positivo
        dd = g + fu; dd[0] -= RT * cm * (1 + abs(b)) / 2; dd[-1] -= RT * cm * (1 + abs(b)) / 2
        daily.iloc[seg] += dd * 0.1
        out.append((t, c, float(dd.sum()), float(g.sum()), d0))
    return out, daily


def tstats(tr, a, z, mask=None):
    x = [v for v in tr if a <= v[0] <= z and (mask is None or bool(mask.get(v[0], False)))]
    if not x: return {"trades": 0}
    n = np.array([v[2] for v in x]); g = np.array([v[3] for v in x]); wk = max(1e-9, (z - a).days / 7)
    return {"trades": len(x), "ops_week": round(len(x) / wk, 2), "net_per_trade_pct": round(n.mean() * 100, 3), "gross_per_trade_pct": round(g.mean() * 100, 3),
            "median_net_pct": round(float(np.median(n)) * 100, 3), "hit": round(float((n > 0).mean()), 3), "sum_net_pct": round(n.sum() * 100, 2)}


def main():
    os.makedirs(OUT, exist_ok=True)
    M = load(); idx = M["R"].index
    res = {"n_vigente": N_VIGENTE, "tokens": M["DEV"].shape[1], "variants": {}}
    bts, starts = {}, {}
    bull = M["bull"].to_dict()
    bear = (~M["bull"]).to_dict()
    for side, k in VARIANTS:
        name = f"KP1_{'seguir' if side > 0 else 'revertir'}_k{k}"
        ev = events(M, k); tr, daily = trades(ev, M, side, H0)
        start = min(v[0] for v in tr); starts[name] = start; bts[name] = pd.DataFrame({"pnl": daily})
        isd = daily.loc[start:IS_END]; tis = [v for v in tr if v[0] <= IS_END]
        realm = np.mean([v[2] for v in tis])
        cnt = pd.Series([v[1] for v in tis]).value_counts()
        el = {c: idx[(M["elig"][c] & (idx <= IS_END - pd.Timedelta(days=H0 + LAG0))).values] for c in cnt.index}
        pm = []
        for _ in range(REPS):
            pe = [(d + pd.Timedelta(days=LAG0), c, d) for c, n in cnt.items() for d in rng.choice(el[c], size=min(n, len(el[c])), replace=False)]
            pm.append(np.mean([v[2] for v in trades(pe, M, side, H0)[0]]))
        top = sorted(v[2] for v in tis)
        evIS = [e for e in ev if e[0] <= IS_END]
        rob = {}
        for lab, kk, H, lag in [("H1", k, 1, LAG0), ("H3", k, 3, LAG0), ("k-20%", k * 0.8, H0, LAG0), ("k+20%", k * 1.2, H0, LAG0), ("lag0", k, H0, 0)]:
            rob[lab] = tstats(trades(events(M, kk, lag), M, side, H)[0], start, IS_END).get("net_per_trade_pct")
        res["variants"][name] = {
            "IS": {**tstats(tr, start, IS_END), "sharpe_daily": round(K.sharpe(isd), 3), "maxdd_pct": round(K.max_dd(isd) * 100, 2)},
            "OOS": tstats(tr, OOS, END), "is_start": str(start.date()),
            "cost2_IS": tstats(trades(evIS, M, side, H0, 2.0)[0], start, IS_END), "robustez_net_per_trade_pct": rob,
            "sin_top10_IS_net_per_trade_pct": round(float(np.mean(top[:-10])) * 100, 3), "halves_IS_pct": K.halves(isd),
            "placebo_p": round(float(np.mean([p >= realm for p in pm])), 3), "placebo_mean_pct": round(float(np.mean(pm)) * 100, 3),
            "pre2025_IS": tstats(tr, start, CUT - pd.Timedelta("1D")), "y2025_26_IS": tstats(tr, CUT, IS_END),
            "btc_bull_IS": tstats(tr, start, IS_END, bull), "btc_bear_IS": tstats(tr, start, IS_END, bear),
            "episodes_IS": len(tis), "tokens_with_events": int(cnt.size)}
        print(name, json.dumps(res["variants"][name]["IS"]), "placebo", res["variants"][name]["placebo_p"], flush=True)
        if side > 0 and k == 3:
            pd.DataFrame([(str(v[4].date()), str(v[0].date()), v[1], v[2], v[3]) for v in tr], columns=["d_senal", "t_entrada", "sym", "net", "gross"]).to_csv(os.path.join(OUT, "trades_seguir_k3.csv"), index=False)
    sr = [K.sharpe(bts[n].loc[starts[n]:IS_END, "pnl"]) for n in bts]
    sd = float(np.std(sr, ddof=1)); res["sr_std_ann_IS"] = round(sd, 3); res["sr_IS"] = dict(zip(bts, [round(x, 3) for x in sr]))
    for n in bts: res["variants"][n]["dsr"] = round(K.dsr(bts[n].loc[starts[n]:END, "pnl"], sd, N_VIGENTE), 4)
    names = list(bts); first = max(starts.values()) + pd.Timedelta(days=730)
    w, segs = K.wf([bts[n].reindex(idx).fillna(0.0) for n in names], first)
    res["wf"] = {"variants": names, "sharpe": round(K.sharpe(w["pnl"]), 3), "pnl_pct": round(w["pnl"].sum() * 100, 2), "segments": segs}
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    open(os.path.join(OUT, "DONE"), "w").write("ok")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
