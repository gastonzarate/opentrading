"""Re-corridas independientes de K3-24 y K2-25 (T1) por R. No importan el harness.

K3-24: z del funding contra su propio slot (00/08/16 UTC, 30 liquidaciones previas del slot) en el
  instante de liquidación → retorno fwd 8 h de BTCUSDT perp (velas 1h, índice = fin de vela).
  Pedido del TL: IC parcial controlando por el NIVEL de funding (y por vol realizada 30 d). Si se va
  a ~0, es redundante con #6.
K2-25: señal = −sign(funding del settlement anterior) en t0 = settlement − 30 min → retorno fwd 30 min
  (velas 5m). Placebo amplio: la misma señal (último funding liquidado) en TODAS las demás medias
  horas del día, no solo 4 h antes. Diferencia de "IC" (con señal ±1 equivale a diferencia de medias
  firmadas) y de trade medio, con permutación de etiquetas slot pre-corte / resto.
"""
import glob
import os

import numpy as np
import pandas as pd
from scipy import stats

D = os.path.expanduser("~/.cache/opentrading-research/data")
rng = np.random.default_rng(20261028)
COST = 0.0008


def load(pattern):
    fs = sorted(f for f in glob.glob(pattern) if f.endswith(".parquet"))
    df = pd.concat(pd.read_parquet(f) for f in fs).sort_index()
    return df[~df.index.duplicated(keep="last")]


def funding():
    f = load(f"{D}/binance/um/funding/BTCUSDT/*.parquet")
    s = f[f.columns[0]] if isinstance(f, pd.DataFrame) else f
    s = s.astype(float)
    return s[s.index.minute == 0]


def resid_rank(y, X):
    ry = stats.rankdata(y)
    Z = np.column_stack([np.ones(len(y))] + [stats.rankdata(x) for x in X])
    b, *_ = np.linalg.lstsq(Z, ry, rcond=None)
    return ry - Z @ b


def k3_24():
    px = load(f"{D}/binance/um/klines/BTCUSDT/1h/*.parquet")["close"].astype(float)
    fr = funding()
    zs = pd.Series(np.nan, index=fr.index)
    for h in (0, 8, 16):
        s = fr[fr.index.hour == h]
        zs[s.index] = ((s - s.rolling(30).mean().shift(1)) / s.rolling(30).std().shift(1)).to_numpy()
    df = pd.DataFrame({"z": zs, "lvl": fr, "lvl3": fr.rolling(3).mean()}).dropna()
    df = df[df.index.isin(px.index)]
    lr = np.log(px).diff()
    rv = lr.rolling(24 * 30).std()
    df["rv"] = rv.reindex(df.index).to_numpy()
    df["fwd"] = np.log(px.reindex(df.index + pd.Timedelta("8h")).to_numpy() / px.reindex(df.index).to_numpy())
    df = df.dropna()
    ic = stats.spearmanr(df["z"], df["fwd"]).statistic
    out = {"id": "K3-24", "n": len(df), "ic": round(ic, 4)}
    ey = resid_rank(df["fwd"], [df["rv"]])
    out["parcial_vol"] = round(np.corrcoef(resid_rank(df["z"], [df["rv"]]), ey)[0, 1], 4)
    for lab, ctr in (("parcial_vol+nivel", [df["rv"], df["lvl"]]), ("parcial_vol+nivel_24h", [df["rv"], df["lvl3"]])):
        ex, eyy = resid_rank(df["z"], ctr), resid_rank(df["fwd"], ctr)
        obs = np.corrcoef(ex, eyy)[0, 1]
        n, b = len(ex), max(1, round(len(ex) ** (1 / 3)))
        blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
        null = np.array([np.corrcoef(ex[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], eyy)[0, 1]
                         for _ in range(2000)])
        out[lab] = round(obs, 4)
        out[f"p_{lab}"] = round((1 + (np.abs(null) >= abs(obs)).sum()) / 2001, 4)
    out["ic_nivel_solo"] = round(stats.spearmanr(df["lvl"], df["fwd"]).statistic, 4)
    out["corr_z_nivel"] = round(stats.spearmanr(df["z"], df["lvl"]).statistic, 3)
    k = int(len(df) * 0.6)
    out["is"], out["oos"] = (round(stats.spearmanr(df["z"][:k], df["fwd"][:k]).statistic, 4),
                             round(stats.spearmanr(df["z"][k:], df["fwd"][k:]).statistic, 4))
    return out


def k2_25():
    px = load(f"{D}/binance/um/klines/BTCUSDT/5m/*.parquet")["close"].astype(float)
    px = px[px.index >= "2020-01-01"]
    fr = funding()
    grid = px.index[(px.index.minute % 30 == 0)]
    last = fr.reindex(fr.index.union(grid)).ffill().reindex(grid)  # último liquidado conocido en t
    sig = -np.sign(last)
    fwd = np.log(px.reindex(grid + pd.Timedelta("30min")).to_numpy() / px.reindex(grid).to_numpy())
    df = pd.DataFrame({"s": sig.to_numpy(), "fwd": fwd}, index=grid).dropna()
    df = df[df["s"] != 0]
    hm = df.index.hour * 60 + df.index.minute
    pre = np.isin(hm, [7 * 60 + 30, 15 * 60 + 30, 23 * 60 + 30])  # 30 min antes de 08/16/00 UTC
    df["tr"] = df["s"] * (np.exp(df["fwd"]) - 1) - COST
    df["sr"] = df["s"] * df["fwd"]  # retorno firmado bruto (equivale al contraste del IC con señal ±1)
    a, b = df[pre], df[~pre]
    obs_sr = a["sr"].mean() - b["sr"].mean()
    lab = pre.copy()
    null = np.empty(5000)
    v = df["sr"].to_numpy()
    for i in range(5000):
        g = rng.permutation(lab)
        null[i] = v[g].mean() - v[~g].mean()
    # IC por slot de media hora: ¿el pre-corte se destaca entre los 48 slots?
    slot_ic = df.groupby(hm)[["s", "fwd"]].apply(lambda x: stats.spearmanr(x["s"], x["fwd"]).statistic)
    rank_pre = {int(m): int((slot_ic > slot_ic.loc[m]).sum()) + 1 for m in (450, 930, 1410)}
    return {"id": "K2-25", "n_pre": int(pre.sum()), "n_resto": int((~pre).sum()),
            "IC_pre": round(stats.spearmanr(a["s"], a["fwd"]).statistic, 4),
            "IC_resto": round(stats.spearmanr(b["s"], b["fwd"]).statistic, 4),
            "ret_firmado_pre_bp": round(a["sr"].mean() * 1e4, 2), "ret_firmado_resto_bp": round(b["sr"].mean() * 1e4, 2),
            "p_diff_etiquetas": round((1 + (np.abs(null) >= abs(obs_sr)).sum()) / 5001, 4),
            "trade_neto_pre_bp": round(a["tr"].mean() * 1e4, 2), "rank_slots_pre_de_48": rank_pre,
            "IC_slots_media": round(float(slot_ic.mean()), 4), "IC_slots_sd": round(float(slot_ic.std()), 4)}


if __name__ == "__main__":
    print(k3_24())
    print(k2_25())
