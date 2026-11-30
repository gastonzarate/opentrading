# Pre-registro ronda 7Q · ruptura tras compresión de volatilidad (familia 21) · @quant · 2026-11-30 04:33 UTC

Escrito antes de correr. Código: `r7q_run.py` (misma estructura que `r7p_run.py`, otra señal). Datos: klines 1 h USDT-M de
`r7p_fetch.py` (ya bajadas), agregadas a 4 h.

## Mecanismo
Tras días de rango estrecho se acumulan stops a los dos lados del rango y opciones vendidas por quienes cobran prima en
calma; al romperse el rango, los stops se disparan en cadena y los dealers cortos de gamma cubren a favor del
movimiento. Por eso la ruptura de un rango comprimido corre más que una ruptura normal y no se arbitra en la barra.

## Movimiento esperado por trade
Rupturas tras compresión en cripto: 2-5 % en 1-3 días. Si la mitad sigue, bruto 0,5-1,5 %/trade, ≥ 3 × 0,14 %.

## No probado antes
Manifiesto de las 342 variantes de la ronda 3 (`research/validation/out/trials_round3_manifest.csv`): ninguna de rango,
ruptura, Donchian ni compresión. signal-hypotheses.md: «squeeze» solo como cortos apretados por funding. Rondas 4-9, 5A, 5C,
6B-6D, 7E-7P, Inv #2-#3: ninguna operó rupturas de rango comprimido (7O/7P/7F operan saltos de 1 h sin rango previo).

## Hipótesis y variantes (4, N global 791 → 795)
Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M, barras 4 h, 1/6 por par. W = rango de las últimas 6 barras (24 h):
(máx. high − mín. low) / close. Compresión en la barra j si W_j ≤ cuantil q de W en las 360 barras previas (60 días).
Caja = máx. high y mín. low de las 6 barras al cierre de la última barra comprimida; vale 6 barras.
- **V1 ruptura tras compresión:** dentro de la validez de la caja, close > techo → largo; close < piso → corto. Salida a las H.
  Grilla q ∈ {0,05, 0,10} × H ∈ {24 h, 72 h}.

## Reglas fijas
Iguales a 7P: IS 2021-06-01 → 2026-05-31, OOS desde 2026-06-01 sellado hasta escribir `out/r7q_IS_frozen.json`, costo 0,14 %
+ funding, mejor por Sharpe diario IS, WF 730/182, ±20 % de q y H, costos ×2, mitades, toro/oso, placebo de tiempo
(50 corrimientos 7-180 días), DSR con N 795, corr. con la 6, episodios (≤ 4 h entre pares = 1), IS sin los 10 mejores días.
Edge = CRITERIO §2 y neto ≥ 0,42 %/trade; débil = IS > 0 y placebo p ≤ 0,05 sin edge; refutada si no.
