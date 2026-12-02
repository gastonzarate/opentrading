# Ronda 7 (T-20) · carry líquido y datos de derivados para régimen bajista — pre-registro

Fecha 2026-11-29, autor @investigacion. Escrito y commiteado **antes de correr** cualquier backtest de esta ronda.

## Marco común (igual para todas)
- Universo point-in-time **con deslistados**: los 923 perps USDT-M de data.binance.vision
  (`~/.cache/opentrading_round5/allperps_daily.pkl`, el mismo de T-12). Cada mes: **top-15 por quote volume de 90 d**
  entre los perps con **≥ 365 d** de historia (excluye listados nuevos y la mayoría de memecoins que entraron al top-25 en 2026).
- Diario, señal al cierre UTC de d, posición en el retorno de d+1. 0,14 % ida y vuelta (0,07 % por lado) + funding real
  de cada perp. Costos ×2 como robustez.
- IS 2020-01-01 → 2026-05-31; WF 730/182 desde 2022-01-01 (elige entre las 2 variantes de la idea por Sharpe del train);
  OOS 2026-06-01 → 2026-10-31 (ya contaminado por régimen conocido: se reporta, no decide).
- Sharpe MTM diario √365, días sin posición = 0 (convenciones-backtest).
- Correlación diaria con la 6 (`exploit6_daily_returns.csv`), días donde alguna opera.
- Cada idea tiene **2 variantes** (lookback de funding L ∈ {7, 14} d). **N nuevo = 14**, N acumulado 430 → **444**.
- Veredicto: edge si pasa CRITERIO v2.1 §5.1 (WF SR ≥ 0,5, DSR v2 ≥ 0,50, ≥ 2 ops/sem en régimen actual, corr < 0,5);
  débil si WF SR > 0 y costos×2 ≥ 0 pero falla DSR; refutada si WF SR ≤ 0 o costos×2 < 0; sin datos si no hay fuente.

## Ideas
| id | regla | por qué en bear |
|---|---|---|
| R7a | Carry líquido neutral: long 3 de funding medio L d más bajo, short 3 de más alto, en top-15; 10 % por pata; rebalanceo diario | X7 cayó por cortos en memecoins; acá el universo no las deja entrar |
| R7b | R7a con filtro de spread: solo posición si (funding medio top-3 − bottom-3) anualizado ≥ 10 %; si no, plano | carry solo cuando paga; menos rotación |
| R7c | Short-carry con cobertura BTC: short 3 alts del top-15 (sin BTC) con funding medio L d más alto, si su funding anualizado ≥ 5 %; long BTC por el mismo nocional (30 %) | cobra funding y la beta-alt < BTC que suele darse en bajada |
| R7d | R7a solo en bear: posición solo si cierre BTC d < SMA200; si no, plano | la tarea pide lo que gana en el régimen actual |
| R7e | Base spot-perp: long perp / short spot simulado cuando el premium index 7 d < −umbral y al revés (premiumIndexKlines de data.binance.vision) | sin datos en caché: se baja en el próximo run |
| R7f | OI cross-section: short 3 con mayor suba de open interest L d y precio en baja, long 3 al revés (metrics de data.binance.vision, desde 2021-12) | sin datos en caché: se baja en el próximo run |
| R7g | Funding entre exchanges: Binance − Bybit funding medio L d; short donde Binance paga más | sin datos en caché: se baja en el próximo run (harness round3 tiene bybit.py) |

Parámetros fijos (no se ajustan): k = 3, pata 10 % (R7c: 10 % por alt, BTC 30 %), umbrales 10 % / 5 % anual, SMA200.
Liquidaciones: Binance no publica histórico de liquidaciones; queda fuera salvo que aparezca proveedor (Tardis/0xArchive).

## Addendum 2026-11-29 17:43 (antes de correr R7e y R7g; R7a-R7d ya corridas, no se tocan)
Reglas exactas, mismo marco (top-15 con deslistados, k = 3, 10 % por pata, diario, L ∈ {7, 14}):
- **R7e**: premium index 1d (close) de data.binance.vision, media L d. Long 3 con premium más negativo (perp barato vs índice spot),
  short 3 con premium más positivo. Sin umbral (reemplaza el "umbral" de la tabla, que no estaba fijado).
- **R7g**: spread = funding Binance medio L d − funding Bybit medio L d (suma diaria). Short 3 de spread más alto, long 3 de más bajo,
  operado en Binance. Símbolos sin historial en Bybit ese día quedan fuera del ranking (se reporta cuántos faltan).
- **R7f** (OI): queda para cuando se baje metrics (archivos diarios 5 min, ≈ 140 mil descargas): sin datos en esta tanda.

## Addendum 2026-11-29 18:12 (antes de bajar y correr R7f; R7a-R7e y R7g ya corridas, no se tocan)
- **R7f**: OI diario = `sum_open_interest_value` (USDT) del último snapshot de 5 min de cada día UTC, de `metrics` diarios de
  data.binance.vision. Señal = log(OI_t / OI_{t−L}). Short 3 de mayor crecimiento de OI (posicionamiento apalancado nuevo),
  long 3 de menor crecimiento, mismo marco (top-15 con deslistados, 10 % por pata, diario, L ∈ {7, 14}, 0,14 % RT + funding).
- Los metrics existen desde ~2021-12: el IS de R7f empieza ahí (más corto que el resto); WF 730/182 y OOS iguales.
- Se bajan solo los días en que el símbolo está en el top-15 o lo estará en los 15 días siguientes (≈ 28,7 mil archivos).
- Con R7f quedan 14 de 14 corridas pre-registradas; N acumulado 444.
