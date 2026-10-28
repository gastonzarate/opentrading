"""Batería obligatoria del protocolo (BACKTEST-PROTOCOL.md §Batería), en dos sabores:

- `continuous(...)`: señal continua -> IC Spearman solapado y NO solapado por horizonte,
  permutación por bloques, OOS 60/40 + walk-forward, IC parcial controlando por vol
  realizada (y controles extra), sonda de look-ahead y P&L neto BULL/BEAR.
- `event(...)`: evento con fecha -> CAR vs placebo emparejado, OOS, control por vol y P&L.

Ambas devuelven un dict serializable (las claves que empiezan con '_' no se guardan).
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

from . import pnl as _pnl
from .align import (asof, cut_to_data_end, data_end, decision_times, forward_return, realized_vol,
                    regime as _regime, to_daily_close, utc_index)
from .events import event_study
from .stats import ic_suite, lookahead_probe


def _daily(close: pd.Series) -> pd.Series:
    c = close.dropna().sort_index()
    step = pd.Timedelta(int(np.median(np.diff(utc_index(c.index).asi8))))
    return c if step >= pd.Timedelta("1D") else to_daily_close(c)


def _signal_period(c: pd.Series, pos: pd.Series, start, end) -> tuple[pd.Series, pd.Series]:
    """Recorta precio y posición a [start, end] + 1 barra (la barra siguiente cobra el último retorno).
    Fuera de ese tramo no hay señal: incluirlo diluye Sharpe y retorno anual por sqrt/fracción."""
    bars = c.index
    i0 = int(bars.searchsorted(pd.Timestamp(start), side="left"))
    i1 = int(min(len(bars) - 1, bars.searchsorted(pd.Timestamp(end), side="right")))
    i0 = min(i0, i1)
    return c.iloc[i0:i1 + 1], pos.iloc[i0:i1 + 1]


def _window_fields(bt: dict, cs: pd.Series, c: pd.Series) -> None:
    """Ventana del P&L (período en que la señal existe; adentro, los días flat cuentan como 0) y
    cobertura = fracción de la historia de precios que cae en esa ventana."""
    bt["window_start"] = str(cs.index[0]) if len(cs) else None
    bt["window_end"] = str(cs.index[-1]) if len(cs) else None
    bt["coverage"] = float(len(cs) / len(c)) if len(c) else None


def continuous(
    signal: pd.Series,
    close: pd.Series,
    horizons=("1D", "3D", "7D"),
    *,
    expected_sign: int,
    primary: str | None = None,
    decision: str = "each_bar",
    max_age: str | None = None,
    vol_window: int = 30,
    controls: dict[str, pd.Series] | None = None,
    n_perm: int = 2000,
    seed: int = 0,
    rule: Callable[[pd.Series], pd.Series] | None = None,
    hold: str | None = None,
    funding: pd.Series | None = None,
    cost_rt: float = _pnl.DEFAULT_COST_RT,
    regime_close: pd.Series | None = None,
    regime_ma: int = 200,
) -> dict:
    """signal: índice = available_at (cuándo se conoce cada valor). close: índice = fin de vela.

    decision='each_bar'  -> se evalúa en cada barra con el último valor conocido (señales diarias).
    decision='on_update' -> se evalúa solo en la primera barra tras cada publicación (COT semanal).
    rule(señal_en_decisión) -> posición (-1/0/+1) en cada decisión; `hold` la cierra tras ese plazo.
    """
    if expected_sign not in (1, -1):
        raise ValueError("expected_sign debe ser +1 o -1 (dirección que predice el mecanismo)")
    dend = data_end()
    close, signal, funding, regime_close = (cut_to_data_end(x, dend) for x in (close, signal, funding, regime_close))
    controls = {k: cut_to_data_end(v, dend) for k, v in (controls or {}).items()}
    c = close.dropna().sort_index()
    c.index = utc_index(c.index)
    bars = c.index
    if decision == "on_update":
        dts = decision_times(signal.dropna().index, bars)
    elif decision == "each_bar":
        dts = bars
    else:
        raise ValueError("decision: 'each_bar' | 'on_update'")
    sig = asof(signal, dts, max_age=max_age)
    dts = dts[sig.notna().to_numpy()]
    sig = sig.dropna()
    frame = pd.DataFrame({"signal": sig.to_numpy()}, index=dts)
    frame["rv"] = asof(realized_vol(c, vol_window), dts).to_numpy()
    ctrl_names = ["rv"]
    for name, s in (controls or {}).items():
        frame[name] = asof(s, dts).to_numpy()
        ctrl_names.append(name)

    horizons = list(horizons)
    primary = primary or horizons[0]
    if primary not in horizons:
        raise ValueError("primary debe estar en horizons")
    out: dict = {"kind": "continuous", "data_end": str(dend) if dend is not None else None,
                 "expected_sign": expected_sign, "primary": primary, "decision": decision,
                 "vol_window_bars": vol_window, "range": [str(dts[0]), str(dts[-1])] if len(dts) else None,
                 "horizons": {}}
    for h in horizons:
        f = frame.copy()
        f["fwd"] = forward_return(c, dts, h).to_numpy()
        res = ic_suite(f, h, controls=["rv"], n_perm=n_perm, seed=seed)
        if len(ctrl_names) > 1:
            extra = ic_suite(f.dropna(subset=ctrl_names), h, controls=ctrl_names, n_perm=n_perm, seed=seed)
            res["partial_all_controls"] = extra.get("partial")
        out["horizons"][h] = res
        if h == primary:
            out["lookahead_probe"] = lookahead_probe(f)
            out["_frame"] = f

    reg = _regime(regime_close if regime_close is not None else _daily(c), regime_ma)
    if rule is not None:
        decided = pd.Series(np.asarray(rule(frame["signal"]), dtype=float), index=dts)
        guard = {"applied": False}
        eff_hold = hold
        if hold is None and max_age is None:
            # Sin hold ni max_age explícitos: no arrastrar posiciones con un dato viejo (huecos de
            # publicación). Tope = 1.5 × periodicidad nativa de la SEÑAL (mediana de diffs de su
            # available_at), nunca de la grilla de barras.
            pub = utc_index(signal.dropna().index).unique().sort_values()
            if len(pub) > 2:
                diffs = np.diff(pub.asi8)
                period = pd.Timedelta(int(np.median(diffs)))
                p95 = pd.Timedelta(int(np.percentile(diffs, 95)))
                bar = pd.Timedelta(int(np.median(np.diff(bars.asi8)))) if len(bars) > 1 else pd.Timedelta(0)
                # 1.1×p95 cubre huecos regulares (fin de semana en días hábiles, feriados del COT);
                # piso = 1 barra (señal más rápida que las velas).
                limit = max(1.5 * period, 1.1 * p95, bar)
                guard = {"applied": True, "periodicity": str(period), "p95_gap": str(p95), "bar": str(bar),
                         "max_age": str(limit)}
                if decision == "on_update":
                    eff_hold = limit
                else:
                    age = dts - pub[np.clip(pub.searchsorted(dts, side="right") - 1, 0, None)]
                    stale = np.asarray(age > limit)
                    guard["stale_decisions"] = int(stale.sum())
                    decided[stale] = 0.0
        pos = _pnl.hold_positions(decided, bars, eff_hold)
        # Sharpe/retorno anual sobre el período con señal, no sobre toda la historia de precios.
        if len(dts):
            end = dts[-1] + pd.Timedelta(eff_hold) if eff_hold is not None else bars[-1]
            cs, ps = _signal_period(c, pos, dts[0], end)
        else:
            cs, ps = c, pos
        bt = _pnl.backtest(cs, ps, cost_rt=cost_rt, funding=funding, regime=reg)
        _window_fields(bt, cs, c)
        out["_equity"] = bt.pop("equity")
        bt["hold"] = str(eff_hold) if eff_hold is not None else None
        bt["stale_guard"] = guard
        bt["max_age_default"] = guard.get("max_age")  # None si no se aplicó
        out["pnl"] = bt
    return out


def event(
    close: pd.Series,
    events,
    start_off: str = "0h",
    end_off: str = "24h",
    *,
    expected_sign: int,
    match: tuple[str, ...] = ("regime", "hour"),
    n_placebo: int = 2000,
    vol_window: int | None = None,
    seed: int = 0,
    trade: bool = True,
    funding: pd.Series | None = None,
    cost_rt: float = _pnl.DEFAULT_COST_RT,
    regime_close: pd.Series | None = None,
    regime_ma: int = 200,
) -> dict:
    """Event-study + P&L de la regla 'posición expected_sign durante la ventana de cada evento'.

    Si start_off < 0 (entrar antes del evento) el evento debe ser conocido de antemano
    (calendario publicado). Para eventos no anticipables usar start_off >= 0.
    """
    dend = data_end()
    close, funding, regime_close = (cut_to_data_end(x, dend) for x in (close, funding, regime_close))
    events = cut_to_data_end(pd.DatetimeIndex(events), dend)
    c = close.dropna().sort_index()
    c.index = utc_index(c.index)
    step = pd.Timedelta(int(np.median(np.diff(c.index.asi8))))
    vw = vol_window or max(10, int(pd.Timedelta("7D") / step))
    reg = _regime(regime_close if regime_close is not None else _daily(c), regime_ma)
    res = event_study(c, events, start_off, end_off, expected_sign=expected_sign, regime=reg, match=match,
                      n_placebo=n_placebo, vol_window=vw, seed=seed)
    res["kind"] = "event"
    res["data_end"] = str(dend) if dend is not None else None
    if "error" in res:
        return res
    ev = pd.DatetimeIndex([e["anchor"] for e in res["events"]])
    s, e = pd.Timedelta(start_off), pd.Timedelta(end_off)
    if trade:
        pos = _pnl.positions_from_windows(c.index, [(t + s, t + e, expected_sign) for t in ev])
        cs, ps = _signal_period(c, pos, ev[0] + s, ev[-1] + e)
        bt = _pnl.backtest(cs, ps, cost_rt=cost_rt, funding=funding, regime=reg)
        _window_fields(bt, cs, c)
        res["_equity"] = bt.pop("equity")
        res["pnl"] = bt
    res["range"] = [str(ev[0]), str(ev[-1])]
    return res
