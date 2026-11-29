"""CRITERIO v2.2 §7: límites del piloto real chico a partir de la serie diaria del backtest de E1.

Uso:
  python research/validation/pilot_limits.py serie.csv --col ret [--id X] [serie2.csv --col pnl --id Y ...]
Cada CSV: primera columna fecha (calendario completo, días sin posición = 0), columna de retorno diario neto.
Con varias series imprime también los pesos 1/σ (§7.3) y el maxDD combinado para C5.
"""
import argparse
import json

import numpy as np
import pandas as pd

DD_MULT = 1.5        # C1 y C5 (T-15)
DAY_MULT = 1.0       # C2


def stats(s: pd.Series) -> dict:
    eq = (1 + s).cumprod()
    dd = float((eq / eq.cummax() - 1).min())
    worst = float(s.min())
    weeks = s.resample("W-SUN").sum()
    return {
        "days": int(len(s)), "start": str(s.index[0].date()), "end": str(s.index[-1].date()),
        "maxdd_bt": round(dd, 4), "worst_day_bt": round(worst, 4),
        "sigma_daily": round(float(s.std()), 5),
        "share_weeks_positive": round(float((weeks > 0).mean()), 3),
        "cut_drawdown": round(DD_MULT * dd, 4), "cut_daily_loss": round(DAY_MULT * worst, 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("items", nargs="+", help="csv [--col c] [--id x] repetido")
    args, rest = ap.parse_known_args()
    tokens = args.items + rest
    series, i = {}, 0
    while i < len(tokens):
        path, col, sid = tokens[i], None, None
        i += 1
        while i < len(tokens) and tokens[i] in ("--col", "--id"):
            if tokens[i] == "--col":
                col = tokens[i + 1]
            else:
                sid = tokens[i + 1]
            i += 2
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        series[sid or path] = df[col or df.columns[0]].astype(float)

    out = {k: stats(v) for k, v in series.items()}
    if len(series) > 1:
        inv = {k: 1 / v.std() for k, v in series.items()}
        tot = sum(inv.values())
        w = {k: round(x / tot, 4) for k, x in inv.items()}
        combo = sum(series[k].fillna(0) * w[k] for k in series).dropna()
        c = stats(combo)
        out["_pilot"] = {"weights": w, "maxdd_combined": c["maxdd_bt"], "cut_pilot": c["cut_drawdown"]}
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
