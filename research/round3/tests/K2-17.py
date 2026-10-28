"""K2-17 — Snapshot de airdrop y 'farming unwind' (PROXY curado a mano, n=8).

Reabierta tras la decisión del TL: curar ~15 eventos a mano. Solo 8 tienen snapshot y anuncio verificables en fuentes públicas
(otros —dYdX, Pyth, Wormhole, Blur…— no pude verificar y no se incluyen). Cada evento: fecha del snapshot S, fecha de la
PRIMERA publicación oficial/prensa del airdrop A (nunca la fecha del snapshot) y el TVL de DefiLlama (protocolo o cadena).
Operable = A < S (se podía actuar antes del snapshot): NINGUNO lo es; los 8 anuncios llegan después del snapshot (retroactivos
o ya tomados), así que lo único operable es entrar desde A.

Eventos (S, A, TVL, fuente):
 Uniswap  S 2020-09-01 A 2020-09-16  protocol uniswap-v2           gov.uniswap.org / Decrypt
 Optimism S 2022-03-25 A 2022-04-26  chain Optimism                coinmooner (S); A: anuncio 'Introducing the Optimism Collective' 2022-04-26 (https://optimism.io/blog/introducing-the-optimism-collective; Decrypt 2022-04-26 19:18 UTC; captura de Wayback de optimism.mirror.xyz 2022-04-26 17:16 UTC)
 Arbitrum S 2023-02-06 A 2023-03-16  chain Arbitrum                 docs.arbitrum.foundation / Arbitrum Foundation
 Starknet S 2023-11-15 A 2023-12-01  chain Starknet                 The Block (2023-12-01, confirmación de la Fundación)
 Jupiter  S 2023-11-02 A 2023-11-16  protocol jupiter-perpetual-exchange  Jupiter 'Grow the Pie' #1 (2023-11-16); decrypt.co
 EigenLayer S 2024-03-15 A 2024-05-10 protocol eigenlayer           Eigen Foundation blog (2024-05-10)
 zkSync   S 2024-03-24 A 2024-06-11  chain zkSync Era               Coinspeaker / zkSync (2024-06-11)
 LayerZero S 2024-05-01 A 2024-05-01 protocol stargate (TVL de puente; LayerZero no tiene TVL)  cryptobriefing / LayerZero Labs X (anuncio de snapshot ya tomado)

Diseño fijado ANTES de mirar resultados:
- Métrica: CAR del TVL EXCESO respecto del TVL total de DeFi (ln TVL_i − ln TVL_total), pooled_event con series de TVL.
  expected_sign = −1 (desarme).
- Primaria (enunciado de la ficha, NO operable): [S, S+14d]. Variantes: (2) operable: [A, A+14d]; (3) acumulación previa
  [S−14d, S] (+1, ex post); (4) [S, S+30d].
- Sin token transable previo al anuncio salvo UNI (par desde 2020-09-17): no se testea precio. N muy chico: descriptivo.
- Sesgo de selección: airdrops famosos (los que recuerdo/verifico), sin muestra aleatoria.
"""
import _t3 as t
import pandas as pd
from harness.data import defillama

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-17", "Airdrop Snapshot-Date Farming Unwind (PROXY curado a mano, n=8)"
EV = [  # (clave, snapshot S, anuncio A, serie)
    ("UNI", "2020-09-01", "2020-09-16", ("protocol", "uniswap-v2")),
    ("OP", "2022-03-25", "2022-04-26", ("chain", "Optimism")),
    ("ARB", "2023-02-06", "2023-03-16", ("chain", "Arbitrum")),
    ("STRK", "2023-11-15", "2023-12-01", ("chain", "Starknet")),
    ("JUP", "2023-11-02", "2023-11-16", ("protocol", "jupiter-perpetual-exchange")),
    ("EIGEN", "2024-03-15", "2024-05-10", ("protocol", "eigenlayer")),
    ("ZK", "2024-03-24", "2024-06-11", ("chain", "zkSync Era")),
    ("ZRO", "2024-05-01", "2024-05-01", ("protocol", "stargate")),
]
total = defillama.chain(None)
px = {}
for k, s, a, (kind, name) in EV:
    px[k] = defillama.protocol(name) if kind == "protocol" else defillama.chain(name)
ts = lambda x: pd.Timestamp(x, tz="UTC").as_unit("ns")  # noqa: E731
mk = lambda col, off=0: pd.DataFrame([{"key": k, "avail": ts(s if col == "S" else a) + pd.Timedelta(days=off)} for k, s, a, _ in EV])  # noqa: E731
ev_S, ev_A = mk("S"), mk("A")
variants = [
    {"name": "S_to_S14", "primary": True, "description": "TVL exceso [S,S+14d] (ficha, NO operable)", "result": t.pooled_event(ev_S, px, total, 14, -1, seed=1, min_events=5)},
    {"name": "A_to_A14", "description": "TVL exceso [A,A+14d] (única ventana operable)", "result": t.pooled_event(ev_A, px, total, 14, -1, seed=2, min_events=5)},
    {"name": "pre_S14_S", "description": "acumulación [S−14d,S] (+1, ex post)", "result": t.pooled_event(ev_S, px, total, 14, 1, seed=3, start_days=-14, min_events=5)},
    {"name": "S_to_S30", "description": "TVL exceso [S,S+30d]", "result": t.pooled_event(ev_S, px, total, 30, -1, seed=4, min_events=5)},
]
oper = [k for k, s, a, _ in EV if a < s]
t.finalize(ID, TITLE, variants, [
    {"name": "DefiLlama TVL API (protocolos/cadenas y total)", "url": "https://api.llama.fi/v2/historicalChainTvl", "range": "2020..2026"},
    {"name": "Optimism Collective: anuncio original del airdrop (blog y captura de Wayback)", "url": "https://optimism.io/blog/introducing-the-optimism-collective", "range": "2022-04-26"},
    {"name": "Fechas de snapshot y anuncio curadas a mano (ver docstring: gov.uniswap.org, docs.arbitrum.foundation, The Block, Eigen Foundation, Coinspeaker, cryptobriefing, Decrypt)", "url": "https://docs.arbitrum.foundation/airdrop-eligibility-distribution", "range": "8 eventos 2020-2024"}],
    notes=(f"PROXY curado a mano (n=8). Operables (A<S): {oper or 'ninguno'}: los 8 anuncios son posteriores al snapshot. La fecha de A de Optimism queda verificada con Decrypt (2022-04-26) y una captura de Wayback de optimism.mirror.xyz del 2022-04-26 17:16 UTC. "
           "Las ventanas se miden sobre TVL (mecanismo), no sobre un activo transable; sin token previo al anuncio salvo UNI. Sesgo de selección: airdrops famosos. Potencia muy baja; se baja el mínimo de eventos a 5 (declarado). Eventos usables: 6 de 8; JUP y ZRO se pierden por falta de historia de TVL previa (jupiter-perpetual-exchange desde 2024-01, stargate desde 2025-08 en DefiLlama). Hallazgo descriptivo: el TVL exceso SUBE tras el snapshot (+10 % a 14d, signo opuesto al desarme) y la acumulación previa [S−14d,S] es +19 % (p=0.02, ex post, no operable)."),
    tester=SUPPORT)
