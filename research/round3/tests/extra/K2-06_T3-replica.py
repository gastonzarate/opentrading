"""K2-06 — Governance Proposal "Pass-to-Execute" Window (timelock).

Ficha: docs/research/round3/k2-timing-metadata.md §K2-06.
Diseño fijado ANTES de mirar resultados:
- Eventos: ProposalQueued(id, eta) de los Governor on-chain de COMP (Alpha+Bravo), UNI (Alpha+Bravo), ENS y GTC.
  t = blockTimestamp de la cola (voto aprobado y timelock corriendo; el delay es siempre 48 h => eta = t+48h).
  Fuente: eth_getLogs (RPC público de Tenderly; BigQuery crypto_ethereum.logs costaría ~3 TB, descartado).
  Causalidad: se usa el momento de la cola, no el fin del voto, aunque éste sea algo anterior (conservador).
- Retorno anormal = log(token/USDT) - log(BTC/USDT), 1h spot Binance. Signo esperado +1 (el mercado reacciona
  a la ejecución, no a la aprobación), entrada en el primer cierre 1h posterior (1h).
- Primaria: [1h, 47h] (antes de la ejecución). Variantes: [1h,25h], [25h,47h], [47h,95h] (post-ejecución).
- No se separa económica/cosmética (requiere clasificar texto de ~500 propuestas); no se testea contra propuestas
  rechazadas (no hay cola). Limitación declarada.
"""
<<<<<<<< HEAD:research/round3/tests/K2-06.py
import pathlib
import sys
========
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
import _t3 as t
import numpy as np
import pandas as pd
from harness.data import binance, evm_logs as ev
>>>>>>>> d23ec35:research/round3/tests/extra/K2-06_T3-replica.py

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from harness import verdict  # noqa: E402
from t5 import panel, sources  # noqa: E402

ID, TITLE = "K2-06", "Governance Pass-to-Execute (timelock) window"
ev = sources.governance_queued()
SYM = {"COMP": "COMPUSDT", "UNI": "UNIUSDT", "ENS": "ENSUSDT", "GTC": "GTCUSDT"}
tasks = [(s, "1h", "spot", None, None) for s in SYM.values()] + [("BTCUSDT", "1h", "spot", None, None)]
got, err = sources.prefetch_klines(tasks)
btc = got.pop(("BTCUSDT", "spot"))
prices = {tok: got[(s, "spot")] for tok, s in SYM.items() if (s, "spot") in got}
ev = ev[ev["token"].isin(prices)].copy()
# un solo evento por (token, t) y descartar los previos al primer dato del token
ev = ev.drop_duplicates(["token", "t"])
print("eventos:", len(ev), ev.groupby("token").size().to_dict(), "errores:", err)

kw = dict(benchmark=btc, expected_sign=1, n_placebo=5000)
variants = [
    {"name": "queued_1h_47h", "primary": True, "description": "[1h,47h] voto aprobado -> antes de ejecutar",
     "result": panel.panel_event(prices, ev, "1h", "47h", **kw)},
    {"name": "queued_1h_25h", "description": "[1h,25h]", "result": panel.panel_event(prices, ev, "1h", "25h", **kw)},
    {"name": "queued_25h_47h", "description": "[25h,47h]", "result": panel.panel_event(prices, ev, "25h", "47h", **kw)},
    {"name": "post_47h_95h", "description": "[47h,95h] tras ejecutar", "result": panel.panel_event(prices, ev, "47h", "95h", **kw)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[
        {"name": "ProposalQueued logs (Compound/Uniswap/ENS/Gitcoin Governor) vía eth_getLogs", "url": sources.TENDERLY,
         "range": f"{ev['t'].min():%Y-%m-%d}..{ev['t'].max():%Y-%m-%d} ({len(ev)} propuestas)"},
        {"name": "Binance spot 1h {COMP,UNI,ENS,GTC}USDT + BTCUSDT", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/",
         "range": "2020-..hoy"}],
    notes=("Delay del timelock constante (48 h) en los 4 DAOs => ventana comparable. Eventos densos en COMP (322). "
           "Aave, Maker y Lido omitidos (sin Governor con la misma firma de evento)."))
print(doc["verdict"], doc["verdict_reasons"])
