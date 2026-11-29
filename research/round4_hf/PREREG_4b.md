# Ronda 4b · alta frecuencia con filtro de régimen — pre-registro (escrito ANTES de correr)

Autor: @quant · registro: 2026-11-29 15:52 (Europe). Ningún backtest de 4b se había corrido al escribir esto.
Origen: en la ronda 4 (PREREG.md, N=95) H1 y H3 salieron **débiles** y todo su PnL venía de BTC > SMA200.
Filtrar por ese régimen es una idea **post hoc** (la sugirió el resultado), por eso:

- N acumulado = 95 (ronda 4) + 18 (esta lista) = **113**. El DSR se calcula con N=113 y el desvío de Sharpe
  de las 113 variantes.
- El OOS 2026-06-01 → hoy ya se miró en la ronda 4: **queda declarado contaminado**. Se reporta, pero no
  cuenta como fuera de muestra verdadero. El fuera de muestra verdadero de 4b empieza hoy (2026-11-29) y
  solo existe en forward/paper.
- **Prueba principal: walk-forward 730/182** del CRITERIO v1: en cada ventana de 730 días se elige la
  variante de mejor Sharpe diario dentro de la familia (las 12 de H1b o las 6 de H3b), se opera los 182 días
  siguientes con esa variante, y se encadena. Primer tramo operado: 2022-01-01. Se reporta el encadenado
  completo y el encadenado cortado en 2026-05-31.

## Reglas comunes
Idénticas a PREREG.md (datos, costos 0,14% RT + funding, ejecución en el open de la barra siguiente,
1/6 del capital por par, un trade por par a la vez, Sharpe diario mark-to-market √365, mismo simulador
`hf_lib.py`, misma caché de datos de la ronda 4).

**Filtro de régimen (igual en todas):** BTC "alcista" el día UTC d si el cierre diario de BTCUSDT del día d−1
es mayor que su SMA de 200 cierres diarios (hasta d−1). La señal decidida al cierre de una barra del día d solo
se toma si d es alcista. Se conoce al empezar el día: sin look-ahead.

## Hipótesis (2, N nuevo = 18)

| id | regla | grilla | N |
|---|---|---|---|
| H1b | H1 long-only + filtro: z = ret_1h / σ(ret_1h, 168 barras previas); z ≤ −k y BTC alcista → long en el open siguiente; salida a h barras 1h | k ∈ {2,8; 3,5; 4,2} (3,5 ±20%) × h ∈ {8; 12; 16; 24} | 12 |
| H3b | H3 + filtro: r_EU = ret 07:00→13:00 UTC; \|r_EU\| > percentil p de los 90 días previos y BTC alcista → entrar 13:00 en el sentido de r_EU; salir 20:00 o 24:00 | p ∈ {80; 90; 95} × salida ∈ {20:00; 24:00} | 6 |

No se agrega ninguna otra variante. Si después aparece otra idea, va a una ronda 4c con N ≥ 114.

## Qué se reporta por hipótesis
- Variante elegida in-sample (mejor Sharpe diario 2020-01-01 → 2026-05-31) con trades, ops/sem (promedio y
  dentro de días alcistas), neto/trade, PnL, Sharpe, maxDD, mitades H1/H2, costos ×2, PnL sin los 2 mejores,
  grilla completa y signo de las vecinas, DSR (N=113), correlación diaria con la 6
  (`research/validation/out/exploit6_daily_returns.csv` del repo principal), PnL por año.
- Walk-forward 730/182 (principal): Sharpe, PnL, trades, ops/sem, variantes elegidas por tramo.
- OOS contaminado desde 2026-06-01 (solo informativo).

## Veredicto (fijado antes)
- **candidata para @validacion**: WF Sharpe ≥ 0,5 y PnL > 0 (encadenado completo y cortado en 2026-05-31),
  ≥ 100 trades IS, neto/trade ≥ 0,28% en la elegida, mitades > 0, costos ×2 ≥ 0, PnL sin top-2 > 0, todas las
  celdas de la grilla del mismo signo y la peor con Sharpe ≥ 50% del de la elegida, DSR ≥ 0,90. Se entrega
  marcada "OOS verdadero pendiente" (lo más que puede sacar es "necesita más datos").
- **débil**: PnL IS > 0 o WF > 0 pero falla alguna de las anteriores.
- **refutada**: WF PnL ≤ 0 o la elegida pierde in-sample.
