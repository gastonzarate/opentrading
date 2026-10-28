"""P&L neto de una regla simple, tamaño fijo (notional 1, sin componer).

- La posición decidida en la barra t (conocida en t) cobra el retorno simple t -> t+1.
- Costo: cost_rt/2 por unidad de cambio de posición (0.08 % round-trip por defecto) y el
  cierre final al terminar la muestra.
- Funding (perps): en cada liquidación f con t < f <= t+1, pnl -= pos_t × rate_f
  (un long paga funding positivo; un short lo cobra).
- Split BULL/BEAR por régimen (close diario vs SMA200) en la barra de decisión.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .align import asof, utc_index

DEFAULT_COST_RT = 0.0008
YEAR = pd.Timedelta(days=365.25)


def positions_from_windows(bars, windows) -> pd.Series:
    """windows: iterable de (inicio, fin, lado). Posición = lado en barras t con inicio <= t < fin."""
    bars = utc_index(bars)
    pos = np.zeros(len(bars))
    for start, end, side in windows:
        i0 = bars.searchsorted(pd.Timestamp(start), side="left")
        i1 = bars.searchsorted(pd.Timestamp(end), side="left")
        pos[i0:i1] = side
    return pd.Series(pos, index=bars, name="position")


def hold_positions(decisions: pd.Series, bars, hold: str | pd.Timedelta | None = None) -> pd.Series:
    """Expande posiciones decididas en instantes discretos a la grilla de barras.
    hold=None: se mantiene hasta la próxima decisión. hold='7D': se cierra a los 7 días si no se renueva."""
    max_age = None if hold is None else pd.Timedelta(hold) - pd.Timedelta(1, "ns")
    return asof(decisions, utc_index(bars), max_age=max_age).fillna(0.0).rename("position")


def _metrics(net: np.ndarray, ppy: float) -> dict:
    if len(net) == 0:
        return {"total": 0.0, "ann_return": np.nan, "ann_vol": np.nan, "sharpe": np.nan, "max_dd": np.nan}
    eq = np.concatenate([[0.0], np.cumsum(net)])
    dd = eq - np.maximum.accumulate(eq)
    mu, sd = float(np.mean(net)), float(np.std(net, ddof=1)) if len(net) > 1 else np.nan
    return {"total": float(eq[-1]), "ann_return": mu * ppy, "ann_vol": sd * np.sqrt(ppy) if sd == sd else np.nan,
            "sharpe": (mu / sd) * np.sqrt(ppy) if sd and sd > 0 else np.nan, "max_dd": float(dd.min())}


def backtest(
    close: pd.Series,
    position: pd.Series,
    *,
    cost_rt: float = DEFAULT_COST_RT,
    funding: pd.Series | None = None,
    regime: pd.Series | None = None,
) -> dict:
    c = close.dropna().sort_index()
    c.index = utc_index(c.index)
    bars = c.index
    pos = position.reindex(bars).fillna(0.0).to_numpy(dtype=float)
    px = c.to_numpy(dtype=float)
    r = np.zeros(len(px))
    r[:-1] = px[1:] / px[:-1] - 1.0
    gross = pos * r
    turn = np.abs(np.diff(np.concatenate([[0.0], pos])))
    cost = turn * cost_rt / 2
    if len(pos):
        cost[-1] += abs(pos[-1]) * cost_rt / 2  # cierre al final de la muestra
    fund = np.zeros(len(px))
    funding_info = None
    if funding is not None and len(funding):
        f = funding.dropna().sort_index()
        f.index = utc_index(f.index)
        i = bars.searchsorted(f.index, side="left") - 1
        ok = (i >= 0) & (i < len(bars) - 1)
        np.add.at(fund, i[ok], -pos[i[ok]] * f.to_numpy()[ok])
        funding_info = {"from": str(f.index[0]), "to": str(f.index[-1]), "events": int(ok.sum())}
    net = gross - cost + fund
    spacing = pd.Timedelta(int(np.median(np.diff(bars.asi8)))) if len(bars) > 1 else pd.Timedelta("1D")
    ppy = YEAR / spacing

    # trades = tramos contiguos con posición constante != 0
    trades = []
    i = 0
    while i < len(pos):
        if pos[i] == 0:
            i += 1
            continue
        j = i
        while j + 1 < len(pos) and pos[j + 1] == pos[i]:
            j += 1
        tr = float(gross[i:j + 1].sum() + fund[i:j + 1].sum() - abs(pos[i]) * cost_rt)
        trades.append((bars[i], pos[i], tr))
        i = j + 1
    tr_ret = np.array([t[2] for t in trades])
    out = {"cost_rt": cost_rt, "funding": funding_info, "bars": int(len(bars)), "periods_per_year": float(ppy),
           "period": [str(bars[0]), str(bars[-1])] if len(bars) else None,
           "exposure": float(np.mean(pos != 0)) if len(pos) else 0.0, "n_trades": len(trades),
           "win_rate": float(np.mean(tr_ret > 0)) if len(tr_ret) else np.nan,
           "avg_trade": float(np.mean(tr_ret)) if len(tr_ret) else np.nan,
           "gross_total": float(gross.sum()), "cost_total": float(cost.sum()), "funding_total": float(fund.sum())}
    out.update(_metrics(net, ppy))
    if regime is not None:
        reg = asof(regime, bars).to_numpy()
        tr_reg = asof(regime, pd.DatetimeIndex([t[0] for t in trades])).to_numpy() if trades else np.array([])
        by = {}
        for lab, val in (("BULL", 1.0), ("BEAR", -1.0)):
            m = reg == val
            d = _metrics(net[m], ppy)
            sel = tr_ret[tr_reg == val] if len(tr_ret) else np.array([])
            d.update({"bars": int(m.sum()), "n_trades": int(len(sel)),
                      "win_rate": float(np.mean(sel > 0)) if len(sel) else np.nan})
            by[lab] = d
        out["by_regime"] = by
    out["equity"] = pd.Series(np.cumsum(net), index=bars)
    return out
