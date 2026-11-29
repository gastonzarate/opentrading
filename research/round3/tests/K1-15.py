"""K1-15 — Hyperliquid: concentración del OI por wallet (crowding), PROXY top-N (sin universo completo de wallets).

Ficha: docs/research/round3/k1-derivados.md §K1-15. El universo completo de posiciones por wallet no es público histórico; se reconstruyen
las posiciones de N wallets del leaderboard con userFillsByTime (método §4g L7; ver harness/data/hl_wallets.py).
Limitaciones declaradas: (1) panel de N wallets elegidas por estado ACTUAL (accountValue y volumen mensual): sesgo de supervivencia;
(2) la API solo da las ~10k fills más recientes por wallet: ventana corta (la del panel fijo común); (3) posiciones sin movimiento no se ven.
Diseño fijado ANTES de mirar resultados:
- Panel fijo: wallets cubiertas desde Tstart (>=100 wallets; una corrida interina con 40 wallets dio el mismo resultado cualitativo y se amplió el panel para más poder). Por hora y por coin (BTC): top-5 share del OI long menos top-5 share del OI short
  (nocional USD con el precio de Binance perp 1h). z causal 14d (336 h). Lado concentrado = crowded => retorno fwd en su contra:
  señal alta (long más concentrado) => retorno fwd NEGATIVO (expected_sign=-1).
- Primaria: BTC, horizontes 4h/1D/2D (primaria 1D), IC parcial controlando rv y OI total del panel. Regla: short si z>1, long si z<-1, hold 1D.
- Variantes: HHI_L-HHI_S; ETH top-5.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _hl_proxy import concentration, load_panel  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance  # noqa: E402
from harness.data import hl_wallets as hw  # noqa: E402

ID, TITLE = "K1-15", "Hyperliquid: concentración del OI por wallet [PROXY top-N, sin universo completo de wallets]"
rule = lambda s: np.where(s > 1, -1, np.where(s < -1, 1, 0))  # noqa: E731
W = 336


def run(coin, col, primary=False):
    px = binance.klines(coin + "USDT", "1h", "um", start="2025-06-01")["close"]
    pos, used, tstart = load_panel(coin, px)
    c = concentration(pos, px)
    raw = c[f"{col}_L"] - c[f"{col}_S"]
    z = ((raw - raw.rolling(W).mean()) / raw.rolling(W).std()).dropna()
    oi = np.log(c["gross"].replace(0, np.nan)).ffill()
    v = {"name": f"{coin}_{col}", "description": f"{coin} {col}_L-{col}_S z14d",
         "result": battery.continuous(z, px, horizons=["4h", "1D", "2D"], primary="1D", expected_sign=-1,
                                      controls={"panel_oi": oi}, rule=rule, hold="1D", n_perm=2000, vol_window=168)}
    if primary:
        v["primary"] = True
    return v, used, tstart, px, c


v1, used, tstart, px, c = run("BTC", "top5", True)
variants = [v1, run("BTC", "hhi")[0], run("ETH", "top5")[0]]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        hw.snapshot_source(),  # fecha del snapshot del leaderboard (OT_DATA_END o snapshot_date)
        {"name": "Hyperliquid info API userFillsByTime", "url": "https://api.hyperliquid.xyz/info",
         "range": f"{len(used)} wallets, panel desde {tstart:%Y-%m-%d %H:%M} hasta {px.index[-1]:%Y-%m-%d}"},
        {"name": "Binance USDT-M klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/klines/", "range": "2025-06.."}],
    notes=(f"PROXY top-N (sin universo completo de wallets): {len(used)} wallets elegidas por estado actual, ventana ~{(px.index[-1]-tstart).days} días. "
           "Versión top-N de la ficha; el HHI sobre todo el OI no es observable. Sesgo de supervivencia y posiciones dormidas sin ver. "
           "Un null no refuta la hipótesis con universo completo."))
print(doc["verdict"], doc["verdict_reasons"])
