"""Diagnóstico 8I (no suma a N): lados, top días y placebo de la variante k 2, H 4 de la grilla ya contada."""
import numpy as np, pandas as pd, hf_lib as L
import r8i_run as R
D = R.load()
for p in [(2.0, 4), (3.0, 4)]:
    t = R.run(D, "V1", p); t = t[t["t_in"] < L.OOS_START]
    d = L.daily_series(t, start=R.START, end=R.IS_END)
    side = np.sign(t["gross"]) if "side" not in t else t["side"]
    print(p, "cols", list(t.columns)[:12])
    if "side" in t:
        for sd, g in t.groupby("side"): print("  side", sd, len(g), round(g["net"].mean()*100, 3))
    print("  por par", t.groupby("pair")["net"].agg(["count", "mean"]).round(4).to_dict("index"))
    print("  por año", t.groupby(pd.to_datetime(t["t_in"]).dt.year)["net"].agg(["count", "mean"]).round(4).to_dict("index"))
    print("  sin top10 días %", round(float(d.sort_values().iloc[:-10].sum()*100), 2), "total", round(float(d.sum()*100), 2))
    print("  top trades", t.sort_values("net").tail(5)[["pair", "t_in", "net"]].to_string())
rng = np.random.default_rng(1); ps = []
st = R.stats(R.run(D, "V1", (2.0, 4)).query("t_in < @L.OOS_START"), R.START, R.IS_END)[1]["sharpe"]
for _ in range(50):
    pt = R.run(D, "V1", (2.0, 4), roll=int(rng.integers(7*24, 180*24)))
    ps.append(R.stats(pt[pt["t_in"] < L.OOS_START], R.START, R.IS_END)[1]["sharpe"])
print("placebo k2H4 SR", st, "mean", round(np.mean(ps), 3), "p", np.mean(np.array(ps) >= st))
o = R.run(D, "V1", (2.0, 4)); o = o[o["t_in"] >= L.OOS_START]
print("OOS k2H4", len(o), round(o["net"].mean()*100, 3))
