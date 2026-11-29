# Modo live del ejecutor (T-17)

Lleva los pesos objetivo de una estrategia a Binance Futures USDT-M con límites duros. Solo stdlib.
Cambiar una estrategia de paper a live = escribir su `configs/<nombre>.json`; la señal no se toca.

## Configuración (por estrategia)
| clave | qué es |
|---|---|
| `capital_usd` | capital asignado fijo (piloto: 500 en total). El equity se mide sobre esto, no sobre el wallet. Nunca se dimensiona por encima del capital. |
| `max_leverage` | nocional bruto <= capital × N (se escalan los pesos) y se fija en el exchange. Máx. 5. |
| `max_order_usd` | tamaño máximo por orden; las más grandes se parten. |
| `max_drawdown_pct` | C1. Corte si el drawdown pico a valle <= −X. Con `pilot_limits` sale solo de ahí. |
| `max_daily_loss_pct` | C2. Corte si la pérdida desde el inicio del día UTC <= −X. Con `pilot_limits` gana el más estricto. |
| `pilot_limits` | `{"file": "research/validation/pilot_limits.json", "id": "E6"}`. Carga `cut_drawdown`, `cut_daily_loss`, `sr_p_daily` y las reglas de CRITERIO v2.2 §7. Si la estrategia no está en `strategies`, la config no carga (no es elegible). |
| `shadow_csv` | CSV de la sombra `date,pnl_shadow,ops_shadow` (pnl como fracción del capital asignado) para C3b/C3c. |
| `sr_p_daily` | Sharpe diario planeado (min(WF, OOS) del backtest) para C4. |
| `symbols` | lista blanca. La estrategia no puede pedir otros; KILL y conciliación solo tocan estos. |
| `strategy` / `strategy_args` | `"modulo:funcion"` que recibe `(now_utc, **args)` y devuelve `{símbolo: peso}`. |
| `base_url`, `key_env`, `secret_env` | testnet `https://demo-fapi.binance.com` + `BINANCE_DEMO_API_*`. Mainnet solo con `allow_mainnet: true` **y** `OPENTRADING_LIVE_ARMED=<name>` en el entorno. |

Mainnet exige además `pilot_limits`, `shadow_csv` y `sr_p_daily`.

## Cortes (CRITERIO v2.2 §7.2)
| # | Dispara | Dónde se mira |
|---|---|---|
| C1 | drawdown pico a valle <= −`max_drawdown_pct` | cada tick, antes y después de operar |
| C2 | pérdida del día UTC <= −`max_daily_loss_pct` | cada tick |
| C3a | slippage medio > 4 bps en las últimas 20 órdenes | cada tick |
| C3b | \|PnL real − sombra\| > max(0,5 % capital, 25 % PnL sombra), con ≥ 20 ops de sombra | al cerrar cada día UTC |
| C3c | ops real vs sombra > 10 % en las últimas 4 semanas (≥ 20 ops de sombra) | al cerrar cada día UTC |
| C3d | 2 ciclos seguidos sin poder leer el exchange, o descuadre que sigue en el rebalanceo siguiente | cada tick / rebalanceo |
| C4 | z_fut <= −2,326 sobre los días de real | día 14 y después cada 7 días |
| C5 | pérdida del piloto entero <= `cut_pilot` | `python3 -m live.pilot --config live/configs/pilot.json tick` |
Tras C1–C5, `rearm` exige `--ref <aprobación o decisión de la persona>` (C1/C4 no se reintentan en el piloto).

Corte (cualquiera, o KILL) = cierra con `reduceOnly` todas las posiciones de la estrategia, escribe
`var/<name>/KILLED` y no vuelve a operar hasta `rearm` (decisión de la persona).

## Operar
```
set -a; . <archivo .env con las claves>; set +a
python3 -m live.executor --config live/configs/<n>.json tick               # cada 15 min: límites + funding
python3 -m live.executor --config live/configs/<n>.json tick --rebalance   # rebalanceo del día (+ conciliación)
python3 -m live.executor --config live/configs/<n>.json reconcile          # exit 2 si exchange != libro
python3 -m live.executor --config live/configs/<n>.json kill               # KILL: cierra todo ya
touch live/var/<n>/KILL                                                    # KILL sin claves: lo aplica el próximo tick
python3 -m live.executor --config live/configs/<n>.json rearm [--ref #a-N]  # volver a encender tras un corte
python3 -m live.pilot --config live/configs/pilot.json tick                 # C5, después de los tick de cada estrategia
```
Registro en `live/var/<n>/`: `live.log` (cada señal, orden, corte y conciliación), `daily/AAAA-MM-DD.json`
(eventos del día, PnL neto, comisiones, funding por símbolo, slippage vs mid y vs supuesto), `state.json`.

## Límites conocidos
- Una estrategia live por cuenta o con símbolos disjuntos (la cuenta es one-way: las posiciones por símbolo se suman).
- El libro propio usa el mid para marcar; el funding sale de `/fapi/v1/income` (FUNDING_FEE) de los símbolos propios.

## Tests
```
python3 -m unittest live.test_live live.test_pilot_cuts -v   # offline, exchange simulado
python3 -m live.e2e_testnet                # testnet real: abrir, rebalancear, corte por drawdown simulado, KILL
```
