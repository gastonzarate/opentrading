"""K3-07 — CFTC COT Leveraged-Funds Net Position (BTC CME), contrarian a 1-2 semanas.

Ficha: docs/research/round3/k3-calendario-crossasset.md §K3-07.
Diseño fijado ANTES de mirar resultados:
- Señal primaria: z-score (52 reportes, mín. 26) de neto leveraged funds / OI total (TFF
  futures-only, 133741). Mecanismo contrarian: extremo largo -> retorno forward negativo
  (expected_sign = -1). Horizonte primario 7D (frecuencia del dato); 14D secundario.
- Causalidad: valor conocido en `available_at` (vie 15:30 ET con feriados/cierres);
  decisión en la primera vela diaria posterior (sáb 00:00 UTC). decision="on_update".
- Controles: vol realizada 30d (protocolo) + funding Binance medio 7d (pedido por la ficha).
- P&L: z>+1 short, z<-1 long, flat en el medio; se rebalancea en cada reporte y cierra a los
  10 días si no llega uno nuevo (hold="10D"; tras la auditoría de R, solo afecta el P&L en cierres
  de gobierno: antes se mantenía la posición 6 semanas en 2018-19).
  Precio BTCUSDT spot 1d (desde 2017, cubre 2018-19); funding de BTCUSDT perp desde 2019-09.
- Variantes: (1) z52 primaria, (2) nivel neto/OI sin normalizar, (3) cambio semanal de neto/OI.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402

from harness import battery, stats, verdict  # noqa: E402
from harness.data import binance, cftc  # noqa: E402

ID, TITLE = "K3-07", "CFTC COT Leveraged-Funds Net Position (BTC CME)"

cot = cftc.tff("133741")
stats.assert_causal_stamps(cot.index, cot["available_at"], "3D")
net_oi = (cot["lev_money_positions_long"] - cot["lev_money_positions_short"]) / cot["open_interest_all"]
z52 = (net_oi - net_oi.rolling(52, min_periods=26).mean()) / net_oi.rolling(52, min_periods=26).std()
d_net = net_oi.diff()


def at_release(s):  # re-indexar por el momento de publicación
    s = s.copy()
    s.index = cot["available_at"].reindex(s.index).values
    return s.dropna()


px = binance.klines("BTCUSDT", "1d", "spot")["close"]
fr = binance.funding_rate("BTCUSDT", "um")
fund7 = fr.rolling(21).mean()  # 21 liquidaciones de 8 h = 7 días, conocido en cada fundingTime
rule = lambda s: np.where(s > 1, -1.0, np.where(s < -1, 1.0, 0.0))  # noqa: E731

common = dict(close=px, horizons=["7D", "14D"], primary="7D", expected_sign=-1, decision="on_update",
              vol_window=30, controls={"funding_7d": fund7}, n_perm=5000, funding=fr)
variants = [
    {"name": "z52_net_oi", "primary": True,
     "description": "z-score 52 sem del neto lev funds/OI; contrarian; regla |z|>1",
     "result": battery.continuous(at_release(z52), rule=rule, hold="10D", **common)},
    {"name": "level_net_oi", "description": "neto lev funds/OI sin normalizar (nivel)",
     "result": battery.continuous(at_release(net_oi), **common)},
    {"name": "delta_net_oi", "description": "cambio semanal del neto lev funds/OI (flujo)",
     "result": battery.continuous(at_release(d_net), **common)},
]

for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
lev_share = (cot["lev_money_positions_short"] / cot["open_interest_all"]).iloc[-1]
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="H",
    data_sources=[
        {"name": "CFTC TFF futures-only, BITCOIN - CME (133741)",
         "url": "https://publicreporting.cftc.gov/resource/gpe5-46if.json?cftc_contract_market_code=133741",
         "range": f"{cot.index[0]:%Y-%m-%d}..{cot.index[-1]:%Y-%m-%d} ({len(cot)} reportes)"},
        {"name": "Calendario de publicación COT + cierres de gobierno",
         "url": "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm",
         "range": "2018-2026"},
        {"name": "Binance spot BTCUSDT 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1d/",
         "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
        {"name": "Binance USDT-M fundingRate BTCUSDT",
         "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/BTCUSDT/",
         "range": f"{fr.index[0]:%Y-%m-%d}..{fr.index[-1]:%Y-%m-%d}"}],
    notes=("Señal fechada por publicación (vie 15:30 ET; feriados mié-vie -> lunes; overrides 2018-19 y 2025). "
           "Decisión en la vela diaria siguiente. P&L sobre spot con funding perp solo desde 2019-09. "
           f"Contexto: los leveraged funds en CME están estructuralmente netos cortos (basis trade vs ETFs; "
           f"short/OI último={lev_share:.2f}), por eso el nivel crudo mezcla carry y posicionamiento; el z52 "
           "lo normaliza por régimen. Controles: vol realizada 30d y funding Binance 7d (partial_all_controls)."))
print(doc["verdict"], doc["verdict_reasons"])
