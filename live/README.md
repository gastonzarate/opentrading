# Modo live del ejecutor (T-17)

Lleva los pesos objetivo de una estrategia a Binance Futures USDT-M con límites duros. Solo stdlib.
Cambiar una estrategia de paper a live = escribir su `configs/<nombre>.json`; la señal no se toca.

## Configuración (por estrategia)
| clave | qué es |
|---|---|
| `capital_usd` | capital asignado fijo (piloto: 500 en total). El equity se mide sobre esto, no sobre el wallet. Nunca se dimensiona por encima del capital. |
| `max_leverage` | nocional bruto <= capital × N (se escalan los pesos) y se fija en el exchange. Máx. 5. |
| `max_order_usd` | tamaño máximo por orden; las más grandes se parten. |
| `max_drawdown_pct` | **obligatorio.** Corte si equity/capital − 1 <= −X. Lo fija @validacion: 1,5× la peor racha del backtest. |
| `max_daily_loss_pct` | **obligatorio.** Corte si la pérdida desde el inicio del día UTC <= −X. |
| `symbols` | lista blanca. La estrategia no puede pedir otros; KILL y conciliación solo tocan estos. |
| `strategy` / `strategy_args` | `"modulo:funcion"` que recibe `(now_utc, **args)` y devuelve `{símbolo: peso}`. |
| `base_url`, `key_env`, `secret_env` | testnet `https://demo-fapi.binance.com` + `BINANCE_DEMO_API_*`. Mainnet solo con `allow_mainnet: true` **y** `OPENTRADING_LIVE_ARMED=<name>` en el entorno. |

Corte (drawdown, pérdida diaria o KILL) = cierra con `reduceOnly` todas las posiciones de la estrategia, escribe
`var/<name>/KILLED` y no vuelve a operar hasta `rearm` (decisión de la persona).

## Operar
```
set -a; . <archivo .env con las claves>; set +a
python3 -m live.executor --config live/configs/<n>.json tick               # cada 15 min: límites + funding
python3 -m live.executor --config live/configs/<n>.json tick --rebalance   # rebalanceo del día (+ conciliación)
python3 -m live.executor --config live/configs/<n>.json reconcile          # exit 2 si exchange != libro
python3 -m live.executor --config live/configs/<n>.json kill               # KILL: cierra todo ya
touch live/var/<n>/KILL                                                    # KILL sin claves: lo aplica el próximo tick
python3 -m live.executor --config live/configs/<n>.json rearm              # volver a encender tras un corte
```
Registro en `live/var/<n>/`: `live.log` (cada señal, orden, corte y conciliación), `daily/AAAA-MM-DD.json`
(eventos del día, PnL neto, comisiones, funding por símbolo, slippage vs mid y vs supuesto), `state.json`.

## Límites conocidos
- Una estrategia live por cuenta o con símbolos disjuntos (la cuenta es one-way: las posiciones por símbolo se suman).
- El libro propio usa el mid para marcar; el funding sale de `/fapi/v1/income` (FUNDING_FEE) de los símbolos propios.

## Tests
```
python3 -m unittest live.test_live -v      # offline, exchange simulado
python3 -m live.e2e_testnet                # testnet real: abrir, rebalancear, corte por drawdown simulado, KILL
```
