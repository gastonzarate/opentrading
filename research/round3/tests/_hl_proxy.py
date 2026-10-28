"""Panel horario de posiciones de wallets de Hyperliquid (PROXY top-N) reconstruido de userFillsByTime."""
import numpy as np
import pandas as pd

from harness.cache import cache_file
from harness.data import hl_wallets as hw


def load_panel(coin, px_h, min_wallets=100, max_hours_gap=None):
    """Devuelve (pos DataFrame horario [t x wallet] en unidades del coin, wallets usadas, Tstart).
    Panel FIJO: wallets cuyo primer fill (T0) es <= Tstart; Tstart = primer instante con >= min_wallets cubiertas."""
    sample = pd.read_parquet("/Users/gaston/.cache/opentrading-research/t2/hl_sample.parquet")
    fl = {}
    for a in sample.index:
        if not cache_file("hl_wallets", f"fills/{a}").exists():
            continue  # solo wallets ya descargadas
        try:
            f = hw.fills(a)
        except Exception:  # noqa: BLE001
            continue
        if len(f):
            fl[a] = f
    t0 = pd.Series({a: f.index.min() for a, f in fl.items()}).sort_values()
    if len(t0) < min_wallets:
        raise RuntimeError(f"solo {len(t0)} wallets con fills")
    tstart = t0.iloc[min_wallets - 1].ceil("h")
    use = t0[t0 <= tstart].index
    grid = px_h.index[px_h.index >= tstart]
    pos = {}
    for a in use:
        f = fl[a]
        c = f[f["coin"] == coin]
        if c.empty:
            pos[a] = pd.Series(0.0, index=grid)
            continue
        after = c["start_position"] + c["sz"] * c["side"].map({"B": 1.0, "A": -1.0})
        s = after.groupby(level=0).last()
        first_start = float(c["start_position"].iloc[0])
        s = pd.concat([pd.Series([first_start], index=[tstart - pd.Timedelta("1s")]), s]).sort_index()
        pos[a] = s.reindex(s.index.union(grid)).ffill().reindex(grid)
    return pd.DataFrame(pos), list(use), tstart


def concentration(pos, px):
    """Por hora: shares de OI long y short (en USD) -> HHI, top-5 share y totales."""
    notion = pos.mul(px.reindex(pos.index).to_numpy()[:, None])
    L, S = notion.clip(lower=0), (-notion).clip(lower=0)
    out = pd.DataFrame(index=pos.index)
    for name, M in (("L", L), ("S", S)):
        tot = M.sum(axis=1).replace(0, np.nan)
        sh = M.div(tot, axis=0)
        out[f"hhi_{name}"] = (sh ** 2).sum(axis=1)
        out[f"top5_{name}"] = np.sort(sh.fillna(0).to_numpy(), axis=1)[:, -5:].sum(axis=1)
        out[f"oi_{name}"] = tot
    out["gross"] = out["oi_L"].fillna(0) + out["oi_S"].fillna(0)
    out["net"] = out["oi_L"].fillna(0) - out["oi_S"].fillna(0)
    return out
