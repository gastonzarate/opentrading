"""K3-01 — Deribit Max-Pain Pin Drift (deriva hacia el max-pain antes del expiry), con OI REAL por strike.

Ficha: docs/research/round3/k3-calendario-crossasset.md §K3-01.
Datos: snapshots de la cadena completa de Deribit (OI por strike, 00:02 UTC) de los dumps GRATIS de Tardis, SOLO el día 1 de
cada mes (única historia de OI por strike disponible gratis). Eso limita la prueba a ~80 eventos (2020-04 -> hoy; antes no
había expiries en las 48 h siguientes): el expiry más cercano que ve cada snapshot es el diario/semanal, no el mensual de la
ficha. Ver K1-09 para el proxy sobre mensuales/trimestrales con OI estimado de trades.
Diseño fijado ANTES de mirar resultados:
- Evento = snapshot del día 1 (publicado 00:02 UTC). Se elige, de los vencimientos en (0,48 h], el de MAYOR OI total y se calcula su
  max-pain con el OI de ese vencimiento. Señal = (maxpain - spot)/spot (spot = cierre Binance spot 5m a las 00:00).
- Primaria: IC (Spearman) señal vs retorno fwd 1D del spot desde la primera barra 5m posterior al snapshot; expected_sign=+1
  (el precio deriva hacia el max-pain). Regla: sign(señal) si |señal|>0.5 %, hold 1D. Horizontes 8h/1D/2D.
- Variantes: horizonte 8h como primaria; señal restringida al vencimiento más cercano (sin elegir por OI).
- Con n~80 el poder es bajo; un null no refuta el mecanismo para mensuales (ver K1-09).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _t2opt import max_pain  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, tardis_deribit as td  # noqa: E402

ID, TITLE = "K3-01", "Deribit Max-Pain Pin Drift (OI real, snapshots mensuales Tardis)"
px = binance.klines("BTCUSDT", "5m", "spot", start="2020-03-01")["close"]
snaps = td.all_snapshots("2019-04-01")


def build(pick):
    out = {}
    for d, s in snaps.items():
        b = s[s.symbol.str.startswith("BTC-")]
        if b.empty:
            continue
        at = b["snapshot_at"].iloc[0]
        h = (b["expiration"] - at).dt.total_seconds() / 3600
        w = b[(h > 0) & (h <= 48)]
        if w.empty:
            continue
        g = w.groupby("expiration")["open_interest"].sum()
        exp = g.idxmax() if pick == "max_oi" else g.index.min()
        e = w[w.expiration == exp]
        oi = pd.DataFrame({"strike": e["strike_price"].to_numpy(), "cp": np.where(e["type"] == "call", "C", "P"),
                           "oi": e["open_interest"].fillna(0).to_numpy()})
        if oi["oi"].sum() <= 0:
            continue
        # spot = último cierre 5m con fin <= 00:00 del día
        d0 = pd.Timestamp(d)
        d0 = d0.tz_localize("UTC") if d0.tzinfo is None else d0
        sp = px[px.index <= d0]
        if sp.empty:
            continue
        spot = float(sp.iloc[-1])
        out[at] = (max_pain(oi) - spot) / spot
    return pd.Series(out).sort_index()


sig_max, sig_near = build("max_oi"), build("nearest")
rule = lambda s: np.where(s.abs() > 0.005, np.sign(s), 0)  # noqa: E731
common = dict(expected_sign=1, decision="on_update", n_perm=2000, vol_window=288)
variants = [
    {"name": "maxoi_1D", "primary": True, "description": "expiry de mayor OI en (0,48h]; IC vs ret fwd 1D",
     "result": battery.continuous(sig_max, px, horizons=["8h", "1D", "2D"], primary="1D", rule=rule, hold="1D", **common)},
    {"name": "maxoi_8h", "description": "mismo, horizonte principal 8h",
     "result": battery.continuous(sig_max, px, horizons=["8h", "1D", "2D"], primary="8h", rule=rule, hold="8h", **common)},
    {"name": "nearest_1D", "description": "expiry más cercano (sin elegir por OI), 1D",
     "result": battery.continuous(sig_near, px, horizons=["8h", "1D", "2D"], primary="1D", rule=rule, hold="1D", **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Tardis.dev dumps gratuitos Deribit options_chain (día 1 de cada mes, OI por strike)",
         "url": "https://datasets.tardis.dev/v1/deribit/options_chain/2024/03/01/OPTIONS.csv.gz",
         "range": f"{sig_max.index[0]:%Y-%m-%d}..{sig_max.index[-1]:%Y-%m-%d}, {len(sig_max)} snapshots con expiry en <=48h"},
        {"name": "Binance spot klines 5m", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/5m/",
         "range": f"{px.index[0]:%Y-%m-%d}.."}],
    notes=("OI real pero solo 1 foto/mes: el vencimiento visible es diario/semanal (OI de decenas a pocos miles de BTC), no el mensual "
           "de la ficha. n~80 => poco poder. Complementa K1-09 (proxy sobre mensuales)."))
print(doc["verdict"], doc["verdict_reasons"])
