# Pre-registro · Investigación familia #21 · Ajuste de dificultad de Bitcoin → BTC perp (D1-D2)

Escrito antes de mirar precios con esta señal. N global antes: 905 (última fila de contador-intentos.md y de n-vigente-dsr.md, releídas 2026-11-30 09:12 CET). Esta ronda suma 4 → **909**.

## Hipótesis
Cada 2.016 bloques (~14 d) la dificultad se reajusta. Una suba baja el hashprice (USD por TH/s) de golpe; los mineros con margen chico venden BTC para cubrir costos fijos en los días siguientes (flujo forzado). Una bajada alivia esa venta. Dirección declarada: **corto BTC tras subas, largo tras bajadas**.
Movimiento esperado: 0,5-1,5 % en 3-7 días.

## Datos
- mempool.space `/api/v1/mining/difficulty-adjustments/all` (diff_adj.json: hora del bloque del ajuste, altura, dificultad, ratio nuevo/viejo). 170 ajustes en IS 2020-01-01 → 2026-05-31.
- BTCUSDT y ETHUSDT diarios (cierre, funding) de `~/.cache/opentrading_round5/allperps_daily.pkl`.
- Entrada al cierre del día UTC del ajuste (el ajuste ya ocurrió y es público), salida al cierre del día t+H.

## Variantes (4)
- D1 signo: todos los ajustes; ratio > 1 → corto, ratio < 1 → largo. H ∈ {3, 7} días.
- D2 extremos: tercil superior del cambio (umbral fijado con los cuantiles del IS, 1/3 y 2/3 de log ratio) → corto; tercil inferior → largo; el medio no opera. H ∈ {3, 7} días.
- 1 de nocional, una pata (0,14 % RT) + funding real diario (el corto cobra funding positivo). Sin solapamiento (H ≤ 7 < 14 d).

## Reglas de siempre
- OOS 2026-06-01 → 2026-10-31 sellado: se calcula en la misma corrida y no se usa para elegir.
- Placebo 200: mismas cantidades y direcciones, fechas al azar entre los días del IS (mismo token, BTC). p = fracción de placebos con neto medio ≥ real.
- IS sin los 10 mejores trades; mitades del IS; corte pre-2025 / 2025-26; costos ×2.
- Control de mercado (no se puede cubrir BTC con BTC): (a) la misma regla sobre ETH; (b) BTC − β·ETH (β 60 d). Si (a) gana igual que BTC y (b) no, el efecto es de mercado, no de mineros.
- Walk-forward 730/182 entre las 4; DSR con N 909.
- Edge (CRITERIO.md §2): neto/trade ≥ 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## No probado antes
«difficult», «hashrate», «hashprice» no aparecen en signal-hypotheses.md, busqueda-continua.md ni trials_round3_manifest.csv. O5 (5B) usó la salida neta de wallets de mineros (z90, 38 trades), no el evento del protocolo con fecha.

## Límite declarado
Solo BTC, ~0,5 ops/sem (D1) o ~0,33 (D2): aunque diera edge, aporta poco a la meta de 5 ops/sem.
