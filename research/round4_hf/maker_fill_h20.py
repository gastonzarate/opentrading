"""Llenado maker realista en la pata A de H20 (H1m, o=0,3%). Pedido de @validacion (DSR_v2_T14.md). @quant.

    python research/round4_hf/maker_fill_h20.py

Sin libro de órdenes histórico, la cola se modela con dos proxies conservadores (declarados antes de correr):
  pen_δ  : se llena solo si el low de la barra 1h siguiente cruza el límite por al menos δ
           (low < lim·(1−δ)), δ ∈ {0; 0,05%; 0,10%; 0,20%}. Una orden al fondo de la cola necesita que el
           precio la atraviese; con δ = 0,20% se descartan todos los "toques justos".
  prob_q : llenado parcial esperado p = min(1, penetración / q), q ∈ {0,10%; 0,20%}; el trade pesa p.
No son variantes nuevas de la estrategia (no se elige la mejor; solo se mide cuánto se degrada), así que N no sube.
Pata B (H19, taker) sin cambios. Salida: out/maker_fill_h20.json.
"""
import json
import os

import numpy as np
import pandas as pd

import hf_lib as L
import neff as NE
import run_round4b as R4B
import run_round4c as R4C
import run_round5hf as R5

N_TOTAL = 425  # N de empresa según @validacion (DSR_v2_T14.md)
O, K, H, COST = 0.003, 3.5, 24, 0.0009


def h1m_pen(D6):
    """Como R4C.h1m_trades, pero guarda la penetración del low bajo el límite."""
    out = []
    for s, b, sig, _ in R4B.h1b(D6, K, H):
        op, lo_, cl = b["open"].to_numpy(), b["low"].to_numpy(), b["close"].to_numpy()
        idx, n = b.index, len(b)
        f = D6["funding"][s].sort_index()
        busy = -1
        for i in np.flatnonzero(sig):
            if i <= busy or i + 1 + H >= n:
                continue
            lim = cl[i] * (1 - O)
            if not lo_[i + 1] < lim:
                continue
            x = i + 1 + H
            gross = op[x] / lim - 1
            fund = -f[(f.index > idx[i + 1]) & (f.index <= idx[x])].sum()
            net = gross + fund - COST
            out.append((idx[i + 1], idx[x], 1, gross, fund, net, {idx[x].normalize(): net}, 1 - lo_[i + 1] / lim, s))
            # busy se mantiene como en la base: con cola, un no-llenado liberaría el par antes; se trata abajo
            busy = x - 1
    return pd.DataFrame(out, columns=["t_in", "t_out", "side", "gross", "funding", "net", "legs", "pen", "sym"])


def weighted(t, p):
    t = t.copy()
    for c in ("gross", "funding", "net"):
        t[c] = t[c] * p
    t["legs"] = [{d: v * pi for d, v in legs.items()} for legs, pi in zip(t["legs"], p)]
    return t


def main():
    raw = L.load()
    D6 = {"funding": raw["funding"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}}
    bull = R4B.bull_by_day(L.resample(raw["k15"]["BTCUSDT"], "1D"))
    D6["bull"] = bull
    D = R4C.load()
    D["umask"] = R4C.universe_mask(D)
    t19 = R5.h19_trades(D, bull)
    d19 = R5.ds(t19, 25)

    tm = h1m_pen(D6)
    base = R4C.h1m_trades(D6, O)
    assert len(base) == len(tm), (len(base), len(tm))
    tm_is = tm[tm["t_in"] < L.OOS_START]
    res = {"n_total": N_TOTAL, "legA_trades_is": int(len(tm_is)),
           "pen_quantiles_pct": {str(q): round(float(tm_is["pen"].quantile(q) * 100), 3) for q in (0.1, 0.25, 0.5, 0.75)},
           "cases": {}}
    cases = {f"pen_{d * 100:.2f}": (tm[tm["pen"] > d], None) for d in (0.0, 0.0005, 0.001, 0.002)}
    for q in (0.001, 0.002):
        cases[f"prob_{q * 100:.2f}"] = (tm, np.minimum(1.0, tm["pen"].to_numpy() / q))
    for name, (t, p) in cases.items():
        tt = weighted(t, p) if p is not None else t
        dm = R5.ds(tt, 6)
        d20 = 0.5 * dm + 0.5 * d19
        d_is = d20[d20.index <= R5.IS_END]
        dm_is = dm[dm.index <= R5.IS_END]
        t_is = tt[tt["t_in"] < L.OOS_START]
        res["cases"][name] = {
            "legA_fills_is": int(len(t_is)) if p is None else round(float(p[tm["t_in"].to_numpy() < L.OOS_START].sum()), 1),
            "legA_mean_net_pct": round(float(t_is["net"].mean() * 100), 3) if p is None else
            round(float(t_is["net"].sum() / max(1e-9, p[tm["t_in"].to_numpy() < L.OOS_START].sum()) * 100), 3),
            "legA_sharpe_is": round(L.sharpe(dm_is), 3),
            "h20_sharpe_is": round(L.sharpe(d_is), 3),
            "h20_pnl_is_pct": round(float(d_is.sum() * 100), 2),
            "h20_wf_cut_sharpe": round(L.sharpe(d_is[d_is.index >= R5.WF_START]), 3),
            "h20_dsr_n425": round(NE.dsr_v11(d_is, N_TOTAL), 3),
        }
        print(name, res["cases"][name], flush=True)
    # trades perdidos por la cola: ¿eran ganadores? (selección adversa)
    for d in (0.0005, 0.001, 0.002):
        miss = tm_is[tm_is["pen"] <= d]
        res[f"missed_le_{d * 100:.2f}"] = {"n": int(len(miss)), "mean_net_pct": round(float(miss["net"].mean() * 100), 3) if len(miss) else None}
    json.dump(res, open(os.path.join(R5.OUT, "maker_fill_h20.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
