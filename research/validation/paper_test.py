"""Prueba en adelante (paper) pre-registrada, según CRITERIO.md v2.1 §5.

Dos usos:

  # 1) Plan: duración mínima (MinTRL) de cada candidata pre-registrada y lo que cabe antes del plazo
  python research/validation/paper_test.py plan

  # 2) Evaluar una candidata con el log diario de paper de @ejecucion
  python research/validation/paper_test.py eval --id X7 --log ruta/al/log.csv [--asof 2027-01-31]

Contrato del log (CSV, una fila por día UTC del calendario desde el arranque, días sin posición = 0):
  date          día UTC (YYYY-MM-DD)
  pnl_paper     retorno neto del día sobre el capital asignado a la estrategia (fracción; comisiones,
                slippage y funding reales incluidos)
  pnl_shadow    retorno del mismo día según el backtest del harness corrido sobre esos días con los
                parámetros congelados (lo que "debería" haber pasado)
  ops           operaciones abiertas ese día en paper
  ops_shadow    operaciones que abre el backtest sombra ese día
  slip_bps      (opcional) slippage medio por lado de los fills del día vs precio de señal, en bps
Días faltantes en el CSV = hueco de datos: se reportan y NO se rellenan con 0.

Reglas (no cambiar sin subir la versión de CRITERIO.md; pre-registro en paper_prereg.json):
- N = cupos de paper del período (paper_prereg.json "n_slots"), Šidák: alfa_i = 1 - 0,90^(1/N).
- Aprobación: solo en el horizonte pre-registrado H_i (días) o después; z_paper >= z_i y PnL neto > 0,
  con z_paper = SR_d * sqrt(T-1) / sqrt(1 - g3*SR_d + (g4-1)/4*SR_d^2) (PSR contra SR* = 0).
- Corte temprano (futilidad, vinculante, se mira cada semana desde el día 14): ver CRITERIO §5.4.
- Desvío vs backtest (fidelidad de ejecución): ver CRITERIO §5.5.
"""
import argparse
import json
import math
import os
import sys
from statistics import NormalDist

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ND = NormalDist()
PREREG = os.path.join(HERE, "paper_prereg.json")


def z_slot(n_slots, conf=0.90):
    a = 1 - conf ** (1 / n_slots)
    return ND.inv_cdf(1 - a), a


def mintrl_days(sr_ann, g3, g4, z):
    """Minimum Track Record Length (Bailey & López de Prado 2012, 'The Sharpe ratio efficient frontier'),
    contra SR* = 0, en días de calendario."""
    s = sr_ann / math.sqrt(365)
    return 1 + (1 - g3 * s + (g4 - 1) / 4 * s * s) * (z / s) ** 2


def sr_needed_ann(T, g3, g4, z):
    """Sharpe anual que hace falta observar en T días para z_paper >= z."""
    lo, hi = 0.0, 1.0
    for _ in range(80):
        m = (lo + hi) / 2
        den = math.sqrt(max(1e-12, 1 - g3 * m + (g4 - 1) / 4 * m * m))
        if m * math.sqrt(T - 1) / den >= z:
            hi = m
        else:
            lo = m
    return hi * math.sqrt(365)


def moments(x):
    x = pd.Series(x, dtype=float)
    sd = x.std()
    if not sd or len(x) < 3:
        return 0.0, 0.0, 3.0
    g3 = float(((x - x.mean()) ** 3).mean() / x.std(ddof=0) ** 3)
    g4 = float(((x - x.mean()) ** 4).mean() / x.std(ddof=0) ** 4)
    return float(x.mean() / sd), g3, g4


def load_prereg():
    with open(PREREG) as f:
        return json.load(f)


def plan(_a):
    P = load_prereg()
    z, a = z_slot(P["n_slots"])
    end = pd.Timestamp(P["paper_deadline"])
    out = {"n_slots": P["n_slots"], "alpha_i": round(a, 4), "z_i": round(z, 3), "candidates": {}}
    for cid, c in P["candidates"].items():
        start = pd.Timestamp(c["start"])
        H = mintrl_days(c["sr_plan_ann"], c["skew_bt"], c["kurt_bt"], z)
        T_av = int((end - start).days) + 1
        out["candidates"][cid] = {
            "start": c["start"], "sr_plan_ann": c["sr_plan_ann"],
            "horizon_days": int(math.ceil(H)), "horizon_weeks": round(H / 7, 1),
            "horizon_years": round(H / 365, 2),
            "ops_expected_at_horizon": int(round(H / 7 * c["ops_week_bt"])),
            "end_if_started": str((start + pd.Timedelta(days=math.ceil(H))).date()),
            "days_until_deadline": T_av, "ops_expected_until_deadline": int(round(T_av / 7 * c["ops_week_bt"])),
            "sr_needed_by_deadline_ann": round(sr_needed_ann(T_av, c["skew_bt"], c["kurt_bt"], z), 2),
        }
    # tabla genérica (skew 0, curtosis 3) para el CRITERIO
    gen = {}
    for sr in (0.5, 1.0, 1.5, 2.0, 3.0):
        gen[str(sr)] = {f"z={zz:.2f}": round(mintrl_days(sr, 0, 3, zz) / 7, 1)
                        for zz in (ND.inv_cdf(0.80), ND.inv_cdf(0.90), z)}
    out["generic_weeks"] = gen
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return out


def evaluate(a):
    P = load_prereg()
    c = P["candidates"][a.id]
    z, _ = z_slot(P["n_slots"])
    H = int(math.ceil(mintrl_days(c["sr_plan_ann"], c["skew_bt"], c["kurt_bt"], z)))
    L = pd.read_csv(a.log, parse_dates=["date"]).set_index("date").sort_index()
    start = pd.Timestamp(c["start"])
    asof = pd.Timestamp(a.asof) if a.asof else L.index.max()
    L = L[(L.index >= start) & (L.index <= asof)]
    cal = pd.date_range(start, asof, freq="D")
    gaps = [str(d.date()) for d in cal.difference(L.index)]
    x = L["pnl_paper"].astype(float)
    sh = L["pnl_shadow"].astype(float)
    T = len(x)
    sr_d, g3, g4 = moments(x)
    den = math.sqrt(max(1e-12, 1 - g3 * sr_d + (g4 - 1) / 4 * sr_d ** 2))
    z_paper = sr_d * math.sqrt(max(T - 1, 1)) / den
    eq = (1 + x).cumprod()
    dd = float((eq / eq.cummax() - 1).min()) if T else 0.0
    ops, ops_sh = int(L["ops"].sum()), int(L["ops_shadow"].sum())

    # 5.4 futilidad: lo observado es improbable bajo lo que promete el backtest (SR_plan)
    mu_plan = c["sr_plan_ann"] / math.sqrt(365) * x.std() if T > 2 else 0.0
    z_fut = (x.mean() - mu_plan) / (x.std() / math.sqrt(T)) if T > 2 and x.std() > 0 else 0.0
    # 5.5 desvío vs backtest sombra
    te = x - sh
    corr = float(x.corr(sh)) if T > 2 and x.std() > 0 and sh.std() > 0 else float("nan")
    gap_pnl = float(x.sum() - sh.sum())
    tol = max(P["deviation"]["abs_floor"], P["deviation"]["rel"] * abs(float(sh.sum())))
    miss = abs(ops - ops_sh) / ops_sh if ops_sh else 0.0
    slip = float(L["slip_bps"].dropna().mean()) if "slip_bps" in L and L["slip_bps"].notna().any() else None

    reasons_cut = []
    if T >= 14:
        if z_fut <= -P["futility"]["z"]:
            reasons_cut.append(f"futilidad: z vs plan {z_fut:.2f} <= -{P['futility']['z']}")
        if dd <= P["futility"]["dd_mult"] * c["maxdd_bt"]:
            reasons_cut.append(f"drawdown {dd:.1%} peor que {P['futility']['dd_mult']}x el del backtest ({c['maxdd_bt']:.1%})")
    dev = []
    if ops_sh >= P["deviation"]["min_ops"]:
        if not (corr >= P["deviation"]["corr_min"]):
            dev.append(f"correlación diaria paper/sombra {corr:.2f} < {P['deviation']['corr_min']}")
        if abs(gap_pnl) > tol:
            dev.append(f"PnL paper − sombra {gap_pnl:+.2%} fuera de ±{tol:.2%}")
        if miss > P["deviation"]["ops_miss_max"]:
            dev.append(f"operaciones paper {ops} vs sombra {ops_sh} ({miss:.0%} > {P['deviation']['ops_miss_max']:.0%})")
        if slip is not None and slip > P["deviation"]["slip_bps_max"]:
            dev.append(f"slippage medio {slip:.1f} bps > {P['deviation']['slip_bps_max']}")
    if reasons_cut or dev:
        verdict = "rechazada (corte temprano)" if reasons_cut else "rechazada (desvío vs backtest)"
    elif T >= H:
        verdict = "aprobada" if (z_paper >= z and x.sum() > 0) else "rechazada (horizonte cumplido sin significancia)"
    else:
        verdict = "en curso"
    res = {"id": a.id, "start": c["start"], "asof": str(asof.date()), "days": T, "gaps": gaps,
           "horizon_days": H, "z_required": round(z, 3), "z_paper": round(z_paper, 3),
           "sr_paper_ann": round(sr_d * math.sqrt(365), 3), "skew": round(g3, 2), "kurt": round(g4, 1),
           "pnl_net": round(float(x.sum()), 5), "pnl_shadow": round(float(sh.sum()), 5),
           "maxdd": round(dd, 4), "ops": ops, "ops_shadow": ops_sh, "ops_week": round(ops / max(T, 1) * 7, 2),
           "z_futility": round(float(z_fut), 3), "corr_paper_shadow": round(corr, 3) if corr == corr else None,
           "tracking_gap": round(gap_pnl, 5), "tracking_tol": round(tol, 5),
           "tracking_error_daily": round(float(te.std()), 5) if T > 2 else None, "slip_bps": slip,
           "cut_reasons": reasons_cut, "deviation_reasons": dev, "verdict": verdict}
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return res


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("plan")
    e = sp.add_parser("eval")
    e.add_argument("--id", required=True)
    e.add_argument("--log", required=True)
    e.add_argument("--asof", default=None)
    a = ap.parse_args()
    {"plan": plan, "eval": evaluate}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
