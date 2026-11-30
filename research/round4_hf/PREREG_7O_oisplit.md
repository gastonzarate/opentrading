# Pre-registro ronda 7O · saltos de precio con OI nuevo vs sin OI nuevo (familia 18) · @quant · 2026-11-30 04:22 UTC

Escrito antes de correr. Código: `r7o_run.py` (misma estructura que `r7n_run.py`, otra señal). Datos: metrics 5 m de
data.binance.vision ya bajados en la ronda 5A (`~/.cache/opentrading_round4/r5a/metrics_*.pkl`, desde 2021-01 / DOGE 2021-12).

## Mecanismo
Un salto de precio de 1 h que llega con OI creciendo lo hace apalancamiento nuevo de corto plazo: esas posiciones se cierran
o se liquidan en horas y el precio revierte. Un salto igual con OI plano o cayendo lo hace flujo spot o cierre de posiciones
(información o necesidad real), que no tiene que deshacerse y persiste.

## No probado antes
M7 (5A) y H8 operan caídas de OI durante la cascada; K1-K2 (7H) el mapa de niveles de liquidación; M5 taker spot vs perp;
R6d desbalance taker. Ninguna separó el mismo salto de precio por el signo del cambio de OI en la barra.

## Hipótesis y variantes (8, N global 767 → 775)
Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M, barras 1 h, 1/6 por par. r = retorno de la barra; σ = desvío de r en 720 barras;
zOI = z (720 barras) del cambio logarítmico de OI en la barra. Decisión al cierre, entrada en la apertura siguiente.
- **O1 reversión con OI nuevo:** |r| ≥ k·σ y zOI ≥ 1 → posición −signo(r). Grilla k ∈ {2,5, 3} × H ∈ {4 h, 8 h}.
- **O2 continuación sin OI nuevo:** |r| ≥ k·σ y zOI ≤ 0 → posición signo(r). Grilla k ∈ {2,5, 3} × H ∈ {4 h, 8 h}.

## Reglas fijas
Iguales a 7N: IS 2021-06-01 → 2026-05-31 (DOGE desde que hay OI), OOS desde 2026-06-01 sellado hasta `out/r7o_IS_frozen.json`,
costo 0,14 % + funding, mejor por Sharpe diario IS, WF 730/182, ±20 % de k y H, costos ×2, mitades, toro/oso,
placebo de tiempo (50 corrimientos 7-180 días), DSR con N 775, corr. con la 6. Edge = CRITERIO §2 y neto ≥ 0,42 %/trade;
débil = IS > 0 y placebo p ≤ 0,05 sin edge; refutada si no.
