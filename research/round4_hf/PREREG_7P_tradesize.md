# Pre-registro ronda 7P · tamaño medio de trade en saltos de 1 h (familia 20) · @quant · 2026-11-30 04:30 UTC

Escrito antes de correr. Código: `r7p_fetch.py` (solo datos) y `r7p_run.py` (misma estructura que `r7o_run.py`, otra señal).
Datos: klines 1 h USDT-M de /fapi/v1/klines con volumen en USDT y número de trades (campo 8), desde 2020-12.

## Mecanismo
El tamaño medio de trade de la barra (volumen en USDT / número de trades) separa quién movió el precio. Un salto de 1 h
hecho con trades mucho más grandes que lo normal es flujo de cuentas grandes (fondos, OTC que cubren, ejecución
institucional por tramos): trae información o una orden padre que sigue ejecutándose, y el precio continúa en las horas
siguientes. Un salto igual hecho con trades chicos es minorista en ráfaga (FOMO o pánico, liquidaciones chicas): sin
información, revierte. La ventaja existe porque el precio de la barra no distingue el origen del flujo y la mayoría de
los sistemas mira precio, OI o funding, no el tamaño medio del trade.

## Movimiento esperado por trade
Saltos ≥ 2,5 σ de 1 h son 1,5-4 % en alts y 1-2 % en BTC. Si una fracción de 25-40 % continúa (A1) o se deshace (A2) en
8-24 h, el bruto esperado es 0,4-1 % por trade, por encima de 3 × 0,14 %. Con 1 h de retención no alcanza: por eso H ≥ 8 h.

## No probado antes
Ronda 2: «bet-size round-number mass» (si los tamaños son números redondos, no su magnitud). 7O (O1-O2): mismo tipo de
salto separado por el signo de ΔOI, no por el tamaño de trade. M5/R6d: desbalance taker y taker spot vs perp (dirección
del agresor, no tamaño). M1-M8 (5A): libro y flujo agresor por aggTrades en ventanas cortas, sin el tamaño medio por barra
como filtro de saltos. Rondas 1-9, 5A, 5C, 6B-6D, 7E-7O e Inv #2-#3: ninguna usó número de trades ni tamaño medio de trade.
Riesgo de solapamiento: A1 se parece a O2 (continuación de saltos, refutada) y A2 a O1; el filtro nuevo es el tamaño.

## Hipótesis y variantes (8, N global 783 → 791)
Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M, barras 1 h, 1/6 por par. r = close/open − 1 de la barra; σ = desvío de r en
720 barras; zS = z (720 barras) de log(volumen USDT / número de trades). Decisión al cierre, entrada en la apertura
siguiente, una posición a la vez por par, salida a las H horas.
- **A1 continuación con trades grandes:** |r| ≥ k·σ y zS ≥ 1,5 → posición signo(r). Grilla k ∈ {2,5, 3} × H ∈ {8 h, 24 h}.
- **A2 reversión con trades chicos:** |r| ≥ k·σ y zS ≤ −0,5 → posición −signo(r). Grilla k ∈ {2,5, 3} × H ∈ {8 h, 24 h}.

## Reglas fijas
Iguales a 7O: IS 2021-06-01 → 2026-05-31, OOS desde 2026-06-01 sellado hasta escribir `out/r7p_IS_frozen.json`, costo
0,14 % ida y vuelta + funding, mejor por Sharpe diario IS, WF 730/182, ±20 % de k y H, costos ×2, mitades, toro/oso
(BTC vs SMA200), placebo de tiempo (50 corrimientos circulares 7-180 días), DSR con N 791, corr. diaria con la 6.
Filtros de T-53: episodios independientes (señales de cualquier par a ≤ 4 h entre sí = 1 episodio), se piden ≥ 100 en IS;
IS sin los 10 mejores días; si queda negativo, la variante no pasa de «débil».
Edge = CRITERIO §2 y neto ≥ 0,42 %/trade; débil = IS > 0 y placebo p ≤ 0,05 sin edge; refutada si no.
