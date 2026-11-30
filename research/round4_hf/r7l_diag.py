"""Diagnóstico de concentración de 7L P3 (k=3, H=12). Control: no suma a N. Solo IS (OOS ya abierto en results_7L)."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import r7l_run as R
L = R.L

D = R.load()
t = R.run(D, "P3", (3, 12))
t["t_in"] = pd.to_datetime(t["t_in"])
t = t[(t["t_in"] >= R.START) & (t["t_in"] <= R.IS_END)].copy()
w = 1 / 6
out = {}
# episodios: entradas separadas > 48 h (misma señal en los 6 pares)
ent = t["t_in"].sort_values().drop_duplicates()
ep = (ent.diff() > pd.Timedelta("48h")).cumsum()
t["ep"] = t["t_in"].map(dict(zip(ent, ep)))
E = t.groupby("ep").agg(start=("t_in", "min"), n=("net", "size"), net=("net", lambda x: x.sum() * w),
                        side=("side", "mean")).sort_values("net", ascending=False)
out["episodes"] = int(len(E))
out["total_pnl_pct"] = round(float(E["net"].sum() * 100), 2)
for k in (5, 10, 20):
    out[f"top{k}_share"] = round(float(E["net"].head(k).sum() / E["net"].sum()), 3)
    out[f"pnl_ex_top{k}_pct"] = round(float(E["net"].iloc[k:].sum() * 100), 2)
out["top10"] = [[str(r.start)[:13], int(r.n), round(r.net * 100, 2), round(r.side, 2)] for r in E.head(10).itertuples()]
out["worst5"] = [[str(r.start)[:13], int(r.n), round(r.net * 100, 2), round(r.side, 2)] for r in E.tail(5).itertuples()]
for s_, g in t.groupby("side"):
    out[f"side_{s_}"] = {"trades": int(len(g)), "net_pct": round(float(g["net"].mean() * 100), 3),
                         "pnl_pct": round(float(g["net"].sum() * w * 100), 2)}
out["by_year_pnl_pct"] = {str(y): round(float(g["net"].sum() * w * 100), 2) for y, g in t.groupby(t["t_in"].dt.year)}
out["by_pair_pnl_pct"] = {p: round(float(g["net"].sum() * w * 100), 2) for p, g in t.groupby("pair")}
out["ep_win_rate"] = round(float((E["net"] > 0).mean()), 3)
json.dump(out, open(os.path.join(R.OUT, "diag_7L_P3.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
