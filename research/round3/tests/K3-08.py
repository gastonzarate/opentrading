"""K3-08 — Ratio de OI Micro/Estándar de CME BTC (retail vs institucional).

Diseño fijado ANTES de mirar resultados:
- Fuente: CFTC TFF futures-only (OI total por contrato): 133742 Micro Bitcoin (0.1 BTC) y 133741 Bitcoin (5 BTC). El OI
  diario de cmegroup.com no es accesible (403); el COT da el OI semanal (martes), publicado vie 15:30 ET (available_at
  del loader, con feriados/cierres). Frecuencia semanal vs 'diario' de la ficha: se declara.
- Ratio = OI micro / OI estándar (contratos). z-score de 52 reportes (mín. 26). Extremo retail (z alto) -> fade:
  expected_sign = −1 sobre el retorno forward. Horizontes 3D, 5D, 10D; primario 5D. decision=on_update.
- Variantes: (1) z52 del ratio [primaria]; (2) ratio en nivel; (3) cambio a 4 semanas del ratio.
- Control: retorno BTC 20d (que no sea solo proxy de tendencia) además de vol.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness import stats
from harness.data import cftc

ID, TITLE = "K3-08", "CME Micro vs Standard OI Ratio"
std, mic = cftc.tff("133741"), cftc.tff("133742")
stats.assert_causal_stamps(mic.index, mic["available_at"], "3D")
j = pd.DataFrame({"std": std["open_interest_all"], "mic": mic["open_interest_all"], "av": std["available_at"]}).dropna()
ratio = j["mic"] / j["std"]
z = (ratio - ratio.rolling(52, min_periods=26).mean()) / ratio.rolling(52, min_periods=26).std()


def at(s):
    s = s.copy(); s.index = j["av"].reindex(s.index).values; return s.dropna()


px, fr = t.btc("1d"), t.funding()
r20 = np.log(px).diff(20)
kw = dict(close=px, horizons=["3D", "5D", "10D"], primary="5D", expected_sign=-1, decision="on_update", controls={"btc_ret20": r20}, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 1, -1.0, np.where(s < -1, 1.0, 0.0))  # noqa: E731
variants = [
    {"name": "z52_ratio", "primary": True, "description": "z52 de OI micro/estándar; extremo retail -> fade", "result": t.battery.continuous(at(z), rule=rule, hold="5D", **kw)},
    {"name": "ratio_level", "description": "ratio en nivel", "result": t.battery.continuous(at(ratio), **kw)},
    {"name": "d4w_ratio", "description": "cambio 4 semanas del ratio", "result": t.battery.continuous(at(ratio.diff(4)), **kw)},
]
t.finalize(ID, TITLE, variants, [
    {"name": "CFTC TFF 133742 Micro Bitcoin + 133741 Bitcoin (OI semanal)", "url": "https://publicreporting.cftc.gov/resource/gpe5-46if.json?cftc_contract_market_code=133742",
     "range": f"{j.index[0]:%Y-%m-%d}..{j.index[-1]:%Y-%m-%d} ({len(j)} reportes)"},
    {"name": "CME Volume & OI (diario) — intentado", "url": "https://www.cmegroup.com/market-data/volume-open-interest.html", "range": "403/timeout"},
    t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr)],
    notes=f"OI semanal COT (no diario). n={len(j)} semanas desde may-2021 (lanzamiento de MBT).")
