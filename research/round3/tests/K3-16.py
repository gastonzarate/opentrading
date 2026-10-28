"""K3-16 — Colisión expiry trimestral cripto × FOMC/CPI -> vol amplificada.

Diseño fijado ANTES de mirar resultados:
- Colisión en el día t (00:00 UTC): existe un expiry trimestral Deribit (último viernes de mar/jun/sep/dic, 08:00 UTC)
  en (t, t+3d] Y un FOMC o CPI a ±2 días de ese expiry. Calendarios conocidos con meses de antelación.
- Objetivo: movimiento absoluto realizado de BTC en los siguientes 3D. expected_sign=+1. Pocos eventos -> power limitado.
- Variantes: (1) flag de colisión [primaria]; (2) solo expiry trimestral; (3) solo macro (FOMC/CPI en (t,t+3d]).
- Interacción: se reporta la media del objetivo en {ninguno, solo expiry, solo macro, ambos} y si 'ambos' supera
  la suma de efectos marginales (notas).
"""
import _t3 as t
import numpy as np
import pandas as pd

ID, TITLE = "K3-16", "Options Expiry × FOMC/CPI Collision"
px, fr = t.btc("1d"), t.funding()
cal = t.calendars_all()
days = px.index
macro = cal["fomc"].append(cal["cpi"]).sort_values()


def within(ev, lo_off, hi_off):
    e = ev.asi8
    return (np.searchsorted(e, (days + pd.Timedelta(hi_off)).asi8, side="right") - np.searchsorted(e, (days + pd.Timedelta(lo_off)).asi8, side="right")) > 0


E_ = within(cal["expiry_q"], "0D", "3D")
M_ = within(macro, "0D", "3D")
# macro a ±2d del expiry trimestral próximo
near = np.zeros(len(days), bool)
for ex in cal["expiry_q"]:
    mask = (days < ex) & (days >= ex - pd.Timedelta("3D"))
    has = ((macro >= ex - pd.Timedelta("2D")) & (macro <= ex + pd.Timedelta("2D"))).any()
    near[mask] = has
coll = pd.Series((E_ & near).astype(float), index=days)
only_e = pd.Series(E_.astype(float), index=days)
only_m = pd.Series(M_.astype(float), index=days)
common = dict(close=px, bars_per_h={"3D": 3}, horizons=["3D"], primary="3D", n_perm=5000, expected_sign=1)
variants = [
    {"name": "collision", "primary": True, "description": "expiry trimestral + FOMC/CPI ±2d", "result": t.vol_continuous(coll, **common)},
    {"name": "expiry_q_only", "description": "expiry trimestral en 3D", "result": t.vol_continuous(only_e, **common)},
    {"name": "macro_only", "description": "FOMC/CPI en 3D", "result": t.vol_continuous(only_m, **common)},
]
# tabla de interacción
tgt = np.log(px).diff().abs().rolling(3).sum().shift(-3)
cat = {"none": ~E_ & ~M_, "expiry_only": E_ & ~M_, "macro_only": ~E_ & M_, "both": E_ & M_, "collision_flag": coll.to_numpy() > 0}
tab = {k: (float(tgt[v].mean()) if v.sum() else None, int(v.sum())) for k, v in cat.items()}
inter = None
if tab["both"][0] is not None and all(tab[k][0] is not None for k in ("none", "expiry_only", "macro_only")):
    inter = tab["both"][0] - (tab["expiry_only"][0] + tab["macro_only"][0] - tab["none"][0])
t.finalize(ID, TITLE, variants, [{"name": "Calendarios FOMC/CPI/expiry (ver K3-14)", "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", "range": "2017..2026"},
           t.src(t.SRC_BINANCE, px)], vol_type=True,
           notes=f"Medias del movimiento abs. 3D fwd (media, n días): {tab}. Interacción (both − suma marginales) = {inter}. Pocos eventos: ~{int(coll.sum()/3)} colisiones (power limitado). Observación NO primaria: la variante macro_only (FOMC/CPI en 3D) sí predice vol (ver variants_tested); no se usa para el veredicto de K3-16.")
