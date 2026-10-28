"""Muestra del 10 % de REFUTADA de los bloques T2 y T3 (sorteo con default_rng(20261028) sobre la lista
ordenada de cada bloque, ceil(10 %)): T2 → K1-16; T3 → K3-04, K3-16. Re-corridas propias sin el harness.

- K1-16: spread de funding Hyperliquid(×8) − Binance (8h), z 720 h, vs retorno fwd 1D de BTCUSDT perp.
  IC no solapado en las 24 fases, p por permutación de la fase 0.
- K3-04: Δ del basis ln(BTC=F / spot) en las 5 sesiones previas a expiry−2d, vs retorno spot 2D.
  BTC=F conocido a las 17:05 ET de su sesión; spot = close 1h Binance previo.
- K3-16: flag "expiry trimestral Deribit en (t, t+3d] y FOMC/CPI a ±2 d del expiry" vs |ret| realizado
  3D forward; comparación de medias contra días sin flag con permutación por bloques de 7 días.
"""
import glob
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

D = os.path.expanduser("~/.cache/opentrading-research/data")
rng = np.random.default_rng(20261028)


def load(pattern):
    fs = sorted(f for f in glob.glob(pattern) if f.endswith(".parquet"))
    df = pd.concat(pd.read_parquet(f) for f in fs).sort_index()
    return df[~df.index.duplicated(keep="last")]


def perm_p(x, y, n=5000, block=1):
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    obs = np.corrcoef(rx, ry)[0, 1]
    m = len(rx)
    blocks = [np.arange(i, min(i + block, m)) for i in range(0, m, block)]
    null = np.array([np.corrcoef(rx[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], ry)[0, 1]
                     for _ in range(n)])
    return obs, (1 + (np.abs(null) >= abs(obs)).sum()) / (n + 1)


def k1_16():
    px = load(f"{D}/binance/um/klines/BTCUSDT/1h/*.parquet")["close"].astype(float)
    px = px[px.index >= "2023-04-01"]
    bf = load(f"{D}/binance/um/funding/BTCUSDT/*.parquet")
    bf = bf[bf.columns[0]] if isinstance(bf, pd.DataFrame) else bf
    hf = load(f"{D}/hyperliquid/funding/BTC/*.parquet")["funding_rate"] * 8
    bars = px.index
    b = bf.reindex(bars.union(bf.index)).ffill().reindex(bars)
    h = hf.reindex(bars.union(hf.index)).ffill().reindex(bars)
    sp = (h - b).dropna()
    z = ((sp - sp.rolling(720).mean()) / sp.rolling(720).std()).dropna()
    t = z.index
    fwd = np.log(px.reindex(t + pd.Timedelta("1D")).to_numpy() / px.reindex(t).to_numpy())
    df = pd.DataFrame({"z": z.to_numpy(), "f": fwd}, index=t).dropna()
    ics = [stats.spearmanr(df["z"].iloc[k::24], df["f"].iloc[k::24]).statistic for k in range(24)]
    s0 = df.iloc[::24]
    ic, p = perm_p(s0["z"].to_numpy(), s0["f"].to_numpy(), block=max(1, round(len(s0) ** (1 / 3))))
    return {"id": "K1-16", "n": len(s0), "ic_fase0": round(ic, 4), "p": round(p, 4),
            "fases_media": round(float(np.mean(ics)), 4), "fases_rango": [round(min(ics), 3), round(max(ics), 3)]}


def k3_04():
    y = pd.read_parquet(f"{D}/yahoo/daily/BTC=F/2017-01-01.parquet")
    y["sess"] = pd.to_datetime(y["session"])
    y = y.drop_duplicates("sess", keep="last")
    y["av"] = (y["sess"] + pd.Timedelta("17h05m")).dt.tz_localize("America/New_York", ambiguous="NaT",
                                                                   nonexistent="NaT").dt.tz_convert("UTC")
    y = y.dropna(subset=["av"])
    now = pd.Timestamp.now(tz="UTC")
    y = y[y["av"] <= now]  # descarta la sesión en curso (dato parcial)
    p1h = load(f"{D}/binance/spot/klines/BTCUSDT/1h/*.parquet")["close"].astype(float)
    sp = p1h.reindex(p1h.index.union(pd.DatetimeIndex(y["av"]) - pd.Timedelta("5min"))).ffill()
    y["spot"] = sp.reindex(pd.DatetimeIndex(y["av"]) - pd.Timedelta("5min")).to_numpy()
    y["basis"] = np.log(y["close"] / y["spot"])
    # vencimiento CME mensual = último viernes del mes
    months = pd.period_range("2017-12", "2026-12", freq="M")
    lf = []
    for m in months:
        d = m.end_time.normalize()
        while d.dayofweek != 4:
            d -= pd.Timedelta("1D")
        lf.append(d)
    lf = pd.DatetimeIndex(lf)
    y["exp"] = lf[lf.searchsorted(y["sess"].to_numpy(), side="left").clip(0, len(lf) - 1)]
    d1 = load(f"{D}/binance/spot/klines/BTCUSDT/1d/*.parquet")["close"].astype(float)
    rows = []
    for e, w in y.groupby("exp"):
        c = w[w["sess"] <= e - pd.Timedelta("2D")]
        if len(c) < 6 or len(w) < 8:
            continue
        t0 = c["av"].iloc[-1]
        dec = d1.index[d1.index.searchsorted(t0, side="left")] if t0 < d1.index[-1] else None
        if dec is None or dec + pd.Timedelta("2D") > d1.index[-1]:
            continue
        rows.append((dec, c["basis"].iloc[-1] - c["basis"].iloc[-6],
                     np.log(d1.loc[dec + pd.Timedelta("2D")] / d1.loc[dec])))
    r = pd.DataFrame(rows, columns=["t", "d5", "f"]).dropna()
    r = r[r["t"] >= y["av"].iloc[0] + pd.Timedelta("20D")]
    ic, p = perm_p(r["d5"].to_numpy(), r["f"].to_numpy())
    k = int(len(r) * 0.6)
    return {"id": "K3-04", "n": len(r), "ic": round(ic, 4), "p": round(p, 4),
            "is": round(stats.spearmanr(r["d5"][:k], r["f"][:k]).statistic, 3),
            "oos": round(stats.spearmanr(r["d5"][k:], r["f"][k:]).statistic, 3)}


def k3_16():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from harness.data import calendars, macro_cal  # calendarios ya auditados (FOMC por R, CPI por R)
    d1 = load(f"{D}/binance/spot/klines/BTCUSDT/1d/*.parquet")["close"].astype(float)
    days = d1.index
    fomc = calendars.fomc_meetings(2017)
    fomc = pd.DatetimeIndex(fomc.loc[fomc["kind"] == "scheduled", "announce_at"].dropna())
    macro = fomc.union(macro_cal.release_times("cpi")).sort_values()
    exq = []
    for yy in range(2017, 2027):
        for mm in (3, 6, 9, 12):
            d = pd.Timestamp(year=yy, month=mm, day=1, tz="UTC") + pd.offsets.MonthEnd(0)
            while d.dayofweek != 4:
                d -= pd.Timedelta("1D")
            exq.append(d + pd.Timedelta("8h"))
    exq = pd.DatetimeIndex(exq)
    flag = np.zeros(len(days), bool)
    for e in exq:
        if ((macro >= e - pd.Timedelta("2D")) & (macro <= e + pd.Timedelta("2D"))).any():
            flag |= (days < e) & (days >= e - pd.Timedelta("3D"))
    lr = np.log(d1).diff().abs()
    tgt = (lr.shift(-1) + lr.shift(-2) + lr.shift(-3)).to_numpy()  # |ret| de las 3 velas siguientes
    ok = np.isfinite(tgt)
    f, t = flag[ok], tgt[ok]
    obs = t[f].mean() - t[~f].mean()
    # permutación por bloques de 7 días del flag (preserva rachas)
    n, bl = len(f), 7
    blocks = [np.arange(i, min(i + bl, n)) for i in range(0, n, bl)]
    null = np.empty(5000)
    for i in range(5000):
        ff = f[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])]
        null[i] = t[ff].mean() - t[~ff].mean()
    return {"id": "K3-16", "dias_flag": int(f.sum()), "eventos": int(round(f.sum() / 3)),
            "abs3d_flag_%": round(t[f].mean() * 100, 2), "abs3d_resto_%": round(t[~f].mean() * 100, 2),
            "p_bloques": round((1 + (np.abs(null) >= abs(obs)).sum()) / 5001, 4)}


if __name__ == "__main__":
    for fn in (k1_16, k3_04, k3_16):
        print(fn())
