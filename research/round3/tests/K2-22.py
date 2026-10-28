"""K2-22 — Cambios de rate-limit / especificación de la API de Binance spot como indicio de actividad del venue.

Fuente: CHANGELOG.md del repo oficial binance/binance-spot-api-docs (144 secciones fechadas, 2018-01-14 → 2026-10-27).
La página developers.binance.com responde 202 vacío; el repo en GitHub es el mismo documento con fechas por sección.

Diseño fijado ANTES de mirar resultados:
- Evento primario: sección del changelog cuyo texto menciona rate limit / weight / limit de pedidos (RATE_LIMIT, weight,
  rateLimit, 'Request weight', 'limit'). Se deduplica: se conserva la primera de cada racimo de 28 días (no solapado).
  available_at = fecha de la sección (00:00 UTC); la señal se toma en el cierre diario siguiente.
- Variable: actividad del venue = volumen en $ diario de BTCUSDT spot de Binance. Reloj sintético exp(cumsum(z)) con
  z = ln(vol_d / mediana móvil 60d previa): el CAR de la ventana = suma de desvíos de volumen. expected_sign=+1.
  Ventana primaria [0,+28d].
- Variantes: [0,+14d]; todos los eventos de 'Added'/'new endpoint' (nuevo producto/endpoint); retorno BTC [0,+14d]
  (incondicional, para ver si el cambio señala un régimen de precio).
- Placebo: ventanas aleatorias del mismo largo, mismo régimen (200dMA), sin tocar eventos. N chico -> exploratorio.
"""
import re

import _t3 as t
import numpy as np
import pandas as pd
from harness.http import get
from harness.cache import cached_frame

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-22", "Exchange API Rate-Limit/Spec Change as Flow Tell (Binance spot)"
URL = "https://raw.githubusercontent.com/binance/binance-spot-api-docs/master/CHANGELOG.md"


def fetch():
    txt = get(URL).text
    parts = re.split(r"^### (\d{4}-\d{2}-\d{2})\s*$", txt, flags=re.M)
    rows = [{"date": parts[i], "text": parts[i + 1]} for i in range(1, len(parts) - 1, 2)]
    return pd.DataFrame(rows)


cl = cached_frame("binance_changelog", "spot", fetch, ttl=24 * 3600.0, meta={"url": URL})
cl["d"] = pd.to_datetime(cl["date"]).dt.tz_localize("UTC").dt.as_unit("ns")
rl = cl["text"].str.contains(r"rate.?limit|RATE_LIMIT|weight|request limit|\blimit\b", case=False, regex=True)
newep = cl["text"].str.contains(r"\bAdded\b|new endpoint|new stream|introduc", case=False, regex=True)


def dedupe(ix, gap="28D"):
    out, last = [], None
    for d in sorted(ix):
        if last is None or d - last >= pd.Timedelta(gap):
            out.append(d); last = d
    return pd.DatetimeIndex(out).as_unit("ns")


k = t.binance.klines("BTCUSDT", "1d", "spot")
btc = k["close"]
qv = k["quote_volume"]
z = np.log(qv / qv.rolling(60).median().shift(1)).replace([np.inf, -np.inf], np.nan).fillna(0.0)
clock = np.exp(z.cumsum())
lo, hi = btc.index[0] + pd.Timedelta("260D"), btc.index[-1] - pd.Timedelta("30D")
sel = lambda m: (lambda ix: ix[(ix > lo) & (ix < hi)])(dedupe(cl.loc[m, "d"]))  # noqa: E731
ev_rl, ev_new = sel(rl), sel(newep)
kw = dict(expected_sign=1, n_placebo=5000, regime_close=btc, match=("regime",), trade=False)
variants = [
    {"name": "rl_vol_28d", "primary": True, "description": "volumen BTCUSDT spot [0,+28d] tras cambio de rate-limit/weight", "result": t.battery.event(clock, ev_rl, "0D", "28D", **kw)},
    {"name": "rl_vol_14d", "description": "[0,+14d]", "result": t.battery.event(clock, ev_rl, "0D", "14D", **kw)},
    {"name": "newep_vol_28d", "description": "eventos 'Added/new endpoint' [0,+28d]", "result": t.battery.event(clock, ev_new, "0D", "28D", **kw)},
    {"name": "rl_btc_ret_14d", "description": "retorno BTC [0,+14d] tras rate-limit", "result": t.battery.event(btc, ev_rl, "0D", "14D", **kw)},
]
t.finalize(ID, TITLE, variants, [
    {"name": "binance-spot-api-docs CHANGELOG.md", "url": URL, "range": f"{cl['d'].min():%Y-%m-%d}..{cl['d'].max():%Y-%m-%d} ({len(cl)} secciones)"},
    t.src(t.SRC_BINANCE, btc)],
    notes=(f"{len(ev_rl)} eventos rate-limit/weight y {len(ev_new)} 'Added' tras deduplicar (racimos de 28d) y recortar a la muestra de precios. "
           "Exploratorio (N chico). Fecha de sección = fecha del cambio documentado; algunas entradas anuncian cambios futuros (no distingue)."),
    tester=SUPPORT)
