"""Familia Investigación #24 · MR1-MR2 tasa de préstamo de margen cruzado de Binance por token. Reglas: PREREG_INV24_marginrate.md (bc51abf).
Copia del runner de Inv #19 (run_inv19_aave.py) cambiando datos (data/rates/*.json), señal (log de la tasa, sin exclusión por reward), N y corte pre-2023;
agrega la correlación de rangos con la señal B2 de Inv #19.
Reutiliza costos, métricas, walk-forward y DSR de research/inv18_stbl/run_inv18_stbl.py.
Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv19_aave/run_inv24_marginrate.py → out/results.json y DONE."""
import json, os, sys, pathlib
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "inv18_stbl"))
import run_inv18_stbl as K  # noqa: E402
OUT = os.path.join(HERE, "out")
C18 = pathlib.Path.home() / ".cache/opentrading_inv18"
N_VIGENTE = 921
REPS = int(os.environ.get("INV24_REPS", "200"))
OOS, END, IS_END, CUT, RT, LAG = K.OOS, K.END, K.IS_END, K.CUT, K.RT, K.LAG
rng = np.random.default_rng(24)
P23 = pd.Timestamp("2023-01-01")
ALIAS = {"WETH": "ETH", "WBTC": "BTC", "WAVAX": "AVAX", "WMATIC": "MATIC", "WPOL": "POL", "WBNB": "BNB", "WS": "S"}
PROJ = ("aave-v3", "aave-v2", "compound-v3", "spark", "radiant-v2", "venus-core-pool")


RATES = pathlib.Path(HERE) / "data" / "rates"
STABLE = {"USDT", "USDC", "FDUSD", "TUSD", "BUSD", "DAI", "USDP", "USDE", "BTC"}


def asset_of(sym):
    b = sym[:-4]
    for p in ("1000000", "10000", "1000"):
        if b.startswith(p) and len(b) > len(p):
            return b[len(p):]
    return b


def load_rates(cols, idx):
    """Tasa diaria media (vigente hora por hora) por perp; Rw vacío (no hay reward en margen)."""
    A = {}
    for c in cols:
        if not c.endswith("USDT"): continue
        a = asset_of(c)
        f = RATES / f"{a}.json"
        if a in STABLE or not f.exists() or c in A: continue
        rows = json.loads(f.read_text())
        if len(rows) < 50: continue
        s = pd.Series({pd.to_datetime(t, unit="ms", utc=True): v for t, v in rows}).sort_index()
        d = s.resample("1h").last().ffill().resample("1D").mean().tz_localize(None)
        A[c] = d.reindex(idx)
    A = pd.DataFrame(A)
    return A, pd.DataFrame(0.0, index=A.index, columns=A.columns)


def zsig(A, Rw, win=90):
    x = np.log(A.clip(lower=1e-7))
    fl = x - x.shift(7)
    h = fl.shift(7)
    m = h.rolling(win, min_periods=60).mean(); sd = h.rolling(win, min_periods=60).std(ddof=0)
    z = (fl - m) / sd.where(sd > 0)
    return z.replace([np.inf, -np.inf], np.nan).shift(LAG)


def weights_xs(S, R, H, shuffle=False):
    alive = (R.notna() & R.shift(-1).notna()).values; Sv = S.values
    W = np.full(S.shape, np.nan)
    sun = np.where(S.index.dayofweek == 6)[0]
    if H == 14: sun = sun[::2]
    for i in sun:
        ok = alive[i] & ~np.isnan(Sv[i]); cols = np.where(ok)[0]; row = np.zeros(S.shape[1])
        if len(cols) >= K.MIN_COINS:
            a = Sv[i, cols].copy()
            if shuffle: a = rng.permutation(a)
            n = max(1, int(round(len(cols) / 3))); o = np.argsort(a, kind="stable")
            row[cols[o[-n:]]] = -0.5 / n  # mayor alza de demanda de préstamo: corto
            row[cols[o[:n]]] = 0.5 / n
        W[i] = row
    return pd.DataFrame(W, index=S.index, columns=S.columns).ffill().fillna(0.0)


def bt_xs(S, R, F, H, cm=1.0, shuffle=False):
    W = weights_xs(S, R, H, shuffle); b = K.run_w(W, R, F, cm)
    reb = (W.diff().abs().sum(axis=1) > 0) | ((W.abs().sum(axis=1) > 0) & (W.shift(1).abs().sum(axis=1) == 0))
    b["op"] = reb.shift(1, fill_value=False).astype(float)
    b["legs"] = 0
    return b, W


def beta_btc(R, rb):
    return pd.DataFrame({c: R[c].rolling(60, min_periods=40).cov(rb) / rb.rolling(60, min_periods=40).var() for c in R.columns}).shift(1).fillna(1.0)


def events(S, R):
    ev = []
    for c in S.columns:
        last = None
        for t in S.index[(S[c] >= 2).values]:
            if last is None or (t - last).days >= 7:
                ev.append((t, c)); last = t
    return ev


def trades(ev, R, F, rb, fb, beta, H, cm=1.0):
    """Corto token + largo β·BTC desde el cierre de t, H días. Devuelve lista (t, c, neto, bruto) y pnl diario."""
    out = []; daily = pd.Series(0.0, index=R.index)
    pos = {d: i for i, d in enumerate(R.index)}
    for t, c in ev:
        i = pos[t]; seg = slice(i + 1, i + 1 + H)
        r = R[c].iloc[seg]; 
        if len(r) < H or r.isna().any(): continue
        bt_ = beta[c].iloc[i]
        g = -(r.values) + bt_ * rb.iloc[seg].fillna(0).values
        fu = F[c].iloc[seg].values - bt_ * fb.iloc[seg].values  # corto cobra funding positivo
        cost = RT * cm * (1 + abs(bt_))
        d = g + fu; d[0] -= cost / 2; d[-1] -= cost / 2
        daily.iloc[seg] += d * 0.1
        out.append((t, c, float(d.sum()), float(g.sum())))
    return out, daily


def tstats(tr, a, z):
    x = [v for v in tr if a <= v[0] <= z]
    if not x: return {"trades": 0}
    n = np.array([v[2] for v in x]); g = np.array([v[3] for v in x])
    wk = max(1e-9, (z - a).days / 7)
    return {"trades": len(x), "ops_week": round(len(x) / wk, 2), "net_per_trade_pct": round(n.mean() * 100, 3), "gross_per_trade_pct": round(g.mean() * 100, 3),
            "median_net_pct": round(float(np.median(n)) * 100, 3), "hit": round(float((n > 0).mean()), 3), "sum_net_pct": round(n.sum() * 100, 2)}


def main():
    os.makedirs(OUT, exist_ok=True)
    D, C, Q = K.load_market()
    A, Rw = load_rates(C.columns, C.index)
    syms = list(A.columns)
    R = C[syms].pct_change(fill_method=None); F = pd.DataFrame({s: K.daily_funding(D, s, C.index) for s in syms})
    rb = C["BTCUSDT"].pct_change(fill_method=None); fb = K.daily_funding(D, "BTCUSDT", C.index); beta = beta_btc(R, rb)
    res = {"n_vigente": N_VIGENTE, "tokens": len(syms), "variants": {}}
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "inv19_aave")); import run_inv19_aave as B
        A19, R19 = B.load_yields(C.columns, C.index); z19 = B.zsig(A19, R19)
        zz = zsig(A, None).where(R.notna()); com = [c for c in z19.columns if c in zz.columns]
        wk = zz.index[zz.index.dayofweek == 6]
        cs = [zz.loc[t, com].corr(z19.loc[t, com], method="spearman") for t in wk if zz.loc[t, com].notna().sum() >= 5 and z19.loc[t, com].notna().sum() >= 5]
        cs = [x for x in cs if pd.notna(x)]
        res["rank_corr_B2"] = {"tokens_common": len(com), "weeks": len(cs), "mean": round(float(np.mean(cs)), 3) if cs else None}
    except Exception as e:
        res["rank_corr_B2"] = {"error": repr(e)}
    print("corr B2", res["rank_corr_B2"], flush=True)
    bts, starts = {}, {}
    for H in (7, 14):
        S = zsig(A, Rw).where(R.notna())
        name = f"MR1_XS_H{H}"; b, W = bt_xs(S, R, F, H)
        start = W.index[(W.abs().sum(axis=1) > 0).values.argmax()]; starts[name], bts[name] = start, b
        isb = b.loc[start:IS_END]; real = K.sharpe(isb["pnl"])
        per = isb["pnl"].groupby(isb["op"].cumsum()).sum()
        pl = [K.sharpe(bt_xs(S, R, F, H, shuffle=True)[0].loc[start:IS_END, "pnl"]) for _ in range(REPS)]
        WS = W.clip(upper=0); held = WS.shift(1).fillna(0); hb = (held * beta).sum(axis=1)
        sh = ((held * R.fillna(0)).sum(axis=1) - hb * rb.fillna(0) - (held * F).sum(axis=1) + hb * fb
              - (WS.diff().abs().fillna(WS.abs()).sum(axis=1) + hb.diff().abs().fillna(0)).shift(1).fillna(0) * RT / 2).loc[start:IS_END]
        res["variants"][name] = {"IS": K.summ(b, start, IS_END), "OOS": K.summ(b, OOS, END), "is_start": str(start.date()),
            "cost2_IS": K.summ(bt_xs(S, R, F, H, 2.0)[0], start, IS_END)["pnl_pct"],
            "rob_win78": K.summ(bt_xs(zsig(A, Rw, 78).where(R.notna()), R, F, H)[0], start, IS_END)["sharpe"],
            "rob_win116": K.summ(bt_xs(zsig(A, Rw, 116).where(R.notna()), R, F, H)[0], start, IS_END)["sharpe"],
            "sin_top10_IS_pct": round(float(per.sort_values().iloc[:-10].sum()) * 100, 2), "halves_IS_pct": K.halves(isb["pnl"]),
            "placebo_p": round(float(np.mean([p >= real for p in pl])), 3),
            "pre2023_IS": K.summ(b, start, P23 - pd.Timedelta("1D")), "y2023_24_IS": K.summ(b, P23, CUT - pd.Timedelta("1D")), "pre2025_IS": K.summ(b, start, CUT - pd.Timedelta("1D")), "y2025_26_IS": K.summ(b, CUT, IS_END),
            "short_beta_btc_IS": {"pnl_pct": round(sh.sum() * 100, 2), "sharpe": round(K.sharpe(sh), 3)}}
        print(name, json.dumps(res["variants"][name]["IS"]), flush=True)
    for H in (7, 14):
        name = f"MR2_Z_H{H}"; S = zsig(A, Rw).where(R.notna()); ev = events(S, R)
        tr, daily = trades(ev, R, F, rb, fb, beta, H)
        start = min(t for t, _ in ev); starts[name] = start
        b = pd.DataFrame({"pnl": daily}); bts[name] = b
        isd = daily.loc[start:IS_END]; real = K.sharpe(isd)
        tis = [v for v in tr if v[0] <= IS_END]
        # placebo: mismas cantidades por token, fechas al azar entre sus días elegibles en IS
        elig = {c: S.index[(S[c].notna() & (S.index <= IS_END - pd.Timedelta(days=H))).values] for c in S.columns}
        cnt = pd.Series([c for t, c in ev if t <= IS_END]).value_counts()
        pm = []
        for _ in range(REPS):
            pe = [(t, c) for c, n in cnt.items() for t in rng.choice(elig[c], size=n, replace=False)]
            ptr, _ = trades(pe, R, F, rb, fb, beta, H); pm.append(np.mean([v[2] for v in ptr]))
        realm = np.mean([v[2] for v in tis])
        top = sorted(v[2] for v in tis)
        ev78 = events(zsig(A, Rw, 78).where(R.notna()), R); ev108 = events(zsig(A, Rw, 116).where(R.notna()), R)
        res["variants"][name] = {"IS": {**tstats(tr, start, IS_END), "sharpe_daily": round(real, 3), "maxdd_pct": round(K.max_dd(isd) * 100, 2)},
            "OOS": tstats(tr, OOS, END), "is_start": str(start.date()),
            "cost2_IS": tstats(trades([e for e in ev if e[0] <= IS_END], R, F, rb, fb, beta, H, 2.0)[0], start, IS_END),
            "rob_win78": tstats(trades(ev78, R, F, rb, fb, beta, H)[0], start, IS_END)["net_per_trade_pct"],
            "rob_win116": tstats(trades(ev108, R, F, rb, fb, beta, H)[0], start, IS_END)["net_per_trade_pct"],
            "sin_top10_IS_net_per_trade_pct": round(float(np.mean(top[:-10])) * 100, 3), "halves_IS_pct": K.halves(isd),
            "placebo_p": round(float(np.mean([p >= realm for p in pm])), 3), "placebo_mean_pct": round(float(np.mean(pm)) * 100, 3),
            "pre2023_IS": tstats(tr, start, P23 - pd.Timedelta("1D")), "y2023_24_IS": tstats(tr, P23, CUT - pd.Timedelta("1D")), "pre2025_IS": tstats(tr, start, CUT - pd.Timedelta("1D")), "y2025_26_IS": tstats(tr, CUT, IS_END),
            "episodes_IS": len(tis), "tokens_with_events": int(cnt.size)}
        print(name, json.dumps(res["variants"][name]["IS"]), flush=True)
    sr = [K.sharpe(bts[n].loc[starts[n]:IS_END, "pnl"]) for n in bts]
    sd = float(np.std(sr, ddof=1)); res["sr_std_ann_IS"] = round(sd, 3); res["sr_IS"] = dict(zip(bts, [round(x, 3) for x in sr]))
    for n in bts: res["variants"][n]["dsr"] = round(K.dsr(bts[n].loc[starts[n]:END, "pnl"], sd, N_VIGENTE), 4)
    names = list(bts); first = max(starts.values()) + pd.Timedelta(days=730)
    w, segs = K.wf([bts[n].reindex(C.index).fillna(0.0) for n in names], first)
    res["wf"] = {"variants": names, "sharpe": round(K.sharpe(w["pnl"]), 3), "pnl_pct": round(w["pnl"].sum() * 100, 2), "segments": segs}
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    open(os.path.join(OUT, "DONE"), "w").write("ok")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
