"""K3-15 — Liquidez neta Fed (WALCL − RRP − TGA), cambio semanal -> BTC 5-10 días.

Diseño fijado ANTES de mirar resultados:
- liquidez neta = WALCL (M$) − WTREGEN (M$) − RRPONTSYD (B$ × 1000), nivel del miércoles.
- Causalidad: H.4.1 se publica el jueves 16:30 ET con el nivel del miércoles (WALCL y WTREGEN). RRP (NY Fed) del
  miércoles se publica el jueves 08:00 ET. Todo -> available_at = jueves 16:30 ET de esa semana (conservador).
  Los feriados que mueven la H.4.1 (miércoles/jueves) retrasan 1 día: se aplica +1 día hábil si el jueves es feriado.
- Primaria: Δ semanal de la liquidez neta (en % del nivel previo), mecanismo +1 (expansión -> BTC sube), horizonte 7D;
  también 5D y 10D de la ficha. decision=on_update (1 obs por publicación).
- Variantes: (1) Δ semanal [primaria], (2) Δ 4 semanas, (3) z-score 52 sem del nivel neto.
- Control: DXY (retorno 5 sesiones, conocido al cierre NY) además de vol realizada.
- Nota de vintage: FRED entrega la serie con la última revisión (WALCL/WTREGEN casi no se revisan; RRP no). No hay key
  ALFRED en la máquina, se declara.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.data import fred, tradfi

ID, TITLE = "K3-15", "Fed Balance-Sheet / Reserves Weekly Delta -> BTC (liquidez neta)"
walcl, tga, rrp = fred.series("WALCL"), fred.series("WTREGEN"), fred.series("RRPONTSYD")
df = pd.DataFrame({"walcl": walcl, "tga": tga}).dropna()
df["rrp"] = rrp.reindex(df.index) * 1000.0  # RRP diario: valor del miércoles (B$ -> M$)
df = df.dropna()
net = df["walcl"] - df["tga"] - df["rrp"]
et = (df.index.tz_convert("UTC") + pd.Timedelta("1D") + pd.Timedelta("16h30m")).tz_localize(None)
avail = pd.DatetimeIndex(et).tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
ok = ~pd.isna(avail)
net, avail = net[ok], avail[ok]
from harness import stats  # noqa: E402
stats.assert_causal_stamps(net.index, avail, "1D")


def at(s):
    s = s.copy(); s.index = avail[: len(s)]; return s.dropna()


d1 = at(net.pct_change())
d4 = at(net.pct_change(4))
z52 = at((net - net.rolling(52, min_periods=26).mean()) / net.rolling(52, min_periods=26).std())
dxy = tradfi.daily("DX-Y.NYB")["close"]
dxy5 = np.log(dxy).diff(5)
px, fr = t.btc("1d"), t.funding()
common = dict(close=px, horizons=["5D", "7D", "10D"], primary="7D", expected_sign=1, decision="on_update",
              controls={"dxy_5d": dxy5}, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0.0025, 1.0, np.where(s < -0.0025, -1.0, 0.0))  # noqa: E731
variants = [
    {"name": "delta_1w", "primary": True, "description": "Δ semanal % liquidez neta; long si >+0.25 %, short si <−0.25 %",
     "result": t.battery.continuous(d1, rule=rule, hold="7D", **common)},
    {"name": "delta_4w", "description": "Δ 4 semanas % liquidez neta", "result": t.battery.continuous(d4, **common)},
    {"name": "z52_level", "description": "z-score 52 sem del nivel neto", "result": t.battery.continuous(z52, **common)},
]
t.finalize(ID, TITLE, variants, [
    t.src({"name": "FRED WALCL (balance Fed)", "url": "https://fred.stlouisfed.org/series/WALCL"}, walcl),
    t.src({"name": "FRED WTREGEN (TGA)", "url": "https://fred.stlouisfed.org/series/WTREGEN"}, tga),
    t.src({"name": "FRED RRPONTSYD (RRP)", "url": "https://fred.stlouisfed.org/series/RRPONTSYD"}, rrp),
    t.src(t.SRC_YAHOO("DX-Y.NYB"), dxy), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr)],
    notes=("available_at = jueves 16:30 ET (H.4.1) con el nivel del miércoles; RRP = valor del miércoles. Series FRED con "
           "la última revisión (sin ALFRED). Control extra: DXY 5 sesiones (partial_all_controls). "
           f"n semanas={len(net)}."))
