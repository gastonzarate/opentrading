"""K1-08 — Gamma de dealers (GEX) -> compresión/expansión de rango, con OI y gamma REALES de la cadena Deribit.

Ficha: docs/research/round3/k1-derivados.md §K1-08.
Datos: snapshots de la cadena completa de Deribit (OI, gamma por instrumento, 00:02 UTC) de los dumps GRATIS de Tardis,
SOLO el día 1 de cada mes => ~90 observaciones no solapadas (2019-04 -> hoy). Serie diaria no disponible gratis.
Diseño fijado ANTES de mirar resultados:
- GEX_dealer (convención de la ficha: dealers short calls / long puts) = sum_i gamma_i*OI_i*(+1 puts, -1 calls) sobre vencimientos
  con 1-45 d; normalizado por sum_i gamma_i*OI_i (adimensional en [-1,1]).
- Hipótesis: GEX positivo => compresión => MENOR movimiento absoluto fwd (expected_sign=-1). Objetivo = |ret| fwd del spot (abs_proxy 1h),
  horizontes 1D/3D/7D (primaria 3D). IC parcial controlando rv.
- Variantes: convención inversa (dealers long calls / short puts, estilo SpotGamma); vencimientos <=7 d; GEX vs retorno firmado
  (sin P&L). n_variants=4.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _t2util import abs_proxy  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, tardis_deribit as td  # noqa: E402

ID, TITLE = "K1-08", "GEX de dealers (gamma real de Deribit) -> compresión/expansión"
px = binance.klines("BTCUSDT", "1h", "spot", start="2019-03-01")["close"]
snaps = td.all_snapshots("2019-04-01")


def gex(max_dte, sign_put):
    out = {}
    for d, s in snaps.items():
        b = s[s.symbol.str.startswith("BTC-")]
        if b.empty:
            continue
        at = b["snapshot_at"].iloc[0]
        dte = (b["expiration"] - at).dt.total_seconds() / 86400
        w = b[(dte >= 1) & (dte <= max_dte) & b["gamma"].notna() & b["open_interest"].notna()]
        if len(w) < 10:
            continue
        gw = (w["gamma"] * w["open_interest"]).to_numpy()
        sgn = np.where(w["type"] == "put", sign_put, -sign_put)
        out[at] = float((gw * sgn).sum() / gw.sum())
    return pd.Series(out).sort_index()


ap = abs_proxy(px)
common = dict(horizons=["1D", "3D", "7D"], primary="3D", decision="on_update", n_perm=2000, vol_window=168)
g_main = gex(45, +1)
variants = [
    {"name": "ficha_45d", "primary": True, "description": "dealers short calls/long puts, 1-45d; vs |ret| fwd (expected -1)",
     "result": battery.continuous(g_main, ap, expected_sign=-1, **common)},
    {"name": "inversa_45d", "description": "convención inversa (SpotGamma), 1-45d",
     "result": battery.continuous(gex(45, -1), ap, expected_sign=-1, **common)},
    {"name": "ficha_7d", "description": "convención ficha, vencimientos 1-7d",
     "result": battery.continuous(gex(7, +1), ap, expected_sign=-1, **common)},
    {"name": "ficha_ret", "description": "convención ficha vs retorno firmado (+1: gamma positiva favorece subida?)",
     "result": battery.continuous(g_main, px, expected_sign=1, **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Tardis.dev dumps gratuitos Deribit options_chain (día 1 de cada mes: OI, gamma)",
         "url": "https://datasets.tardis.dev/v1/deribit/options_chain/2024/03/01/OPTIONS.csv.gz",
         "range": f"{g_main.index[0]:%Y-%m-%d}..{g_main.index[-1]:%Y-%m-%d}, {len(g_main)} snapshots"},
        {"name": "Binance spot klines 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1h/",
         "range": f"{px.index[0]:%Y-%m-%d}.."}],
    notes=("Una foto por mes (n~90): poder bajo; el signo del GEX depende de la convención de posicionamiento de dealers (no observable), "
           "por eso se prueban ambas. El IC solapado es irrelevante aquí: las observaciones mensuales no se solapan a 1-7 d."))
print(doc["verdict"], doc["verdict_reasons"])
