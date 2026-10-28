"""Re-corrida independiente de K1-17 por R. No importa el harness.

Hallazgo de fechado: en el subgraph GMX (Subsquid) `snapshotTimestamp` es el INICIO de un bucket
horario que se actualiza durante esa hora (a las 15:03 UTC ya existe el snapshot 15:00 con valores
parciales; la entidad trae `blockTimestamp` de la última actualización). El valor final del bucket
H se conoce recién en H+1h. El loader lo indexa en H: hasta 1 h de look-ahead.

Este script compara la señal fechada como el loader (lag=0) contra la fechada en el fin del bucket
(lag=1h) y reporta el IC no solapado en TODAS las fases de arranque (72 para 3D sobre datos
horarios), no solo en la fase 0, con permutación por bloques.
"""
import glob
import os

import numpy as np
import pandas as pd
from scipy import stats

D = os.path.expanduser("~/.cache/opentrading-research/data")
MK = {"BTC": "0x47c031236e19d024b42f8AE6780E44A573170703", "ETH": "0x70d95587d40A2caf56bd97485aB3Eec10Bee6336"}
rng = np.random.default_rng(20261028)


def load(pattern):
    fs = sorted(f for f in glob.glob(pattern) if f.endswith(".parquet"))
    df = pd.concat(pd.read_parquet(f) for f in fs).sort_index()
    return df[~df.index.duplicated(keep="last")]


def run(coin, lag_h, h_days=3, n_perm=2000):
    oi = load(f"{D}/gmx/oi/{MK[coin]}/*.parquet")
    oi = oi[oi.sum(axis=1) > 0]
    imb = (oi.iloc[:, 0] - oi.iloc[:, 1]) / oi.sum(axis=1)
    z = ((imb - imb.rolling(720).mean()) / imb.rolling(720).std()).dropna()
    z.index = z.index + pd.Timedelta(hours=lag_h)
    k = load(f"{D}/binance/um/klines/{coin}USDT/1h/*.parquet")
    close = k["close"].astype(float)
    close = close[close.index >= "2023-06-01"]
    t = z.index.intersection(close.index)
    fwd = np.log(close.reindex(t + pd.Timedelta(days=h_days)).to_numpy() / close.reindex(t).to_numpy())
    df = pd.DataFrame({"z": z.reindex(t).to_numpy(), "fwd": fwd}, index=t).dropna()
    step = h_days * 24
    ics = []
    for ph in range(step):
        s = df.iloc[ph::step]
        ics.append(stats.spearmanr(s["z"], s["fwd"]).statistic)
    ics = np.array(ics)
    s0 = df.iloc[0::step]
    rs, rf = stats.rankdata(s0["z"]), stats.rankdata(s0["fwd"])
    n, b = len(s0), max(1, round(len(s0) ** (1 / 3)))
    blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
    null = np.array([np.corrcoef(rs[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], rf)[0, 1]
                     for _ in range(n_perm)])
    ic0 = ics[0]
    # p de la media de fases: permutación del conjunto (misma permutación de bloques en el panel solapado)
    return dict(coin=coin, lag_h=lag_h, n_phase0=n, ic_phase0=round(ic0, 4),
                p_phase0=round((1 + (np.abs(null) >= abs(ic0)).sum()) / (n_perm + 1), 4),
                phases_mean=round(ics.mean(), 4), phases_min=round(ics.min(), 4), phases_max=round(ics.max(), 4),
                share_phases_le_minus010=round(float((ics <= -0.10).mean()), 3),
                ic_overlap=round(stats.spearmanr(df["z"], df["fwd"]).statistic, 4))


if __name__ == "__main__":
    for coin in ("ETH", "BTC"):
        for lag in (0, 1):
            print(run(coin, lag))
