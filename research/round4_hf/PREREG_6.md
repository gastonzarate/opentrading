# Ronda 6 HF · señales que disparan con BTC bajo SMA200 — pre-registro (escrito ANTES de correr)

Autor: @quant · tarea T-16 · registro 2026-11-29 ~15:45 UTC. Ninguna de las 5 variantes de abajo se simuló al escribir esto.

## Por qué esta ronda
Hoy BTC está bajo su SMA200: H20 (rebote long, solo bull) da 0 ops/sem. El cupo libre de paper (CRITERIO v2.1 §5)
pide ≥ 2 ops/sem en el régimen actual. Las rondas 4-5 mostraron que el rebote long solo funciona en bull (H12 en bear
−0,29%/trade); la lógica espejo es que en bear los rebotes se venden y las rupturas a la baja siguen. Familias nuevas:
short en bear (espejo de H1b, ruptura de mínimos), posicionamiento (OI sube mientras cae el precio = shorts nuevos)
y flujo agresor (desbalance taker), esta última independiente del régimen.

## N acumulado y lo que ya se miró
- **N bruto = 425 + 5 = 430** (425 = histórico de la empresa según @validacion, T-14).
  Se reporta también el N efectivo de las 140 de rondas 4-5 HF + estas 5 (complete linkage, corr > 0,5), solo como referencia.
- **Ya mirado, declarado:** H1 (rondas 4) probó `both` (incluye shorts tras z ≥ +k) sin filtro de régimen, 2020-2026,
  y perdió por costos; H12 en bear se vio en 4c. R6a es post hoc sobre eso. H15 (Donchian diario, top-25, sin régimen)
  y H8 (caída de OI) se probaron; R6b y R6c son otras reglas (1h, solo bear, OI que sube). El desbalance taker (R6d)
  no se usó en ninguna ronda previa. **El OOS 2026-06-01 → hoy está contaminado** (H1, H12, H20 lo miraron y el régimen
  actual se conoce): se reporta, no cuenta. Prueba principal: walk-forward 730/182 desde 2022-01-01, regla fija tramo a tramo.

## Reglas comunes (iguales a 4c/5 HF)
6 pares (BTC, ETH, SOL, BNB, XRP, DOGE), barras 1h cerradas de klines 15m, peso 1/6 por trade, un trade por símbolo a la vez.
Entrada en el open de la barra siguiente a la señal, salida a h barras. Costo 0,14% RT + funding real. Serie diaria
mark-to-market (convención de @lead), Sharpe √365 sobre el calendario completo con ceros.
**Bear** (de 4b, invertido): el día d se opera solo si el cierre diario de BTC de d−1 < SMA200 diaria.

## Hipótesis (5 variantes, parámetros fijos, sin grilla)

| id | idea | regla | N |
|---|---|---|---|
| R6a | En bear los rebotes violentos se venden (espejo de H1b). | z = ret_1h / σ(ret_1h, 168 barras previas); bear y z ≥ +3,5 → short; salida a 24 barras | 1 |
| R6b | En bear la ruptura de mínimos semanales sigue (stops y liquidaciones de longs). | bear y close_1h < mínimo de los low de las 168 barras previas → short; salida a 24 barras | 1 |
| R6c | En bear, OI que sube mientras cae el precio = shorts nuevos con convicción; continuación. | OI Bybit 1h. dOI_4h = OI_t/OI_{t−4} − 1; ret_4h = close_t/close_{t−4} − 1. bear y dOI_4h ≥ +3% y ret_4h ≤ −2% → short; salida a 12 barras | 1 |
| R6d | Flujo agresor extremo continúa unas horas (independiente del régimen). | imb = Σ taker_buy / Σ volume de las 4 barras 1h previas (incluida la de señal); z = (imb − media 720) / σ 720 (barras previas). z ≤ −2,5 → short; z ≥ +2,5 → long; sin filtro de régimen; salida a 12 barras | 1 |
| R6e | Mezcla de tres fuentes distintas para subir ops y Sharpe. | retorno diario = (R6a + R6b + R6d)/3, pesos fijos | 1 |

## Qué se reporta (mismos números que T-7)
Por variante: trades IS, ops/sem en todo el período y en los últimos 90 días (2026-08-31 → 2026-11-29), bruto/neto por trade,
PnL, Sharpe diario, maxDD, mitades, costos ×2, sin top-2, por año, WF 730/182 (completo y cortado en 2026-05-31),
OOS (contaminado), DSR v2 con N = 430 (y con N efectivo de referencia), correlación diaria con X7
(`research/round5_xs/out/daily_X7.csv`, rama research/r5-xs-daily), la 6 (`exploit6_daily_returns.csv`) y H20.

## Veredicto (fijado antes)
- **entra a paper (CRITERIO v2.1 §5.1) → ficha y tarea a @validacion**, todas: WF Sharpe ≥ 0,5 y PnL > 0 (completo y cortado),
  ≥ 100 trades IS, neto/trade ≥ 0,28%, mitades > 0, costos ×2 ≥ 0, sin top-2 > 0, DSR v2 ≥ 0,50 con N = 430,
  ≥ 2 ops/sem en los últimos 90 días, |corr diaria| < 0,3 con X7, la 6 y H20. (Si además DSR ≥ 0,90: edge.)
- **débil**: PnL IS > 0 o WF > 0 pero falla alguna de las anteriores.
- **refutada**: WF PnL ≤ 0 o pierde in-sample.
- No se agregan variantes después de ver estos resultados: una idea nueva va a una ronda nueva con N ≥ 431.
