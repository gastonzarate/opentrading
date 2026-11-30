"""Diagnóstico de concentración de 7M M2 (k 1,5, H 8). Control: no suma a N. Solo IS."""
import json, os
import pandas as pd
import r7m_run as R

D = R.load()
t = R.run(D, "M2", (1.5, 8))
t["t_in"] = pd.to_datetime(t["t_in"])
t = t[(t["t_in"] >= R.START) & (t["t_in"] <= R.IS_END)].copy()
w = 1 / 6
E = t.groupby(t["t_in"].dt.date).agg(n=("net", "size"), net=("net", lambda x: x.sum() * w)).sort_values("net", ascending=False)
out = {"days": int(len(E)), "pairs_per_day": round(float(E["n"].mean()), 2), "total_pnl_pct": round(float(E["net"].sum() * 100), 2),
       "day_win": round(float((E["net"] > 0).mean()), 3)}
for k in (5, 10, 20):
    out[f"pnl_ex_top{k}_pct"] = round(float(E["net"].iloc[k:].sum() * 100), 2)
out["top5"] = [[str(i), int(r.n), round(r.net * 100, 2)] for i, r in E.head(5).iterrows()]
for s_, g in t.groupby("side"):
    out[f"side_{s_}"] = {"trades": int(len(g)), "net_pct": round(float(g["net"].mean() * 100), 3)}
out["by_year_pnl_pct"] = {str(y): round(float(g["net"].sum() * w * 100), 2) for y, g in t.groupby(t["t_in"].dt.year)}
out["by_pair_pnl_pct"] = {p: round(float(g["net"].sum() * w * 100), 2) for p, g in t.groupby("pair")}
json.dump(out, open(os.path.join(R.OUT, "diag_7M_M2.json"), "w"), indent=1)
print(json.dumps(out))
