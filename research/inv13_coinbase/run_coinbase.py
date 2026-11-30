"""Familia Investigación 13 · listados USD de Coinbase → perp USDT-M, 1 h. Reglas en PREREG_INV13_coinbase.md (235b6c1).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv13_coinbase/run_coinbase.py
Cache de velas en ~/.cache/opentrading_inv9/data/coinbase/ (fuera del repo).
"""
import json
import math
import os
import pickle
import time
import urllib.request
from statistics import NormalDist

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.expanduser("~/.cache/opentrading_inv9/data/coinbase")
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
EPIS = os.path.join(HERE, "..", "inv9_releases", "out_coinbase.json")
IS_END, OOS, END = pd.Timestamp("2026-06-01", tz="UTC"), pd.Timestamp("2026-06-01", tz="UTC"), pd.Timestamp("2026-11-01", tz="UTC")
N_VIGENTE, RT, REPS = 881, 0.0014, 200
VARIANTS = [(d, H) for d in ("seguir", "revertir") for H in (4, 24)]
rng = np.random.default_rng(13)


def get(url):
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "opentrading-research"})
            return json.load(urllib.request.urlopen(req, timeout=20))
        except Exception:
            time.sleep(1 + 2 * k)
    return None


def cached(name, url):
    p = os.path.join(CACHE, name)
    if os.path.exists(p):
        return json.load(open(p))
    x = get(url)
    if x is not None:
        json.dump(x, open(p, "w"))
    return x


def fetch(ep):
    d0 = pd.Timestamp(ep["cb_first"], tz="UTC")
    cb = cached(f"cb_{ep['product']}.json", "https://api.exchange.coinbase.com/products/"
                f"{ep['product']}/candles?granularity=3600&start={d0:%Y-%m-%dT%H:%M:%SZ}"
                f"&end={d0 + pd.Timedelta('1D'):%Y-%m-%dT%H:%M:%SZ}")
    if not cb:
        return None
    t0 = pd.Timestamp(min(r[0] for r in cb), unit="s", tz="UTC")
    st = int((t0 - pd.Timedelta("45D")).timestamp() * 1000)
    k = cached(f"bn_{ep['sym']}_{ep['cb_first']}.json",
               f"https://fapi.binance.com/fapi/v1/klines?symbol={ep['sym']}&interval=1h&startTime={st}&limit=1500")
    if not k:
        return None
    o = pd.Series([float(r[1]) for r in k], index=pd.to_datetime([r[0] for r in k], unit="ms", utc=True))
    return t0, o


def main():
    os.makedirs(CACHE, exist_ok=True)
    D = pickle.load(open(ALL, "rb"))
    C = D["close"]
    Rd = C.pct_change(fill_method=None)
    eps = [e for e in json.load(open(EPIS))["filas"] if e["episodio"]]
    btc = None
    rows = []
    for e in eps:
        x = fetch(e)
        time.sleep(0.1)
        if x is None:
            print("sin datos", e["sym"], flush=True)
            continue
        t0, o = x
        if btc is None or True:
            st = int((t0 - pd.Timedelta("45D")).timestamp() * 1000)
            kb = cached(f"bn_BTCUSDT_{e['cb_first']}.json",
                        f"https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=1h&startTime={st}&limit=1500")
            ob = pd.Series([float(r[1]) for r in kb], index=pd.to_datetime([r[0] for r in kb], unit="ms", utc=True))
        dd = pd.Timestamp(t0.date())
        r, b = Rd[e["sym"]], Rd["BTCUSDT"]
        w = (r.index < dd) & (r.index >= dd - pd.Timedelta("90D"))
        ok = r[w].notna() & b[w].notna()
        beta = float(np.clip(r[w][ok].cov(b[w][ok]) / b[w][ok].var(), 0, 3)) if ok.sum() >= 60 else 1.0
        rows.append({"e": e, "t0": t0, "o": o, "ob": ob, "beta": beta,
                     "f": D["funding"].get(e["sym"]), "fb": D["funding"]["BTCUSDT"]})

    def trade(row, ent, H, sign, hedge, cm=1.0):
        o, ob = row["o"], row["ob"]
        ex = ent + pd.Timedelta(hours=H)
        if ent not in o.index or ex not in o.index:
            return None
        g = o[ex] / o[ent] - 1
        f = row["f"]
        fu = 0.0 if f is None else -float(f[(f.index > ent.tz_localize(None) if f.index.tz is None else f.index > ent)
                                           & ((f.index <= ex.tz_localize(None)) if f.index.tz is None else (f.index <= ex))].sum())
        c = RT * cm
        if hedge and ent in ob.index and ex in ob.index:
            bt = row["beta"]
            g -= bt * (ob[ex] / ob[ent] - 1)
            fb = row["fb"]
            idx = fb.index.tz_localize("UTC") if fb.index.tz is None else fb.index
            fu += bt * float(fb[(idx > ent) & (idx <= ex)].sum())
            c *= 1 + bt
        return {"gross": sign * g, "fund": sign * fu, "net": sign * (g + fu) - c}

    res = {"n_vigente": N_VIGENTE, "prereg": "235b6c1", "episodios_con_datos": len(rows), "variants": {}}
    for d, H in VARIANTS:
        sign = 1 if d == "seguir" else -1
        name = f"{d}_H{H}"
        out = {}
        for seg in ("IS", "OOS"):
            T = []
            for row in rows:
                ent = row["t0"] + pd.Timedelta("1h")
                if (seg == "IS") != (row["t0"] < IS_END):
                    continue
                t = trade(row, ent, H, sign, False)
                if t:
                    T.append({**t, "y": row["t0"].year, "sym": row["e"]["sym"],
                              "hedged": (trade(row, ent, H, sign, True) or {}).get("net"),
                              "x2": trade(row, ent, H, sign, False, 2.0)["net"], "row": row, "ent": ent})
            out[seg] = T
        T = out["IS"]
        net = np.array([t["net"] for t in T])
        real = float(net.mean())
        pl = []
        for _ in range(REPS):
            v = []
            for t in T:
                o = t["row"]["o"]
                cand = o.index[(abs(o.index - t["row"]["t0"]) > pd.Timedelta("72h"))
                               & (o.index <= o.index[-1] - pd.Timedelta(hours=H))]
                if len(cand) == 0:
                    continue
                z = trade(t["row"], cand[rng.integers(len(cand))], H, sign, False)
                if z:
                    v.append(z["net"])
            pl.append(np.mean(v))
        srt = np.sort(net)[::-1]
        pre = [t["net"] for t in T if t["y"] < 2025]
        post = [t["net"] for t in T if t["y"] >= 2025]
        sr_tr = float(net.mean() / net.std()) if net.std() > 0 else 0.0
        oos = [t["net"] for t in out["OOS"]]
        res["variants"][name] = {
            "trades_IS": len(T), "gross_pct": round(float(np.mean([t["gross"] for t in T])) * 100, 3),
            "net_pct": round(real * 100, 3), "fund_pct": round(float(np.mean([t["fund"] for t in T])) * 100, 3),
            "median_net_pct": round(float(np.median(net)) * 100, 3), "hit": round(float((net > 0).mean()), 3),
            "sr_per_trade": round(sr_tr, 3),
            "placebo_p": round(float(np.mean([p >= real for p in pl])), 3),
            "placebo_mean_pct": round(float(np.mean(pl)) * 100, 3),
            "sin_top10_pct": round(float(srt[10:].mean()) * 100, 3),
            "x2_cost_pct": round(float(np.mean([t["x2"] for t in T])) * 100, 3),
            "hedged_pct": round(float(np.nanmean([t["hedged"] for t in T if t["hedged"] is not None])) * 100, 3),
            "pre2025": {"n": len(pre), "net_pct": round(float(np.mean(pre)) * 100, 3)},
            "y2025_26": {"n": len(post), "net_pct": round(float(np.mean(post)) * 100, 3)},
            "OOS": {"n": len(oos), "net_pct": round(float(np.mean(oos)) * 100, 3) if oos else None}}
        print(name, json.dumps(res["variants"][name]), flush=True)
    # DSR (Bailey y López de Prado) sobre la serie de trades de la mejor variante, SR por trade.
    best = max(res["variants"], key=lambda k: res["variants"][k]["sr_per_trade"])
    srs = [v["sr_per_trade"] for v in res["variants"].values()]
    v = res["variants"][best]
    n = v["trades_IS"]
    sd = max(float(np.std(srs, ddof=1)), 0.05)
    nd, emc = NormalDist(), 0.5772156649
    sr0 = sd * ((1 - emc) * nd.inv_cdf(1 - 1 / N_VIGENTE) + emc * nd.inv_cdf(1 - 1 / (N_VIGENTE * math.e)))
    res["best"], res["dsr"] = best, round(float(nd.cdf((v["sr_per_trade"] - sr0) * math.sqrt(n - 1))), 4)
    print("best", best, "DSR", res["dsr"])
    json.dump(res, open(os.path.join(HERE, "results_INV13.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
