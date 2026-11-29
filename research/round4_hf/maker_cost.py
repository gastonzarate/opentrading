"""T-19 (1): costo real de ida y vuelta con órdenes límite post-only en Binance USD-M, medido con aggTrades.

    python research/round4_hf/maker_cost.py

Datos: aggTrades diarios públicos (data.binance.vision, futures/um), 6 pares x 8 días fijados antes de mirar
(un miércoles cada ~6 meses, 2023-06 a 2026-05, todos antes del OOS 2026-06-01). Caché ~/.cache/opentrading_round4/aggtrades.
Tamaño 500-5.000 USD: VIP 0, comisión maker 0,020%, taker 0,050% (sin descuento BNB). Con ese tamaño no
nos comemos niveles del libro; lo que importa es la cola y la selección adversa.

Decisión cada 5 min, en ambos lados. bid/ask en t = último precio de un trade agresor vendedor / comprador antes de t.
mid_t = (bid+ask)/2. Todo se mide como implementation shortfall contra mid_t (positivo = costo), una pata:
  taker     : compra a ask_t (venta a bid_t) + 0,050%.
  mk_thr_W  : post-only al bid (compra). Se llena SOLO si un trade imprime estrictamente por debajo del límite
              dentro de W (cola entera consumida: supuesto de estar al fondo de la cola, conservador).
              Si no se llena, se persigue con taker al ask de t+W. W in {1, 5, 15} min.
  mk_tch_W  : igual, pero se llena con el primer agresor vendedor a <= límite (frente de la cola: optimista).
Selección adversa: markout a 60 min de los llenados = (mid_{t+60} - L)/L con el signo del lado; el costo real
del maker incluye cuánto se mueve el precio en contra justo porque te llenaron.
Subconjunto 'extremo': decisiones con |ret 60 min previo| en el decil superior del par (como las señales de reversión).
Salida: out/maker_cost.json
"""
import glob
import json
import os
import zipfile

import numpy as np
import pandas as pd

DIR = os.path.expanduser("~/.cache/opentrading_round4/aggtrades")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
PAIRS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT"]
FEE_M, FEE_T = 0.0002, 0.0005
WS = (1, 5, 15)
STEP = 5 * 60_000
MIN = 60_000


def load_day(path):
    with zipfile.ZipFile(path) as z:
        with z.open(z.namelist()[0]) as f:
            df = pd.read_csv(f, usecols=["price", "transact_time", "is_buyer_maker"])
    if df["is_buyer_maker"].dtype != bool:
        df["is_buyer_maker"] = df["is_buyer_maker"].astype(str).str.lower() == "true"
    df = df.sort_values("transact_time", kind="stable")
    return df["transact_time"].to_numpy(np.int64), df["price"].to_numpy(float), df["is_buyer_maker"].to_numpy(bool)


def last_idx(mask):
    """para cada i, último índice j <= i con mask[j] (o -1)."""
    idx = np.where(mask, np.arange(len(mask)), -1)
    return np.maximum.accumulate(idx)


def day_rows(ts, px, bm):
    li_sell = last_idx(bm)    # agresor vendedor -> pega al bid
    li_buy = last_idx(~bm)    # agresor comprador -> pega al ask
    t0 = (ts[0] // STEP + 13) * STEP  # 1 h de calentamiento para el ret previo
    rows = []

    def quote(i):  # estado justo antes del índice i
        j = i - 1
        if j < 0 or li_sell[j] < 0 or li_buy[j] < 0:
            return None
        b, a = px[li_sell[j]], px[li_buy[j]]
        if a <= b:
            m = px[j]
            return m, m, m
        return b, a, (a + b) / 2

    for t in range(t0, ts[-1] - 61 * MIN, STEP):
        i = np.searchsorted(ts, t)
        q = quote(i)
        qp = quote(np.searchsorted(ts, t - 60 * MIN))
        q60 = quote(np.searchsorted(ts, t + 60 * MIN))
        if q is None or qp is None or q60 is None:
            continue
        b, a, m = q
        ret_prev = m / qp[2] - 1
        r = {"t": t, "hs": (a - b) / 2 / m, "ret_prev": ret_prev}
        for side in (1, -1):
            s = "b" if side == 1 else "s"
            lim = b if side == 1 else a
            r[f"{s}_taker"] = side * ((a if side == 1 else b) - m) / m + FEE_T
            for W in WS:
                j1 = np.searchsorted(ts, t + W * MIN)
                p, bmw = px[i:j1], bm[i:j1]
                thr = np.flatnonzero(p < lim) if side == 1 else np.flatnonzero(p > lim)
                tch = np.flatnonzero(bmw & (p <= lim)) if side == 1 else np.flatnonzero(~bmw & (p >= lim))
                qw = quote(j1)
                chase = None if qw is None else side * ((qw[1] if side == 1 else qw[0]) - m) / m + FEE_T
                for name, hit in (("thr", thr), ("tch", tch)):
                    filled = len(hit) > 0
                    if filled:
                        cost = side * (lim - m) / m + FEE_M
                        mko = side * (q60[2] - lim) / lim
                    else:
                        cost, mko = chase, np.nan
                    r[f"{s}_{name}{W}_fill"] = filled
                    r[f"{s}_{name}{W}_cost"] = cost
                    r[f"{s}_{name}{W}_mko"] = mko
            r[f"{s}_mko_all"] = side * (q60[2] - m) / m
        rows.append(r)
    return rows


def summarize(df):
    out = {"n_decisions": int(len(df)), "half_spread_pct": round(df["hs"].mean() * 100, 4),
           "taker_oneway_pct": round(np.nanmean(np.r_[df["b_taker"], df["s_taker"]]) * 100, 4)}
    for name in ("thr", "tch"):
        for W in WS:
            k = f"{name}{W}"
            fill = np.r_[df[f"b_{k}_fill"], df[f"s_{k}_fill"]].astype(bool)
            cost = np.r_[df[f"b_{k}_cost"], df[f"s_{k}_cost"]].astype(float)
            mko = np.r_[df[f"b_{k}_mko"], df[f"s_{k}_mko"]].astype(float)
            mall = np.r_[df["b_mko_all"], df["s_mko_all"]].astype(float)
            out[k] = {
                "fill_rate": round(float(fill.mean()), 3),
                "oneway_cost_pct": round(float(np.nanmean(cost)) * 100, 4),  # maker+persecución, vs mid
                "cost_if_filled_pct": round(float(np.nanmean(cost[fill])) * 100, 4),
                "cost_if_chased_pct": round(float(np.nanmean(cost[~fill])) * 100, 4) if (~fill).any() else None,
                # selección adversa: markout 60 min de los llenados menos el del total (deriva ~0)
                "adverse_sel_60m_pct": round(float(np.nanmean(mall) - np.nanmean(mko[fill])) * 100, 4),
                "missed_move_60m_pct": round(float(np.nanmean(mall[~fill])) * 100, 4) if (~fill).any() else None,
            }
    return out


def main():
    res = {"fees": {"maker": FEE_M, "taker": FEE_T}, "pairs": {}, "files": []}
    allrows = []
    for s in PAIRS:
        rows = []
        for f in sorted(glob.glob(os.path.join(DIR, f"{s}-aggTrades-*.zip"))):
            try:
                ts, px, bm = load_day(f)
            except Exception as e:  # zip incompleto
                print("skip", f, e)
                continue
            res["files"].append(os.path.basename(f))
            rows += day_rows(ts, px, bm)
        df = pd.DataFrame(rows)
        df["sym"] = s
        thr = df["ret_prev"].abs().quantile(0.9)
        df["extreme"] = df["ret_prev"].abs() >= thr
        res["pairs"][s] = {"all": summarize(df), "extreme": summarize(df[df["extreme"]])}
        print(s, json.dumps(res["pairs"][s]["all"]["thr5"]), flush=True)
        allrows.append(df)
    A = pd.concat(allrows)
    res["pooled"] = {"all": summarize(A), "extreme": summarize(A[A["extreme"]])}
    json.dump(res, open(os.path.join(OUT, "maker_cost.json"), "w"), indent=1)
    print(json.dumps(res["pooled"], indent=1))


if __name__ == "__main__":
    main()
