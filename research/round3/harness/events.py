"""Event-study con placebo de fechas aleatorias emparejadas (mismo número de eventos, mismo
régimen BULL/BEAR y misma hora del día UTC; opcionalmente mismo día de la semana)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps

from .align import asof, realized_vol, utc_index


def window_returns(close: pd.Series, anchors, start_off, end_off) -> pd.Series:
    """log(P(a+end_off)/P(a+start_off)) por ancla. Offsets pueden ser negativos ('-24h')."""
    a = utc_index(anchors)
    s, e = pd.Timedelta(start_off), pd.Timedelta(end_off)
    c = close.dropna().sort_index()
    p0 = asof(c, a + s).to_numpy()
    p1 = asof(c, a + e).to_numpy()
    r = np.log(p1 / p0)
    r[(a + s) < c.index[0]] = np.nan
    r[(a + e) > c.index[-1]] = np.nan
    return pd.Series(r, index=a)


def _strata(times: pd.DatetimeIndex, reg: np.ndarray | None, match: tuple[str, ...]) -> np.ndarray:
    keys = []
    for m in match:
        if m == "regime":
            keys.append(np.nan_to_num(reg, nan=0).astype(int) if reg is not None else np.zeros(len(times), int))
        elif m == "hour":
            keys.append(times.hour.to_numpy())
        elif m == "weekday":
            keys.append(times.weekday.to_numpy())
        else:
            raise ValueError(f"match desconocido: {m}")
    if not keys:
        return np.zeros(len(times), dtype=object)
    return np.array(["|".join(map(str, k)) for k in zip(*keys)], dtype=object)


def _placebo_means(ev_keys, cand_keys, cand_vals, n_rep, rng):
    """Para cada réplica, sortea un candidato del mismo estrato por evento y promedia.

    Los eventos cuyo estrato no tiene candidatos NO se emparejan contra otro estrato: quedan fuera
    del test (se devuelve la máscara `tested`). Si ningún evento tiene candidatos, null=None."""
    ev_keys = np.asarray(ev_keys, dtype=object)
    cand_keys = np.asarray(cand_keys, dtype=object)
    cand_vals = np.asarray(cand_vals, dtype=float)
    ok_c = np.isfinite(cand_vals)
    cand_keys, cand_vals = cand_keys[ok_c], cand_vals[ok_c]
    tested = np.zeros(len(ev_keys), dtype=bool)
    total = np.zeros(n_rep)
    missing = []
    for k in pd.unique(ev_keys):
        sel = ev_keys == k
        pool = cand_vals[cand_keys == k]
        if len(pool) == 0:
            missing.append(k)
            continue
        tested |= sel
        draws = pool[rng.integers(0, len(pool), size=(n_rep, int(sel.sum())))]
        total += draws.sum(axis=1)
    if not tested.any():
        return None, tested, missing
    return total / tested.sum(), tested, missing


def event_study(
    close: pd.Series,
    events,
    start_off="0h",
    end_off="24h",
    *,
    expected_sign: int = 1,
    regime: pd.Series | None = None,
    match: tuple[str, ...] = ("regime", "hour"),
    n_placebo: int = 2000,
    vol_window: int = 24 * 7,
    oos_frac: float = 0.6,
    seed: int = 0,
    candidate_step: str | None = None,
) -> dict:
    """CAR (log) de cada evento en [evento+start_off, evento+end_off] contra placebo.

    - candidatos placebo: instantes de la grilla de `close` (o cada `candidate_step`) cuya
      ventana no se superpone con ninguna ventana de evento (± largo de ventana).
    - p_placebo (bilateral) = P(|media placebo - centro| >= |media eventos - centro|).
    - p_one = P(media placebo en la dirección esperada >= observada).
    - Control por vol: mismo test con CAR / (vol realizada previa × sqrt(barras de ventana)).
    - OOS: primer 60 % de eventos vs último 40 %.
    """
    rng = np.random.default_rng(seed)
    c = close.dropna().sort_index()
    c.index = utc_index(c.index)
    ev_all = utc_index(pd.DatetimeIndex(events).dropna()).sort_values()
    n_raw = len(ev_all)
    s, e = pd.Timedelta(start_off), pd.Timedelta(end_off)
    # 1) Mismo instante anunciado en varias fuentes = UN evento (la serie de precios es de un activo).
    ev = ev_all.unique()
    n_unique_instant = len(ev)
    # 2) Anclas que, alineadas a la grilla de precios, usan las mismas velas de inicio y fin de
    #    ventana tienen retornos idénticos: se cuentan una vez (se conserva la más temprana).
    p0 = c.index.searchsorted(ev + s, side="right") - 1
    p1 = c.index.searchsorted(ev + e, side="right") - 1
    inside = (p0 >= 0) & ((ev + e) <= c.index[-1])
    key = pd.Series(list(zip(p0, p1)), index=range(len(ev)))
    dup_bar = np.zeros(len(ev), dtype=bool)
    dup_bar[inside] = key[inside].duplicated(keep="first").to_numpy()
    ev = ev[~dup_bar]
    n_unique = len(ev)
    win = e - s
    ev_ret = window_returns(c, ev, s, e)
    keep = ev_ret.notna().to_numpy()
    ev, ev_ret = ev[keep], ev_ret[keep]
    n = len(ev)
    if n < 5:
        return {"error": f"eventos insuficientes (n={n})", "n_events": n, "n_raw": n_raw, "n_unique": n_unique,
                "n_dup_instant": n_raw - n_unique_instant, "n_dup_bar": n_unique_instant - n_unique}

    grid = c.index if candidate_step is None else pd.date_range(c.index[0], c.index[-1], freq=candidate_step)
    grid = grid[(grid + s >= c.index[0]) & (grid + e <= c.index[-1])]
    # Excluir candidatos cuya ventana toque una ventana de evento (con margen = largo de ventana).
    lo = (ev + s - win).asi8
    hi = (ev + e + win).asi8
    g0, g1 = (grid + s).asi8, (grid + e).asi8
    j = np.searchsorted(lo, g1, side="right") - 1
    clash = (j >= 0) & (g0 <= hi[np.clip(j, 0, None)])
    cand = grid[~clash]
    cand_ret = window_returns(c, cand, s, e)
    ok = cand_ret.notna().to_numpy()
    cand, cand_ret = cand[ok], cand_ret.to_numpy()[ok]

    reg_ev = asof(regime, ev + s).to_numpy() if regime is not None else None
    reg_cd = asof(regime, cand + s).to_numpy() if regime is not None else None
    # Hora/día del ancla del evento (no del inicio de ventana): el placebo replica esa fase.
    ek = _strata(ev, reg_ev, match)
    ck = _strata(cand, reg_cd, match)

    def _test(ev_vals, cd_vals, ek_, ck_, rng_):
        ev_vals = np.asarray(ev_vals, dtype=float)
        m_all = float(np.mean(ev_vals)) if len(ev_vals) else np.nan
        null, tested, missing = _placebo_means(ek_, ck_, cd_vals, n_placebo, rng_)
        base = {"mean": m_all, "n_tested": int(tested.sum()), "n_without_placebo": int((~tested).sum()),
                "n_events_no_placebo": int((~tested).sum()),  # alias (nombre usado por R)
                "strata_without_candidates": [str(x) for x in missing]}
        if null is None or not np.isfinite(null).any():
            base.update({"mean_tested": None, "placebo_mean": None, "placebo_sd": None, "p_placebo": None,
                         "p_one_sided": None, "note": "[harness] placebo vacío: estratos sin candidatos"})
            return base
        null = null[np.isfinite(null)]
        m = float(np.mean(ev_vals[tested]))  # el p compara solo eventos con placebo de su estrato
        center = float(np.mean(null))
        k = len(null)
        p_two = (1 + np.sum(np.abs(null - center) >= abs(m - center) - 1e-15)) / (1 + k)
        p_one = (1 + np.sum(expected_sign * null >= expected_sign * m - 1e-15)) / (1 + k)
        base.update({"mean_tested": m, "placebo_mean": center, "placebo_sd": float(np.std(null)),
                     "p_placebo": float(p_two), "p_one_sided": float(p_one)})
        if missing:
            base["note"] = (f"[harness] {int((~tested).sum())} eventos sin placebo (estratos sin candidatos: "
                            f"{', '.join(map(str, missing))}); excluidos del p")
        return base

    evr = ev_ret.to_numpy()
    out = {"window": [str(start_off), str(end_off)], "n_events": n, "n_raw": n_raw, "n_unique": n_unique,
           "n_dup_instant": n_raw - n_unique_instant, "n_dup_bar": n_unique_instant - n_unique,
           "n_duplicates_dropped": n_raw - n_unique, "n_candidates": int(len(cand)), "match": list(match),
           "expected_sign": expected_sign}
    out.update(_test(evr, cand_ret, ek, ck, rng))
    out["median"] = float(np.median(evr))
    out["hit_rate"] = float(np.mean(np.sign(evr) == expected_sign))
    out["t_vs_pool"] = float(sps.ttest_ind(evr, cand_ret, equal_var=False).statistic)
    out["sign_test_p"] = float(sps.binomtest(int(np.sum(evr > 0)), n, 0.5).pvalue)

    # Control por vol: normalizar por vol realizada previa al inicio de la ventana.
    rv = realized_vol(c, vol_window)
    step = np.median(np.diff(c.index.asi8))
    bars = max(1.0, win.value / step)
    ev_rv = asof(rv, ev + s).to_numpy() * np.sqrt(bars)
    cd_rv = asof(rv, cand + s).to_numpy() * np.sqrt(bars)
    ge, gc = np.isfinite(ev_rv) & (ev_rv > 0), np.isfinite(cd_rv) & (cd_rv > 0)
    out["vol_normalized"] = _test(evr[ge] / ev_rv[ge], cand_ret[gc] / cd_rv[gc], ek[ge], ck[gc],
                                  np.random.default_rng(seed + 1))
    out["vol_normalized"]["n"] = int(ge.sum())

    k = int(n * oos_frac)
    out["oos"] = {}
    split = ev[k] if k < n else ev[-1] + pd.Timedelta(1, "ns")
    for name, sl, cm in (("is", slice(0, k), cand < split), ("oos", slice(k, n), cand >= split)):
        vals = evr[sl]
        if len(vals) == 0 or cm.sum() == 0:
            continue
        # placebo del mismo sub-período (un drift de largo plazo no se confunde con el evento)
        out["oos"][name] = {"n": int(len(vals)), "from": str(ev[sl][0]),
                            **_test(vals, cand_ret[cm], ek[sl], ck[cm], np.random.default_rng(seed + 2))}
    out["by_year"] = {str(y): float(v) for y, v in ev_ret.groupby(ev_ret.index.year).mean().items()}
    out["events"] = pd.DataFrame({"anchor": ev.astype(str), "ret": ev_ret.to_numpy(),
                                  "regime": reg_ev if reg_ev is not None else np.nan}).to_dict("records")
    return out
