"""Re-corrida independiente de K3-07 por R (revisor). No importa el harness: lee los parquet
crudos de la caché y reimplementa fechado, retorno forward, IC no solapado, permutación y OOS.

Fechado propio: viernes de la semana del report_date a las 15:30 ET -> decisión en el primer
close diario (00:00 UTC) posterior. Cierres de gobierno con las tablas oficiales de la CFTC
(PR 7864-19 y Historical Special Announcements 2025), SIN margen extra. Se ignoran los
feriados comunes (sesgo hacia adelante de 1-3 días en ~40 reportes); por eso se corre además
una versión deliberadamente tardía (+7 días) como cota: si el IC no cambia de signo ni de
orden, el fechado no decide el veredicto.
"""
import glob
import os

import numpy as np
import pandas as pd
from scipy import stats

D = os.path.expanduser("~/.cache/opentrading-research/data")
rng = np.random.default_rng(20261028)

cot = pd.read_parquet(f"{D}/cftc/gpe5-46if/133741.parquet").sort_index()
net = (cot["lev_money_positions_long"] - cot["lev_money_positions_short"]) / cot["open_interest_all"]
z = (net - net.rolling(52, min_periods=26).mean()) / net.rolling(52, min_periods=26).std()

SHUT = {  # report_date -> publicación oficial
    "2018-12-24": "2019-02-01", "2018-12-31": "2019-02-05", "2019-01-08": "2019-02-08",
    "2019-01-15": "2019-02-12", "2019-01-22": "2019-02-15", "2019-01-29": "2019-02-19",
    "2019-02-05": "2019-02-22", "2019-02-12": "2019-02-26", "2019-02-19": "2019-03-01",
    "2019-02-26": "2019-03-05",
    "2025-09-30": "2025-11-19", "2025-10-07": "2025-11-21", "2025-10-14": "2025-11-25",
    "2025-10-21": "2025-12-02", "2025-10-28": "2025-12-05", "2025-11-04": "2025-12-09",
    "2025-11-10": "2025-12-10", "2025-11-18": "2025-12-12", "2025-11-25": "2025-12-15",
    "2025-12-02": "2025-12-17", "2025-12-09": "2025-12-19", "2025-12-16": "2025-12-23",
}


def release(rd: pd.Timestamp) -> pd.Timestamp:
    d = rd.tz_convert(None).normalize()
    key = d.strftime("%Y-%m-%d")
    day = pd.Timestamp(SHUT[key]) if key in SHUT else d + pd.Timedelta(days=4 - d.weekday())
    return (day + pd.Timedelta(hours=15, minutes=30)).tz_localize("America/New_York").tz_convert("UTC")


files = sorted(f for f in glob.glob(f"{D}/binance/spot/klines/BTCUSDT/1d/*.parquet"))
k = pd.concat(pd.read_parquet(f) for f in files).sort_index()
k = k[~k.index.duplicated(keep="last")]
close = k["close"].astype(float)  # índice = fin de vela (00:00 UTC del día siguiente)
bars = close.index


def run(extra_lag_days: int = 0, horizon_days: int = 7):
    rel = pd.DatetimeIndex([release(t) for t in z.index]) + pd.Timedelta(days=extra_lag_days)
    pos = bars.searchsorted(rel, side="left")  # primera barra >= publicación
    ok = (pos < len(bars)) & z.notna().to_numpy()
    dts = bars[pos[ok]]
    sig = z.to_numpy()[ok]
    df = pd.DataFrame({"sig": sig}, index=dts)
    df = df[~df.index.duplicated(keep="last")]
    p0 = close.reindex(df.index).to_numpy()
    p1 = close.reindex(df.index + pd.Timedelta(days=horizon_days)).to_numpy()
    df["fwd"] = np.log(p1 / p0)
    df = df.dropna()
    # greedy no solapado
    keep, last = [], None
    for t in df.index:
        if last is None or t >= last + pd.Timedelta(days=horizon_days):
            keep.append(t)
            last = t
    no = df.loc[keep]
    ic = stats.spearmanr(no["sig"], no["fwd"]).statistic
    # permutación iid y por bloques de 7
    rs, rf = stats.rankdata(no["sig"]), stats.rankdata(no["fwd"])
    n = len(no)
    null_iid = np.array([np.corrcoef(rng.permutation(rs), rf)[0, 1] for _ in range(5000)])
    b = 7
    blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
    null_blk = np.array([np.corrcoef(rs[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], rf)[0, 1]
                         for _ in range(5000)])
    k60 = int(n * 0.6)
    is_ic = stats.spearmanr(no["sig"][:k60], no["fwd"][:k60]).statistic
    oos_ic = stats.spearmanr(no["sig"][k60:], no["fwd"][k60:]).statistic
    q = no.groupby(pd.qcut(no["sig"].rank(method="first"), 5, labels=False))["fwd"].mean().round(4).tolist()
    return dict(lag=extra_lag_days, h=horizon_days, n_overlap=len(df), n=n, ic=round(ic, 4),
                p_iid=round((1 + (np.abs(null_iid) >= abs(ic)).sum()) / 5001, 4),
                p_block=round((1 + (np.abs(null_blk) >= abs(ic)).sum()) / 5001, 4),
                is_ic=round(is_ic, 4), oos_ic=round(oos_ic, 4), split=str(no.index[k60])[:10], quintiles=q,
                first=str(no.index[0])[:10], last=str(no.index[-1])[:10])


if __name__ == "__main__":
    for lag in (0, 7):
        for h in (7, 14):
            print(run(lag, h))
