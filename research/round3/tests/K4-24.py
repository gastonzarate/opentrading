"""K4-24 — Risk-Parameter-Change Front-Run (gobernanza Aave con timelock).

Ficha: docs/research/round3/k4-defi-lag.md §K4-24.
Diseño fijado ANTES de mirar retornos:
- Datos: propuestas ejecutadas de Aave Governance v2 (0xEC56...252c) y v3 (0x9AEE...2BC7) con título IPFS (gateway ipfs.filebase.io).
  Evento = ejecución (ProposalExecuted). 853 propuestas ejecutadas 2021-08..2026-10.
- Clasificación por regex sobre el título (harness/data/aave_gov_events.py, TIGHT): freeze/deprecate/offboard/sunset/phase-out/pause borrow/
  disable collateral/reduce LTV|LT|caps. 'Risk Parameter Updates' genéricos NO entran (dirección ambigua sin decodificar calldata).
  Activo: si el título nombra exactamente UN activo con par Binance spot (ETH-familia -> ETHUSDT; "Aave" se lee como protocolo, no token), ese; si no, ETH (colateral dominante).
- CAR = retorno log del activo MENOS BTC (hourly). Ventana primaria [-24h, +48h] alrededor de la ejecución: el timelock de v2/v3 (>= 1 día) hace
  pública la hora de ejecución con antelación; el ancla -24h es operable. SUPUESTO declarado: no se verificó evento a evento la hora de ProposalQueued.
- expected_sign=-1. Placebo: ventanas del mismo activo fuera de ±1 ventana de eventos, mismo régimen (BTC 200dMA), 3000 réplicas.
- Variantes (4): [-24h,+48h] todos los TIGHT [primaria]; [0,+72h] (estrictamente post-ejecución); solo con activo nombrado; control = propuestas que
  NO son de riesgo ni listados (ETH, [-24h,+48h]).
- SUB-POWERED: n declarado en el JSON.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _gov_common as G  # noqa: E402
from harness import multi_event, verdict  # noqa: E402

ID, TITLE = "K4-24", "Risk-Parameter-Change Front-Run (Aave gov)"
d = G.aave_gov_events.classified()
ev_all = G.events_from("tight", d, default="ETHUSDT")
named = [(t, s) for (t, s) in ev_all if d.loc[d.executed_ts == t, "sym"].notna().any()]
ctrl_mask = ~(d["tight"] | d["onboard"] | d["risk_mixed"])
d["ctrl"] = ctrl_mask
ev_ctrl = [(pd_t, "ETHUSDT") for pd_t in d[d.ctrl]["executed_ts"]]
syms = {s for _, s in ev_all} | {"ETHUSDT"}
px = G.load_prices(syms)
btc = G.binance.klines("BTCUSDT", "1h", "spot")["close"]
args = dict(prices=px, btc=btc, expected_sign=-1, n_placebo=3000)
variants = [
    {"name": "tight_m24_p48", "primary": True, "description": f"TIGHT todos (n={len(ev_all)}), CAR [-24h,+48h]",
     "result": multi_event.multi_asset_event(events=ev_all, hours=72, start_hours=-24, **args)},
    {"name": "tight_post72", "description": "TIGHT, [0,+72h] post-ejecución", "result": multi_event.multi_asset_event(events=ev_all, hours=72, start_hours=0, **args)},
    {"name": "tight_named", "description": f"TIGHT con activo nombrado (n={len(named)}), [-24h,+48h]",
     "result": multi_event.multi_asset_event(events=named, hours=72, start_hours=-24, **args)},
    {"name": "control_nonrisk", "description": f"control: propuestas no-riesgo (n={len(ev_ctrl)}), ETH, [-24h,+48h]",
     "result": multi_event.multi_asset_event(events=ev_ctrl, hours=72, start_hours=-24, **args)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Aave Governance v2/v3 ProposalCreated/Executed (eth_getLogs RPC público) + títulos IPFS", "url": "https://github.com/bgd-labs/aave-governance-v3",
     "range": f"{d.executed_ts.min():%Y-%m-%d}..{d.executed_ts.max():%Y-%m-%d} (853 propuestas ejecutadas; {len(ev_all)} TIGHT)"},
    {"name": "IPFS gateway ipfs.filebase.io (ipfs.io/dweb.link/w3s: 429/522 service worker)", "url": "https://ipfs.filebase.io/ipfs/", "range": "títulos"},
    {"name": "Binance spot 1h (activo y BTC)", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2021..2026"}],
    notes="P&L con cost_rt=0.16 % (activo vs BTC, dos patas). No se decodificó el calldata de los payloads (solo título): 'Risk Parameter Updates' genéricos quedan fuera. Muchos TIGHT son congelamientos de activos pequeños/mercados v2 sin impacto sobre ETH. SUB-POWERED. AVISO sobre el control: con 630 eventos no-riesgo (ETH-BTC) el CAR es -0.52 % (p=0.004), es decir ETH rinde peor que BTC alrededor de CUALQUIER ejecución; con tantos eventos las ventanas placebo disponibles (fuera de +-1 ventana de eventos) son pocas y no representativas, así que ese control no es un null limpio y no valida ni invalida el resultado TIGHT.")
print(doc["verdict"], doc["verdict_reasons"])
