"""K4-25 — Collateral-Onboarding Demand Pull (listados de colateral en Aave).

Ficha: docs/research/round3/k4-defi-lag.md §K4-25.
Diseño fijado ANTES de mirar retornos:
- Datos: igual que K4-24 (Aave Governance v2/v3 ejecutadas + títulos IPFS). Evento = ejecución de propuesta cuyo título cumple ONBOARD
  (onboard/asset listing/add X to|as/enable X as collateral/new asset), excluye stables y PT-tokens. Activo: el único token con par Binance spot
  nombrado en el título (LSTs/LRTs ETH-familia -> ETHUSDT; "Aave" = protocolo; BTC-familia sin par distinto de BTC -> sin evento).
- CAR = retorno log del activo MENOS BTC (1h). Ventana primaria [0, +168h] (1-7 días de la ficha), expected_sign=+1.
  Placebo: ventanas del mismo activo, mismo régimen BTC 200dMA (sustituto de 'activos comparables no onboardados': ficha), 3000 réplicas.
- Variantes (3): [0,+168h] [primaria]; [0,+72h]; solo tokens no-ETH (sin LST/LRT).
- Ruido declarado: muchos eventos son re-listados del mismo LST/LRT en otra cadena/instancia (ETH-familia) y no una incorporación nueva. SUB-POWERED.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _gov_common as G  # noqa: E402
from harness import multi_event, verdict  # noqa: E402

ID, TITLE = "K4-25", "Collateral-Onboarding Demand Pull (Aave)"
d = G.aave_gov_events.classified()
ev = G.events_from("onboard", d)
ev_non_eth = [(t, s) for t, s in ev if s != "ETHUSDT"]
px = G.load_prices({s for _, s in ev})
btc = G.binance.klines("BTCUSDT", "1h", "spot")["close"]
args = dict(prices=px, btc=btc, expected_sign=1, n_placebo=3000)
variants = [
    {"name": "onboard_0_168h", "primary": True, "description": f"onboarding (n={len(ev)}), CAR [0,+168h]", "result": multi_event.multi_asset_event(events=ev, hours=168, **args)},
    {"name": "onboard_0_72h", "description": "[0,+72h]", "result": multi_event.multi_asset_event(events=ev, hours=72, **args)},
    {"name": "onboard_nonETH_168h", "description": f"solo tokens no-ETH (n={len(ev_non_eth)}) [0,+168h]", "result": multi_event.multi_asset_event(events=ev_non_eth, hours=168, **args)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Aave Governance v2/v3 ProposalExecuted (eth_getLogs RPC público) + títulos IPFS", "url": "https://github.com/bgd-labs/aave-governance-v3",
     "range": f"{d.executed_ts.min():%Y-%m-%d}..{d.executed_ts.max():%Y-%m-%d} ({len(ev)} onboardings con activo identificado)"},
    {"name": "IPFS gateway ipfs.filebase.io", "url": "https://ipfs.filebase.io/ipfs/", "range": "títulos"},
    {"name": "Binance spot 1h (activo y BTC)", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2021..2026"}],
    notes="P&L con cost_rt=0.16 % (activo vs BTC, dos patas). Identificación de activo por título (regex). Los listados llegan a Aave tras votaciones y foros públicos semanas antes: el 'evento' de ejecución llega con la información ya descontada.")
print(doc["verdict"], doc["verdict_reasons"])
