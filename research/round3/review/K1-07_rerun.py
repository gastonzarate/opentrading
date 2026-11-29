"""Re-corrida independiente de K1-07 (T2) por R: pendiente de la term-structure de IV (corto 3-10 d / largo 24-45 d)
reconstruida con trades de opciones Deribit (loader de datos de T2; cálculo propio).

Pregunta clave para una señal de vol: ¿agrega algo sobre la persistencia de la vol realizada (benchmark HAR)?
El control "rv" del harness sobre abs_proxy es el desvío de |r| horario de 7 d, no el nivel de vol. Acá se controla
por movimiento absoluto realizado pasado en 1D, 3D, 7D y 30D (suma de |r| horario), y por el nivel de DVOL.
Objetivo: suma de |r| horario de BTC en los 3 días siguientes a la decisión (00:00 UTC de t+1, cuando el dato del
día t ya está cerrado). No solapado: 1 obs cada 3 días, las 3 fases.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tests"))
from _t2opt import load_trades  # noqa: E402  (datos)
from harness.data import binance, deribit  # noqa: E402  (datos)

rng = np.random.default_rng(20261028)
END = (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def slope(cur, start):
    t = load_trades(cur, start, END)
    t = t[(t["iv"] > 0) & (t["mny"].abs() < 0.10)]
    day = t.index.floor("D")
    s = t[(t.dte >= 3) & (t.dte <= 10)].groupby(day[(t.dte >= 3) & (t.dte <= 10)])["iv"].agg(["median", "count"])
    lg = t[(t.dte >= 24) & (t.dte <= 45)].groupby(day[(t.dte >= 24) & (t.dte <= 45)])["iv"].agg(["median", "count"])
    d = s.join(lg, lsuffix="_s", rsuffix="_l", how="inner")
    d = d[(d["count_s"] >= 5) & (d["count_l"] >= 5)]
    r = np.log(d["median_s"] / d["median_l"])
    r.index = r.index + pd.Timedelta(days=1)  # conocido al cierre del día
    return ((r - r.rolling(60).mean()) / r.rolling(60).std()).dropna()


def partial(x, y, Z):
    Zr = np.column_stack([np.ones(len(x))] + [stats.rankdata(z) for z in Z])

    def res(v):
        r = stats.rankdata(v)
        b, *_ = np.linalg.lstsq(Zr, r, rcond=None)
        return r - Zr @ b
    ex, ey = res(x), res(y)
    obs = np.corrcoef(ex, ey)[0, 1]
    n = len(ex)
    b = max(1, round(n ** (1 / 3)))
    blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
    null = np.array([np.corrcoef(ex[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], ey)[0, 1]
                     for _ in range(2000)])
    return round(obs, 4), round((1 + (np.abs(null) >= abs(obs)).sum()) / 2001, 4)


if __name__ == "__main__":
    z = slope("BTC", "2019-03-30")
    px = binance.klines("BTCUSDT", "1h", "spot", start="2019-03-01")["close"]
    a = np.log(px).diff().abs()
    ca = a.cumsum()

    def window(t, back, fwd=False):
        t1 = t + (pd.Timedelta(back) if fwd else pd.Timedelta(0))
        t0 = t if fwd else t - pd.Timedelta(back)
        return ca.reindex(t1, method="ffill").to_numpy() - ca.reindex(t0, method="ffill").to_numpy()

    t = z.index[(z.index >= px.index[0] + pd.Timedelta("31D")) & (z.index <= px.index[-1] - pd.Timedelta("3D"))]
    df = pd.DataFrame({"z": z.reindex(t).to_numpy(), "fwd3": window(t, "3D", True), "p1": window(t, "1D"),
                       "p3": window(t, "3D"), "p7": window(t, "7D"), "p30": window(t, "30D")}, index=t)
    dv = np.log(deribit.dvol("BTC", 3600)["close"])
    dv.index = dv.index  # fin de barra
    df["dvol"] = dv.reindex(dv.index.union(t)).ffill().reindex(t).to_numpy()
    df = df.dropna()
    out = {"n_total": len(df)}
    for ph in range(3):
        s = df.iloc[ph::3]
        r = {"n": len(s), "ic": round(stats.spearmanr(s["z"], s["fwd3"]).statistic, 4)}
        r["parcial_p7"] = partial(s["z"], s["fwd3"], [s["p7"]])
        r["parcial_HAR(1,7,30)"] = partial(s["z"], s["fwd3"], [s["p1"], s["p7"], s["p30"]])
        r["parcial_HAR+DVOL"] = partial(s["z"], s["fwd3"], [s["p1"], s["p7"], s["p30"], s["dvol"]])
        r["ic_p7_solo"] = round(stats.spearmanr(s["p7"], s["fwd3"]).statistic, 4)
        k = int(len(s) * 0.6)
        r["is"], r["oos"] = (round(stats.spearmanr(s["z"][:k], s["fwd3"][:k]).statistic, 4),
                             round(stats.spearmanr(s["z"][k:], s["fwd3"][k:]).statistic, 4))
        r["oos_parcial_HAR+DVOL"] = partial(s["z"][k:], s["fwd3"][k:], [s["p1"][k:], s["p7"][k:], s["p30"][k:], s["dvol"][k:]])
        out[f"fase{ph}"] = r
    out["corr_z_p7"] = round(stats.spearmanr(df["z"], df["p7"]).statistic, 3)
    print(out)
