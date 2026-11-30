# Ronda 7F · reversión de shocks residuales vs beta de BTC (@quant, búsqueda continua, familia 7, T-46) — registro previo

Escrito el 2026-11-30 04:00 (Europe/Madrid), **antes de calcular ningún residuo ni retorno**.
Presupuesto fijo: 3 hipótesis × 4 variantes = **12 variantes nuevas**. Contador global 655 → **667**.
El DSR se calcula con N = 667 y, como referencia, con N = 12.

## Qué ya se probó (no se repite) y en qué se diferencia

- **H10 (ronda 4)**: ranking cruzado cada hora de los 6 pares, long perdedores / short ganadores, sin cubrir beta y sin umbral.
  7F opera solo cuando una alt se separa de su beta·BTC por ≥ k σ en una barra, y cubre la pata BTC (neutral a mercado).
- **H11 / X5**: BTC adelanta a las alts (lead-lag de dirección). 7F no usa el signo de BTC para predecir, lo quita.
- **F2 (ronda 8)**: nivel del spread log(A) − β·log(B) en 4 h con z de 180 barras (cointegración lenta).
  7F usa el residuo de **retornos** de 1 barra de 1 h (el salto), no el nivel del spread, y sale por tiempo.
- H1/H2 (ronda 4, reversión tras movimientos extremos) eran sin cubrir y sobre el retorno total, que incluye el mercado.

## Mecanismo (por qué el mercado reacciona tarde)

Un salto propio de una alt (residuo frente a β·BTC) que no viene del mercado suele venir de flujos forzados de un solo par:
liquidaciones en ese perp, un fondo que reduce una sola posición, market makers sin inventario. No trae información
general; el arbitraje entre pares lo cierra, pero con capital limitado tarda horas en vez de minutos.

## Datos y reglas comunes

- Binance USDT-M, caché ronda 4 (`round4_data.pkl`, klines 15 m hasta 2026-11-29 14:00 UTC), barras 1 h completas.
- Alts: ETH, SOL, BNB, XRP, DOGE. Cobertura: BTC.
- r = log-retorno 1 h. β_A = cov(r_A, r_BTC)/var(r_BTC) en 720 barras (30 días) **hasta la barra anterior**, recortado a [0; 3].
  e = r_A − β·r_BTC. σ_e = desvío de e en 720 barras hasta la barra anterior. z = e / σ_e.
- Señal al cierre de la barra i; entrada en el open de i+1; salida por tiempo (H barras). Un trade por alt a la vez.
- z ≥ +k → short A y long β·BTC; z ≤ −k → long A y short β·BTC. β fijado en la barra de señal.
- Costo 0,14 % ida y vuelta **en cada pata** (la de BTC escalada por β) + funding de ambas patas.
  Capital: 1/5 por alt; la pata BTC suma β de nocional (exposición bruta hasta 1 + β). Una «operación» = la pata A.
- IS 2021-01-01 → 2026-05-31. **OOS 2026-06-01 → fin de datos, sellado** hasta escribir `out/r7f_IS_frozen.json` con la variante elegida por Sharpe IS de cada hipótesis.
- Sharpe diario mark-to-market √365; filtros §5.1 de CRITERIO: ≥ 100 trades, neto/trade ≥ 3× costo de la operación
  (0,14 % × (1 + β medio)), WF 730/182, ±20 % sobre k, DSR ≥ 0,90. Veredictos edge / débil / refutada / sin datos como en 5A.
- Se reportan correlación diaria con la 6, PnL con BTC sobre/bajo SMA200, costos ×2 y % del PnL IS en los 5 mejores días.

## Hipótesis y variantes

**R1 · Shock residual de 1 barra.** Regla común. Variantes k {3; 4} × H {4; 12} = 4.

**R2 · Shock residual con BTC quieto.** R1 pero solo si |r_BTC| / σ_BTC < 1 en la barra del shock (σ_BTC: desvío 720 barras, causal):
el salto es puramente idiosincrático, sin un movimiento de mercado que la beta pueda medir mal. Variantes k {3; 4} × H {4; 12} = 4.

**R3 · Shock residual con volumen anómalo.** R1 con k = 3 fijo, pero solo si el volumen de A en la barra ≥ m × mediana de 720 barras previas
(flujo forzado visible). Variantes m {2; 4} × H {4; 12} = 4.

## Placebo (no suma a N, no elige nada)

Con la variante elegida de cada hipótesis: 50 réplicas (semilla 20261130) que mantienen el número de señales, el lado y H por alt
pero las ponen en barras IS elegidas al azar. p = (réplicas con neto/op IS ≥ real + 1) / 51. Candidata exige p < 0,05.

## Techo de frecuencia (declarado antes de correr)

Con colas normales, |z| ≥ 3 sería 0,27 % de las barras ≈ 0,45 señales/sem por alt; con colas gruesas de cripto se espera 3-5×,
o sea ≈ 7-11 ops/sem entre 5 alts con k = 3 (menos con k = 4, R2 y R3).

## Qué no se hace

- Ninguna variante extra después de mirar resultados; una idea nueva va a otra ronda y suma a N.
- No se toca el OOS para elegir. No se cambia la ventana de β (720) ni el recorte.
