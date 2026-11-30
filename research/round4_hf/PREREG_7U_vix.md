# Pre-registro ronda 7U · shocks diarios del VIX → BTC/ETH al día siguiente (familia 27) · @quant · 2026-11-30

Escrito antes de correr. Reemplaza a la familia 26 (perps recién listados), descartada por repetir H18 de la ronda 4c.
Código: `r7u_run.py` (copia de `r7t_run.py`, cambia solo la serie y el signo). Datos: FRED VIXCLS
(`fredgraph.csv?id=VIXCLS`, gratis, en `~/.cache/opentrading_round4/r7u/VIXCLS.csv`) y klines 1 h USDT-M de `r7p_fetch.py`.

## Mecanismo
Un salto del VIX al cierre de EE. UU. (21:00 UTC) obliga a fondos multiactivo y de volatilidad objetivo a recortar riesgo
con los VaR recalculados al cierre; el recorte en BTC/ETH (ETF spot, CME, perps) llega en la sesión siguiente. Si el VIX
baja fuerte, vuelven a cargar riesgo. VIX sube fuerte → corto; baja fuerte → largo (seguir el ajuste de riesgo, el mismo
mecanismo de Y1 en 7T, con la otra serie de riesgo de la Fed/mercado).

## Movimiento esperado por trade
BTC/ETH mueven 2,5-4 % por día; una deriva de 0,4-1 % en 1-3 días tras un salto ≥ 1,5 σ da bruto 0,4-1 %/trade (≥ 3 × 0,14 %).

## Episodios independientes esperados en IS
Días con |Δ ln VIX| ≥ 1,5 σ: ~10-12 % de ~1.250 días hábiles ≈ 125-150 episodios (BTC y ETH el mismo día = 1). Con k = 2,
≈ 60-80: si la elegida queda con < 100 episodios no puede ser edge (CRITERIO §2), como mucho débil.

## No probado antes
Ninguna ronda (1-9, 4c, 5A, 5C, 6B-6D, 7E-7T, Inv #2-#4) usó VIX, índices de acciones ni volatilidad de acciones. 5C usó
volatilidad implícita de Deribit (cripto), otra serie. 7T usó la tasa a 2 años.

## Hipótesis y variantes (4, N global 807 → 811)
BTCUSDT y ETHUSDT, 1/6 cada uno.
- ΔV_t = ln(VIX_t) − ln(VIX_{t−1}); σ_t = desvío de ΔV en los 250 días hábiles previos (sin t).
- **X1 seguir el ajuste de riesgo:** si |ΔV_t| ≥ k σ_t, posición −sign(ΔV_t) entrando a las 12:00 UTC de t+1
  (decisión al cierre de la barra 11:00 UTC), salida a las H horas. Grilla k ∈ {1,5; 2} × H ∈ {24 h; 72 h}.

## Reglas fijas
Iguales a 7T: IS 2021-06-01 → 2026-05-31, OOS desde 2026-06-01 sellado hasta escribir `out/r7u_IS_frozen.json`, costo 0,14 %
+ funding, mejor por Sharpe diario IS, WF 730/182, ±20 % de k y H, costos ×2, mitades, toro/oso, placebo de tiempo
(50 corrimientos 7-180 días), DSR con N 811, corr. con la 6, episodios (≤ 4 h entre pares = 1), IS sin los 10 mejores días.
Edge = CRITERIO §2 y neto ≥ 0,42 %/trade; débil = IS > 0 y placebo p ≤ 0,05 sin edge; refutada si no.
