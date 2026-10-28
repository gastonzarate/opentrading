"""K2-13 — Slashing / estrés de operadores de validadores de Ethereum como señal de riesgo de staking.

Datos (DESBLOQUEADOS sin la key de beaconcha.in, que exige cuenta): nodo beacon público (publicnode) -> estado `head` con
TODOS los validadores slasheados (594 desde 2020-12) y su withdrawal_credentials (harness/data/beacon.py). Tiempo del slashing
= génesis + (withdrawable_epoch − 8192)×384 s. beaconcha.in y rated.network devuelven 401 (key obligatoria).

Diseño fijado ANTES de mirar resultados:
- Evento = racimo de slashings de UNA misma credencial de retiro (operador) en ventana encadenada <24 h con ≥10 validadores
  ('operador grande con problemas'); available_at = hora del slashing n.º 10 del racimo (observable on-chain al instante).
- Activo: ETH relativo a BTC (ETHUSDT/BTCUSDT). La ficha pide short del LST afectado vs ETH; no hay LST con par spot en Binance,
  así que se mide el riesgo de staking en ETH/BTC. expected_sign = −1, ventana [0,+3d] (7d como variante). Costo 2 patas.
- Variantes (comparaciones múltiples = 4): umbral ≥10 [primaria], umbral ≥5, umbral ≥3, y primaria a 7d.
- Limitación: N pequeño (10 racimos ≥10); el evento de Lido (credencial del vault 0xb9d7…) ocurre solo 2 veces, sin test propio.
"""
import _t3 as t
import pandas as pd
from harness.data import beacon, binance

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-13", "Validator/Operator Public Downtime Signal (slashing de operadores, ETH/BTC)"
sl = beacon.slashings()
bench = t.btc("1d")
px = {"ETH": binance.klines("ETHUSDT", "1d", "spot")["close"]}
ev = lambda k: beacon.clusters(sl, k).rename(columns={"avail": "avail"}).assign(key="ETH", sign=1)  # noqa: E731
e10, e5, e3 = ev(10), ev(5), ev(3)
variants = [
    {"name": "min10_3d", "primary": True, "description": "racimos ≥10 slashings/operador, ETH/BTC [0,+3d]", "result": t.pooled_event(e10, px, bench, 3, -1, seed=1)},
    {"name": "min5_3d", "description": "racimos ≥5", "result": t.pooled_event(e5, px, bench, 3, -1, seed=2)},
    {"name": "min3_3d", "description": "racimos ≥3", "result": t.pooled_event(e3, px, bench, 3, -1, seed=3)},
    {"name": "min10_7d", "description": "racimos ≥10, [0,+7d]", "result": t.pooled_event(e10, px, bench, 7, -1, seed=4)},
]
t.finalize(ID, TITLE, variants, [
    {"name": "Beacon API pública (publicnode), estado head: validadores slasheados", "url": "https://ethereum-beacon-api.publicnode.com/eth/v1/beacon/states/head/validators", "range": f"{sl['slashed_at'].min():%Y-%m-%d}..{sl['slashed_at'].max():%Y-%m-%d} ({len(sl)} slashings)"},
    {"name": "beaconcha.in API — intentado", "url": "https://beaconcha.in/api/v1/slashings", "range": "401 requiere key"},
    {"name": "rated.network API — intentado", "url": "https://api.rated.network/v0/eth/operators", "range": "401"},
    t.src(t.SRC_BINANCE, bench)],
    notes=(f"{len(e10)} racimos ≥10 ({len(e5)} ≥5, {len(e3)} ≥3) entre {sl['slashed_at'].min():%Y-%m} y {sl['slashed_at'].max():%Y-%m}. Activo ETH/BTC (no hay LST con par spot). "
           "Muestra pequeña: potencia limitada. Operadores sin identificar salvo el vault de Lido (0xb9d7…). Sesgo de supervivencia no aplica (un solo activo)."),
    tester=SUPPORT)
