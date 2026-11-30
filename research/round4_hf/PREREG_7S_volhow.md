# Pre-registro ronda 7S · shock de volumen en horas tranquilas (familia 24) · @quant · 2026-11-30 04:50 UTC

Escrito antes de correr. Código: `r7s_run.py` (misma estructura que `r7p_run.py`, otra señal). Datos: klines 1 h USDT-M de
`r7p_fetch.py` (ya bajadas, con `quote_vol`).

## Mecanismo
En horas de poca actividad (madrugada asiática, fin de semana) los market makers ponen poco tamaño y casi no hay flujo
minorista. Un volumen muy por encima de lo normal para esa hora de la semana, sin un evento de mercado que lo explique, lo
pone una cuenta informada o una orden padre que sigue ejecutándose en las horas siguientes; el precio continúa en la
dirección de la barra del shock. La base por hora de la semana separa el shock del ciclo diario y semanal, que una z de 720
barras confunde con volumen anormal.

## Movimiento esperado por trade
Barras con volumen ≥ 4-6 × su base de hora de la semana y |r| ≥ 1 σ: movimiento típico 0,8-2 % en alts, 0,5-1 % en BTC.
Si un tercio continúa en 8-24 h, bruto 0,4-0,8 %/trade (≥ 3 × 0,14 %).

## Episodios independientes esperados en IS
Unos 150-400 (señales a ≤ 4 h entre pares cuentan como 1). Si el IS da < 100 episodios, la familia queda «sin datos».

## No probado antes
A1/A2 (7P) usaron tamaño medio de trade con z de 720 barras; O1/O2 (7O) el signo de ΔOI; M1-M8 (5A) libro y aggTrades de
ventana corta; S1-S5 (6D) estacionalidad de retornos, no de volumen. Manifiesto de la ronda 3: «vol» es volumen o
volatilidad como filtro con z rodante, nunca normalizado por hora de la semana. Ninguna ronda (1-9, 5A, 5C, 6B-6D, 7E-7R,
Inv #2-#3) usó una base de volumen por hora de la semana. Riesgo de solapamiento con A1 (débil): prior bajo.

## Hipótesis y variantes (4, N global 799 → 803)
Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M, barras 1 h, 1/6 por par.
- base_t = mediana de quote_vol en t−168·i, i = 1..12 (misma hora de la semana, 12 semanas previas).
- vr_t = quote_vol_t / base_t. Hora tranquila: base_t ≤ mediana de base en las 168 barras previas.
- **W1 seguir el shock en hora tranquila:** vr ≥ m, |r_t| ≥ σ_720 y hora tranquila → posición sign(r_t) desde la apertura
  de la barra siguiente, salida a las H horas. Grilla m ∈ {4, 6} × H ∈ {8 h, 24 h}.

Control de falsación (no suma a N): la misma regla con la variante elegida en horas no tranquilas. Si gana igual o más,
el mecanismo de «hora tranquila» no es lo que explica el resultado.

## Reglas fijas
Iguales a 7P: IS 2021-06-01 → 2026-05-31, OOS desde 2026-06-01 sellado hasta escribir `out/r7s_IS_frozen.json`, costo 0,14 %
+ funding, mejor por Sharpe diario IS, WF 730/182, ±20 % de m y H, costos ×2, mitades, toro/oso, placebo de tiempo
(50 corrimientos 7-180 días), DSR con N 803, corr. con la 6, episodios (≤ 4 h entre pares = 1), IS sin los 10 mejores días.
Edge = CRITERIO §2 y neto ≥ 0,42 %/trade; débil = IS > 0 y placebo p ≤ 0,05 sin edge; refutada si no.
