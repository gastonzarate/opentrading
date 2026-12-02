"""T-25 · Ficha congelada de R7c para la sombra (paper). No cambia nada de la corrida de e982c9b: reusa build/backtest tal cual.

Uso: ~/.cache/opentrading_round4/venv/bin/python research/round7/export_r7c_paper.py
Salida:
  out/r7c_paper_daily.csv     una fila por día de PnL (2020-01-01 → 2026-10-31): posiciones vigentes ese día y PnL por componente
  out/r7c_paper_universe.csv  top-15 point-in-time de cada mes (2020-01 → 2026-11)
Verifica que el PnL coincide con out/daily_R7c.csv (L = 14, la corrida commiteada).
"""
import os

import numpy as np
import pandas as pd

import run_round7 as r7

L = 14  # elegida por Sharpe IS (0,871 vs 0,758 con L = 7), regla del pre-registro


def main():
    M = r7.load()
    W = r7.build(M, "R7c", L)
    bt = r7.rr.backtest(M, W)
    ref = pd.read_csv(os.path.join(r7.OUT, "daily_R7c.csv"), index_col=0, parse_dates=True)
    diff = float((bt["pnl"] - ref["pnl"].reindex(bt.index)).abs().max())
    assert diff < 1e-12, f"no reproduce daily_R7c.csv (max diff {diff})"

    F = M["F"].rolling(L, min_periods=L).mean() * 365  # funding medio 14 d anualizado (señal)
    Wp = W.shift(1).fillna(0.0)  # posición vigente el día t = decidida con el cierre de t-1
    Fp = F.shift(1)
    rows = []
    for t in bt.index:
        w = Wp.loc[t]
        sh = w[w < 0].index.tolist()
        sh = sorted(sh, key=lambda s: -Fp.at[t, s])
        rows.append({
            "fecha": t.date().isoformat(),
            "decidida_con_cierre": (t - pd.Timedelta(days=1)).date().isoformat(),
            "n_shorts": len(sh),
            "shorts": ";".join(sh),
            "funding_anual_14d_shorts": ";".join(f"{Fp.at[t, s]:.4f}" for s in sh),
            "w_btc": round(float(w.get("BTCUSDT", 0.0)), 4),
            "w_por_short": -0.10 if sh else 0.0,
            "pnl": bt.at[t, "pnl"], "long_btc": bt.at[t, "long"], "short_alts": bt.at[t, "short"],
            "funding": bt.at[t, "fund"], "costo": bt.at[t, "cost"], "op": int(bt.at[t, "op"]),
        })
    out = pd.DataFrame(rows)
    out["pnl_acum"] = out["pnl"].cumsum()
    out.to_csv(os.path.join(r7.OUT, "r7c_paper_daily.csv"), index=False, float_format="%.10g")

    mem = M["mem"]
    uni = pd.DataFrame({"mes": [m.date().isoformat() for m in mem.index],
                        "top15": [";".join(sorted(mem.columns[mem.loc[m]].tolist())) for m in mem.index]})
    uni.to_csv(os.path.join(r7.OUT, "r7c_paper_universe.csv"), index=False)

    # empates en el borde del top-3 (desempate = orden de columnas, no alfabético)
    ties = 0
    for t in W.index:
        ok = M["U"].loc[t] & (F.loc[t] >= 0.05)
        ok["BTCUSDT"] = False
        v = np.sort(F.loc[t][ok].to_numpy())
        if len(v) > 3 and v[-3] == v[-4]:
            ties += 1
    act = out[out["n_shorts"] > 0]
    print("reproduce daily_R7c.csv: max diff", diff)
    print("días", len(out), "con posición", len(act), "dist n_shorts", out["n_shorts"].value_counts().sort_index().to_dict())
    print("empates en el borde del top-3:", ties)
    print("últimas filas:\n", out.tail(5)[["fecha", "shorts", "w_btc", "pnl"]].to_string(index=False))


if __name__ == "__main__":
    main()
