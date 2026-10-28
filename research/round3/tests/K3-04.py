"""K3-04 — Presión de roll de futuros CME BTC (semana previa al vencimiento mensual) — con proxy de basis front.

Limitación declarada: no hay curva por contrato (CME 403). Se usa el basis front/spot (Yahoo BTC=F vs Binance spot,
ver _t3.cme_front_basis). El roll institucional mueve el basis del front antes del vencimiento.

Diseño fijado ANTES de mirar resultados:
- Eventos: cada vencimiento mensual CME (último viernes). t0 = cierre de la sesión Globex del miércoles previo (expiry−2d,
  conocido 17:05 ET).
- Señal: Δ basis (ln F/S) en las 5 sesiones previas a t0 (la 'semana de roll'). Compresión (Δ<0) = carry-unwind
  -> spot flojo: expected_sign = +1 (Δbasis↑ -> retorno spot forward ↑). Horizontes 1D, 2D, 3D; primario 2D. 1 obs/mes.
- Variantes: (1) Δ basis 5 sesiones [primaria]; (2) basis en nivel a t0; (3) evento: retorno de BTC spot [t0, t0+48h]
  de todos los vencimientos vs placebo de fechas aleatorias (CAR incondicional, sin signo asumido +1).
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.align import asof

ID, TITLE = "K3-04", "CME Bitcoin Futures Roll Pressure"
b = t.cme_front_basis()
px, fr, p1h = t.btc("1d"), t.funding(), t.btc("1h")
ex = pd.DatetimeIndex(sorted(set(b["expiry"])))
ex = ex[(ex > b.index[0].tz_localize(None).normalize() + pd.Timedelta("20D")) & (ex < b.index[-1].tz_localize(None).normalize())]
rows = []
for e in ex:
    w = b[(b["expiry"] == e)]
    if len(w) < 8:
        continue
    t0_sess = e - pd.Timedelta("2D")
    cand = w[pd.DatetimeIndex(w["sess"]) <= t0_sess]
    if len(cand) < 6:
        continue
    t0 = cand.index[-1]
    rows.append((t0, cand["basis"].iloc[-1] - cand["basis"].iloc[-6], cand["basis"].iloc[-1]))
sig = pd.DataFrame(rows, columns=["t0", "d5", "lvl"]).set_index("t0")
kw = dict(close=px, horizons=["1D", "2D", "3D"], primary="2D", expected_sign=1, decision="on_update", n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0, 1.0, -1.0)  # noqa: E731
t0s = pd.DatetimeIndex(sig.index)
variants = [
    {"name": "d_basis_5s", "primary": True, "description": "Δ basis 5 sesiones antes de expiry−2d", "result": t.battery.continuous(sig["d5"], rule=rule, hold="2D", **kw)},
    {"name": "basis_level", "description": "basis a t0", "result": t.battery.continuous(sig["lvl"], **kw)},
    {"name": "car_roll_window", "description": "CAR spot [t0,+48h] vs placebo (+1)", "result": t.battery.event(p1h, t0s, "0h", "48h", expected_sign=1, n_placebo=3000, funding=fr)},
]
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("BTC=F"), b), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr),
           {"name": "CME settlements — intentado", "url": "https://www.cmegroup.com/markets/cryptocurrencies/bitcoin/bitcoin.settlements.html", "range": "403 IP bloqueada"}],
           notes=f"Riesgo de roll: BTC=F continuo, contrato asumido rotado en el último viernes (basis medio monótono con DTE). {len(sig)} vencimientos mensuales; proxy de basis front (sin curva por contrato). 1 obs/mes -> power limitado.")
