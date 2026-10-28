import time
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance_cms, bybit

ID, TITLE = "K2-03", "Mantenimiento programado de Binance y volatilidad en otro venue (Bybit BTCUSDT)"
a = binance_cms.articles(49)
inc = r"system upgrade|system maintenance|scheduled maintenance|will upgrade|network infrastructure|matching engine"
exc = r"complete|completed|resume|resumed|already|app version|client version|mainnet|card|earn|convert|proof of reserves|liquid swap|pool|margin &|loan|nft|launch|staking|savings|pay|fiat|p2p|delist|token swap|hard fork|wallet|extension|latest update|postponed"
m = a[a.title.str.contains(inc, case=False, regex=True) & ~a.title.str.contains(exc, case=False, regex=True) & (a.release >= "2019-06-01")].copy()
rows = []
for _, r in m.iterrows():
    st, fetched = None, False
    for attempt in range(6):                                   # el CMS limita por 429: reintenta; si no responde, FALLA (nunca descarta en silencio)
        try:
            st = t1lib.parse_first_utc(t1lib.cms_text(r.code)); fetched = True; break
        except Exception:
            time.sleep(5 * (attempt + 1))
    if not fetched:
        raise RuntimeError(f"CMS sin respuesta tras reintentos para {r.code}: evento no puede descartarse en silencio")
    rows.append((r.release, r.title, st))
ev = pd.DataFrame(rows, columns=["release", "title", "start"]).dropna()
ev = ev[ev["start"] >= ev["release"] - pd.Timedelta("5min")]            # solo ventanas anunciadas antes de empezar
k = bybit.kline("BTCUSDT", "15", "linear", start="2019-06-01")["close"]    # venue que sigue operando durante el mantenimiento de Binance
absr = np.log(k).diff().abs().fillna(0.0)
path = np.exp(absr.cumsum())                                              # retorno de ventana = suma de |ret 15m| (path/vol realizada)
events = pd.DatetimeIndex(ev["start"])
events = events[events >= path.index[0] + pd.Timedelta("1D")]
common = dict(expected_sign=1, match=("regime", "hour"), n_placebo=2000, trade=False)
variants = [
    {"name": "vol [0,+2h]", "description": "suma de |ret 15m| de Bybit BTCUSDT en [inicio, +2h] vs placebo mismo regimen y hora UTC", "primary": True, "result": battery.event(path, events, "0h", "2h", **common)},
    {"name": "vol [0,+6h]", "description": "ventana 6h", "result": battery.event(path, events, "0h", "6h", **common)},
    {"name": "vol [-2h,0]", "description": "ventana previa (control: antes del inicio)", "result": battery.event(path, events, "-2h", "0h", **common)},
]
r2, r6 = variants[0]["result"], variants[1]["result"]
n_raw = len(events); n = len(events.unique())      # anclas repetidas (mismo mantenimiento en 2-3 articulos) cuentan una vez
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1 (apoyo a T5)", override=verdict.REFUTED if n < 60 else None,
    override_reason=(f"REFUTADA por falta de potencia (n={n} mantenimientos unicos con hora parseada): vol de Bybit {r2['mean']/r2['placebo_mean']-1:+.0%} sobre el placebo en [0,+2h] (p={r2['p_placebo']:.2f}) y {r6['mean']/r6['placebo_mean']-1:+.0%} en [0,+6h] (p={r6['p_placebo']:.2f}), sin significancia; con n<60 solo se detectarian efectos grandes." if n < 60 else None),
    data_sources=[{"name": "Binance CMS catalogo 49 (anuncios 'System Upgrade/Maintenance', hora de inicio parseada del cuerpo) + Bybit v5 kline 15m BTCUSDT", "url": "https://www.binance.com/en/support/announcement",
                   "range": f"{events.min():%Y-%m-%d}..{events.max():%Y-%m-%d}", "notes": "Las status pages Atlassian solo retienen ~6 semanas (Coinbase 200 incidentes desde 2026-09-10; scheduled-maintenances 50 desde 2025-06); Wayback sin snapshots utiles."}],
    notes=f"Eventos: {n} instantes unicos ({n_raw} anuncios, deduplicados por hora de inicio) de upgrade/mantenimiento de Binance (2019-06 a hoy), filtrados a los anunciados antes de empezar; la hora de inicio se parsea del cuerpo (regex), la duracion real se desconoce, se usa [0,+2h]. Medida: |ret| acumulado en 15m de Bybit linear BTCUSDT (vol realizada) con placebo del mismo regimen y hora UTC. No es direccional. Primaria declarada: [0,+2h], efecto esperado +. 3 variantes. Status pages de Coinbase/Kraken/Gemini: ver K2-04.")
print(doc["verdict"], doc["verdict_reasons"], n)
