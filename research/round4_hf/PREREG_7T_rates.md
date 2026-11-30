# Pre-registro ronda 7T · shocks diarios de la tasa a 2 años de EE. UU. → BTC/ETH (familia 25) · @quant · 2026-11-30 04:55 UTC

Escrito antes de correr. Código: `r7t_run.py` (misma estructura que `r7p_run.py`, otra señal). Datos: FRED DGS2
(`fredgraph.csv?id=DGS2`, gratis, bajado a `~/.cache/opentrading_round4/r7t/DGS2.csv`) y klines 1 h USDT-M de `r7p_fetch.py`.

## Mecanismo
Los fondos macro y multiactivo que tienen BTC/ETH ajustan el riesgo con un día de retraso tras un salto de la tasa a 2 años
(la más sensible a la expectativa de la Fed): reuniones de riesgo, límites de VaR que se recalculan con el cierre. Los
minoristas cripto no miran el cierre de bonos, así que el perp no lo descuenta entero en el día. Tasa sube fuerte → corto;
baja fuerte → largo.

## Movimiento esperado por trade
BTC/ETH mueven 2,5-4 % por día. Si un salto de ≥ 1,5 σ en la tasa a 2 años deja una deriva de 0,4-1 % en 1-3 días,
bruto 0,4-1 %/trade (≥ 3 × 0,14 %).

## Episodios independientes esperados en IS
Días con |ΔDGS2| ≥ 1,5 σ: ~12 % de ~1.250 días hábiles ≈ 150 episodios (BTC y ETH el mismo día = 1). Con k = 2 ≈ 70-90;
si la elegida queda con < 100 episodios, no puede ser edge (CRITERIO §2 pide ≥ 100 trades) y como mucho es débil.

## No probado antes
E1-E5 (6C) operan eventos programados (CPI, NFP, FOMC) por fecha, no el tamaño del salto de tasas en cualquier día; P3 (7L)
es la prima de USDT, no tasas; ronda 3: la única de «rate» es `usdc_rate_z30` (tasa de préstamo de USDC). Ninguna ronda
(1-9, 5A, 5C, 6B-6D, 7E-7S, Inv #2-#3) usó rendimientos del Tesoro ni el dólar. El dólar amplio (DTWEXBGS) se descarta por
diseño: FRED lo publica con días de rezago, no es ejecutable al día siguiente.

## Hipótesis y variantes (4, N global 803 → 807)
BTCUSDT y ETHUSDT, 1/6 cada uno (misma escala que el resto de las rondas).
- ΔDGS2_t = cambio diario en puntos; σ_t = desvío de ΔDGS2 en los 250 días hábiles previos (sin t).
- **Y1 seguir el ajuste de riesgo:** si |ΔDGS2_t| ≥ k σ_t, posición −sign(ΔDGS2_t) entrando a las 12:00 UTC de t+1
  (el Tesoro publica la curva ~23:00 UTC de t), salida a las H horas. Grilla k ∈ {1,5, 2} × H ∈ {24 h, 72 h}.

## Reglas fijas
Iguales a 7P: IS 2021-06-01 → 2026-05-31, OOS desde 2026-06-01 sellado hasta escribir `out/r7t_IS_frozen.json`, costo 0,14 %
+ funding, mejor por Sharpe diario IS, WF 730/182, ±20 % de k y H, costos ×2, mitades, toro/oso, placebo de tiempo
(50 corrimientos 7-180 días), DSR con N 807, corr. con la 6, episodios (≤ 4 h entre pares = 1), IS sin los 10 mejores días.
Edge = CRITERIO §2 y neto ≥ 0,42 %/trade; débil = IS > 0 y placebo p ≤ 0,05 sin edge; refutada si no.
