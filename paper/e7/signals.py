"""Posiciones objetivo de 7E V1 en un instante `cut` (borde de barra 15m), con las reglas congeladas sin cambios.

No hay reglas acá: se importan las funciones congeladas a través de la capa de datos de la sombra
(`research/round4_hf/r7e_forward.py`, que verifica el sha256 de cada archivo de e430825 al importarse) y se corren
sobre los datos cerrados hasta `cut`. Igual que en el backtest, la señal usa barras cerradas y la entrada es el open
de la barra siguiente, así que la posición objetivo en `cut` es el conjunto de trades con t_in <= cut < t_out.

Diferencia con la sombra diaria: la sombra corta en D+1 00:00; acá el corte es cada 15 min. Para 1h y 4h solo se
usan barras completas; las barras de relleno (precio plano) solo existen para que `trades_from_signals` tenga dónde
ubicar entradas y salidas futuras, y nada con t_in > cut entra en el objetivo.
"""
from __future__ import annotations

import hashlib
import os
import sys

import pandas as pd

import importlib.util

from frozen import RESEARCH_DIR

# r5a_run.py y run_round8.py (congelados, no se tocan) cargan al importarse
# /Users/gaston/Documents/.../research/validation/dsr.py. Bajo launchd, abrir algo en ~/Documents
# queda bloqueado por TCC y el tick se cuelga en open(). Si E7_DSR_PY apunta a una copia, se carga
# esa, solo si su sha256 es el de la copia verificada (dsr.py no está versionado en e430825).
DSR_DOCUMENTS = "/Users/gaston/Documents/Code/opentrading/research/validation/dsr.py"
DSR_SHA256 = "74bccf952d267c0a6e7bb4fce02b7689d48aa76b15702a71348caf8b4f5c1860"
DSR_COPY = os.environ.get("E7_DSR_PY")


class DsrMismatch(RuntimeError):
    pass


def _install_dsr_redirect(copy: str | None = DSR_COPY) -> None:
    if not copy:
        return
    if hashlib.sha256(open(copy, "rb").read()).hexdigest() != DSR_SHA256:
        raise DsrMismatch(f"{copy}: sha256 distinto de dsr.py verificado")
    orig = importlib.util.spec_from_file_location

    def spec_from_file_location(name, location=None, *a, **kw):
        if str(location) == DSR_DOCUMENTS:
            location = copy
        return orig(name, location, *a, **kw)

    importlib.util.spec_from_file_location = spec_from_file_location


_install_dsr_redirect()

sys.path.insert(0, str(RESEARCH_DIR))
import hf_lib as L  # noqa: E402
import r5c_run as C  # noqa: E402
import r7e_forward as FWD  # noqa: E402  (aborta si algún archivo congelado cambió)

MEMBERS = FWD.MEMBERS
RULE_TD = {"15min": pd.Timedelta("15min"), "1h": pd.Timedelta("1h"), "4h": pd.Timedelta("4h")}


def forward_sha() -> str:
    return hashlib.sha256(open(FWD.__file__, "rb").read()).hexdigest()


def fetch(cut: pd.Timestamp, p0: dict) -> dict:
    """Datos cerrados < cut. p0 = precio para el relleno (open de la barra en curso)."""
    raw = L.load(with_oi=False)
    k15, fund, oi = {}, {}, {}
    for s in L.PAIRS:
        base = raw["k15"][s]
        since = min(base.index[-1], cut - pd.Timedelta("3D"))
        tail = FWD._tail_klines(s, since, cut)
        k = pd.concat([base[base.index < since], tail])
        k = k[~k.index.duplicated(keep="last")].sort_index()
        k15[s] = k[k.index < cut]
        if k15[s].index[-1] + RULE_TD["15min"] != cut:
            raise RuntimeError(f"falta la barra 15m previa a {cut} en {s} (última {k15[s].index[-1]})")
        fb = raw["funding"][s]
        ft = FWD._tail_funding(s, cut - pd.Timedelta("10D"))
        f = pd.concat([fb[fb.index < cut - pd.Timedelta("10D")], ft])
        f = f[~f.index.duplicated(keep="last")].sort_index()
        fund[s] = f[f.index < cut]
        o = FWD._oi_5m(s, cut - pd.Timedelta("12h"), cut)
        oi[s] = o[o.index < cut]
    dv = {}
    for cur in ("BTC", "ETH"):
        hist = pd.read_pickle(os.path.join(C.R5C, f"dvol_{cur}.pkl"))["dvol"]
        t0 = cut - pd.Timedelta("45D")
        new = FWD._dvol(cur, t0, cut)
        d = pd.concat([hist[hist.index < t0], new])
        d = d[~d.index.duplicated(keep="last")].sort_index()
        dv[cur] = d[d.index < cut]
    return {"k15": k15, "funding": fund, "oi": oi, "dvol": dv, "p0": p0, "cut": cut}


def _bars(X, rule):
    """Como FWD.bars pero sin exigir que el corte caiga en borde de 1h/4h: se descarta la barra incompleta."""
    out, td = {}, RULE_TD[rule]
    for s in L.PAIRS:
        b = X["k15"][s] if rule == "15min" else L.resample(X["k15"][s], rule)
        b = b[b.index + td <= X["cut"]]
        out[s] = FWD._pad(b, rule, X["p0"][s])
    return out


def run_members(X) -> dict:
    orig = FWD.bars
    FWD.bars = _bars
    try:
        return FWD.run_members(X)
    finally:
        FWD.bars = orig


def targets(res: dict, cut: pd.Timestamp) -> list[dict]:
    """Trades vivos en `cut` (t_in <= cut < t_out) → posición objetivo por miembro y par."""
    out = []
    for k in MEMBERS:
        t = res.get(k)
        if t is None or t.empty:
            continue
        tin, tout = pd.to_datetime(t["t_in"]), pd.to_datetime(t["t_out"])
        live = t[(tin <= cut) & (tout > cut)]
        for r in live.itertuples():
            w = float(getattr(r, "w", 1.0)) if k == "F1" else 1.0
            out.append({"member": k, "pair": r.pair, "side": int(r.side), "w": w,
                        "t_in": str(pd.Timestamp(r.t_in)), "t_out": str(pd.Timestamp(r.t_out)),
                        "new": bool(pd.Timestamp(r.t_in) == cut)})
    return out
