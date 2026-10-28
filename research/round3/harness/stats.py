"""Estadística de la batería: IC Spearman (solapado / no solapado), permutación por bloques,
OOS 60/40, walk-forward, IC parcial controlando por vol realizada y sonda de look-ahead."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps
import statsmodels.api as sm

from .align import n_phases, nonoverlap_mask, nonoverlap_offsets


def _rank(a: np.ndarray) -> np.ndarray:
    return sps.rankdata(a)


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean()
    b = b - b.mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / den) if den > 0 else np.nan


def spearman(x, y) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3:
        return np.nan
    return _corr(_rank(x[ok]), _rank(y[ok]))


def auto_block(n: int) -> int:
    return max(1, int(round(n ** (1 / 3))))


def _block_perms(n: int, block: int, n_perm: int, rng: np.random.Generator) -> np.ndarray:
    """Índices permutados por bloques contiguos (preserva autocorrelación dentro del bloque)."""
    starts = np.arange(0, n, block)
    blocks = [np.arange(s, min(s + block, n)) for s in starts]
    out = np.empty((n_perm, n), dtype=np.int64)
    for i in range(n_perm):
        order = rng.permutation(len(blocks))
        out[i] = np.concatenate([blocks[j] for j in order])
    return out


def perm_pvalue(x, y, *, n_perm: int = 2000, block: int | None = None, seed: int = 0) -> dict:
    """p-valor bilateral del IC Spearman permutando x por bloques. p = (1+#|null|>=|obs|)/(1+n_perm)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    n = len(x)
    if n < 8:
        return {"ic": np.nan, "p": np.nan, "n": n, "block": None, "n_perm": 0}
    rx, ry = _rank(x), _rank(y)
    obs = _corr(rx, ry)
    b = block or auto_block(n)
    idx = _block_perms(n, b, n_perm, np.random.default_rng(seed))
    rxp = rx[idx]
    rxp = rxp - rxp.mean(axis=1, keepdims=True)
    ryc = ry - ry.mean()
    null = (rxp @ ryc) / np.sqrt((rxp ** 2).sum(axis=1) * (ryc ** 2).sum())
    p = (1 + np.sum(np.abs(null) >= abs(obs) - 1e-12)) / (1 + n_perm)
    return {"ic": obs, "p": float(p), "n": n, "block": b, "n_perm": n_perm,
            "null_p95": float(np.quantile(np.abs(null), 0.95))}


def _residualize(r: np.ndarray, Z: np.ndarray) -> np.ndarray:
    Zc = np.column_stack([np.ones(len(r)), Z])
    beta, *_ = np.linalg.lstsq(Zc, r, rcond=None)
    return r - Zc @ beta


def partial_spearman(x, y, Z, *, n_perm: int = 0, block: int | None = None, seed: int = 0) -> dict:
    """IC parcial: correlación de rangos de x e y tras quitar (OLS) los rangos de los controles Z."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    Z = np.asarray(Z, float).reshape(len(x), -1)
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(Z).all(axis=1)
    x, y, Z = x[ok], y[ok], Z[ok]
    n = len(x)
    if n < 10:
        return {"ic": np.nan, "p": np.nan, "n": n}
    Zr = np.column_stack([_rank(Z[:, j]) for j in range(Z.shape[1])])
    rx, ry = _rank(x), _rank(y)
    ey = _residualize(ry, Zr)
    obs = _corr(_residualize(rx, Zr), ey)
    out = {"ic": obs, "n": n, "p": np.nan}
    if n_perm:
        Zc = np.column_stack([np.ones(n), Zr])
        H = Zc @ np.linalg.pinv(Zc)  # proyección; residuo = (I-H) x
        idx = _block_perms(n, block or auto_block(n), n_perm, np.random.default_rng(seed))
        X = rx[idx]
        Xr = X - X @ H.T
        Xr = Xr - Xr.mean(axis=1, keepdims=True)
        eyc = ey - ey.mean()
        null = (Xr @ eyc) / np.sqrt((Xr ** 2).sum(axis=1) * (eyc ** 2).sum())
        out["p"] = float((1 + np.sum(np.abs(null) >= abs(obs) - 1e-12)) / (1 + n_perm))
    return out


def hac_t(x, y, lags: int) -> float:
    """t de Newey-West de la pendiente rank(y)~rank(x) (para el IC solapado)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 10 or np.ptp(x[ok]) == 0 or np.ptp(y[ok]) == 0:
        return np.nan
    X = sm.add_constant(_rank(x[ok]))
    res = sm.OLS(_rank(y[ok]), X).fit(cov_type="HAC", cov_kwds={"maxlags": max(1, int(lags))})
    return float(res.tvalues[1])


def split_ic(x, y, frac: float = 0.6) -> dict:
    x, y = np.asarray(x, float), np.asarray(y, float)
    k = int(len(x) * frac)
    return {"is_ic": spearman(x[:k], y[:k]), "oos_ic": spearman(x[k:], y[k:]), "is_n": k, "oos_n": len(x) - k}


def walk_forward(x, y, n_folds: int = 5) -> dict:
    x, y = np.asarray(x, float), np.asarray(y, float)
    folds = np.array_split(np.arange(len(x)), n_folds)
    ics = [spearman(x[f], y[f]) for f in folds if len(f) >= 5]
    full = spearman(x, y)
    same = [np.sign(i) == np.sign(full) for i in ics if np.isfinite(i)]
    return {"fold_ic": ics, "same_sign_share": float(np.mean(same)) if same else np.nan}


def phase_consistent(ic0: float, phase_mean: float, k: int) -> bool:
    """phase_ok: con una sola fase, True. Si no, la media de fases debe tener el signo del IC de la
    fase 0 y |media| >= 0.5·|IC|. Ceros o NaN con más de una fase -> False (sin empates por accidente)."""
    if k <= 1:
        return True
    if not (np.isfinite(ic0) and np.isfinite(phase_mean)) or ic0 == 0 or phase_mean == 0:
        return False
    return bool(np.sign(phase_mean) == np.sign(ic0) and abs(phase_mean) >= 0.5 * abs(ic0))


def ic_suite(frame: pd.DataFrame, horizon, *, controls: list[str] = (), n_perm: int = 2000, seed: int = 0,
             block: int | None = None, oos_frac: float = 0.6) -> dict:
    """frame: columnas 'signal', 'fwd' (+ controles), índice = instantes de decisión (ordenados)."""
    df = frame.dropna(subset=["signal", "fwd"]).sort_index()
    n = len(df)
    out: dict = {"horizon": str(horizon), "n_overlap": n}
    if n < 10:
        out["error"] = f"muestra insuficiente (n={n})"
        return out
    spacing = np.median(np.diff(df.index.asi8)) if n > 1 else 1
    lags = int(np.ceil(pd.Timedelta(horizon).value / spacing))
    out["ic_overlap"] = spearman(df["signal"], df["fwd"])
    out["hac_t_overlap"] = hac_t(df["signal"], df["fwd"], lags)
    out["overlap_bars_per_horizon"] = lags
    # Decisiones tan espaciadas como el horizonte (semanal/mensual): la muestra solapada ya no
    # solapa casi nada y es la muestra efectiva. Solo informativo: la p sigue siendo la no solapada.
    sparse = bool(spacing >= pd.Timedelta(horizon).value)
    out["decision_spacing"] = str(pd.Timedelta(int(spacing)))
    out["sparse_decisions"] = sparse

    offs = nonoverlap_offsets(df.index, horizon)
    off_ics = [spearman(df["signal"][m], df["fwd"][m]) for m in offs]
    oa = np.asarray(off_ics, float)
    out["ic_nonoverlap_offsets"] = {"mean": float(np.nanmean(oa)) if np.isfinite(oa).any() else np.nan,
                                    "min": float(np.nanmin(oa)) if np.isfinite(oa).any() else np.nan,
                                    "max": float(np.nanmax(oa)) if np.isfinite(oa).any() else np.nan,
                                    "k": len(off_ics)}
    nm = nonoverlap_mask(df.index, horizon)
    no = df[nm]
    pp = perm_pvalue(no["signal"], no["fwd"], n_perm=n_perm, block=block, seed=seed)
    out.update({"ic_nonoverlap": pp["ic"], "p_perm": pp["p"], "n_nonoverlap": pp["n"], "perm_block": pp["block"],
                "n_perm": pp["n_perm"], "null_abs_ic_p95": pp.get("null_p95")})
    out["n_effective"] = n if sparse else pp["n"]
    # La p sale de la fase 0 del greedy. Con datos finos y horizontes largos la fase puede decidir el
    # resultado: exigir que la media de todas las fases tenga el mismo signo y >= la mitad del IC.
    om, ic0 = out["ic_nonoverlap_offsets"]["mean"], pp["ic"]
    k = out["ic_nonoverlap_offsets"]["k"]
    out["phase"] = {"mean": om, "min": out["ic_nonoverlap_offsets"]["min"], "max": out["ic_nonoverlap_offsets"]["max"],
                    "n": k, "n_total": n_phases(df.index, horizon)}
    out["phase_ok"] = phase_consistent(ic0, om, k)
    out["phase_same_sign_share"] = float(np.mean(np.sign(oa[np.isfinite(oa)]) == np.sign(ic0))) \
        if np.isfinite(oa).any() and np.isfinite(ic0) else np.nan
    s = split_ic(no["signal"], no["fwd"], oos_frac)
    k = s["is_n"]
    s["oos_p_perm"] = perm_pvalue(no["signal"][k:], no["fwd"][k:], n_perm=n_perm, seed=seed + 1)["p"]
    s["split_at"] = str(no.index[k]) if k < len(no) else None
    out["oos"] = s
    out["walk_forward"] = walk_forward(no["signal"], no["fwd"])
    if controls:
        pc = partial_spearman(no["signal"], no["fwd"], no[list(controls)], n_perm=n_perm, block=block, seed=seed + 2)
        out["partial"] = {"controls": list(controls), "ic": pc["ic"], "p_perm": pc["p"], "n": pc["n"]}
    # Media del fwd por quintil de señal (no solapado) para leer monotonía.
    try:
        q = pd.qcut(no["signal"].rank(method="first"), 5, labels=False)
        out["fwd_mean_by_quintile"] = [float(v) for v in no["fwd"].groupby(q).mean()]
    except ValueError:
        pass
    return out


def lookahead_probe(frame: pd.DataFrame) -> dict:
    """Heurística para detectar una señal mal estampada (available_at anterior al real).

    - `decay`: IC(señal_t, fwd_t) vs IC(señal_{t-1}, fwd_t). Una señal persistente y honesta da
      valores parecidos; si la señal contiene el futuro, colapsa al retrasarla una observación.
    - `implausible`: |IC| no solapado >= 0.3 en retornos cripto es casi seguro una fuga.
    No prueba ausencia de look-ahead: la garantía real es estampar bien available_at.
    """
    df = frame.dropna(subset=["signal", "fwd"]).sort_index()
    if len(df) < 20:
        return {"suspicious": False, "note": "n<20"}
    ic0 = spearman(df["signal"], df["fwd"])
    ic1 = spearman(df["signal"].shift(1), df["fwd"])
    ac = spearman(df["signal"].shift(1), df["signal"])
    decay = bool(abs(ic0) >= 0.1 and ac >= 0.5 and abs(ic1) < abs(ic0) / 3)
    implausible = bool(abs(ic0) >= 0.3)
    return {"ic_lag0": ic0, "ic_lag1": ic1, "signal_autocorr": ac, "decay": decay, "implausible": implausible,
            "suspicious": decay or implausible}


def assert_causal_stamps(observed_at, available_at, min_lag="0s") -> None:
    """Falla si algún available_at < observed_at + min_lag (p. ej. COT: martes -> viernes, min_lag='3D')."""
    o = pd.DatetimeIndex(observed_at)
    a = pd.DatetimeIndex(available_at)
    o = o.tz_localize("UTC") if o.tz is None else o
    a = a.tz_localize("UTC") if a.tz is None else a
    bad = a < o + pd.Timedelta(min_lag)
    if bad.any():
        raise AssertionError(f"{int(bad.sum())} valores con available_at antes de observed_at+{min_lag}: "
                             f"primero {o[bad][0]} -> {a[bad][0]}")
