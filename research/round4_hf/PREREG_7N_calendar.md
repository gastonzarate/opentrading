# Pre-registro ronda 7N · flujos de compra recurrente por calendario (familia 17) · @quant · 2026-11-30 04:30 UTC

Escrito antes de correr nada sobre estos datos. Código: `r7n_run.py` (copia de `r7m_run.py` con otra señal).

## Mecanismo
Compras programadas sin información (planes de compra recurrente de Coinbase/Binance Auto-Invest, aportes de nómina
el día de cobro, rebalanceos de fondos a fin de mes) caen en fechas fijas: fin/inicio de mes y día 15. Es flujo comprador
predecible que el arbitraje no anula porque el efecto por evento es chico frente al riesgo de mantener la posición
varios días. En acciones es el efecto «turn of the month» (Ariel 1987; Lakonishok y Smidt 1988; McConnell y Xu 2008).

## No probado antes
grep en signal-hypotheses.md (rondas 1-9, 5A-5C, 6B-6F, 7E-7M, Inv #2) sin «turn of month», «fin de mes», «día del mes»,
«DCA» ni «auto-invest». Lo más cercano: H14 fin de semana y S3 cierre CME (día de la semana, no del mes), S2 vencimiento
Deribit mensual (último viernes, momentum por gamma, otro mecanismo). No cruza con la 6 (no usa funding).

## Hipótesis y variantes (8 en total, N global 759 → 767)
Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M, barras 1 h, solo largos, peso 1/6 por par. Señal en el cierre de la barra
de 23:00 UTC del día anterior a la entrada; entrada en la apertura de la barra siguiente (00:00 UTC).
- **T1 fin/inicio de mes:** largo desde las 00:00 UTC del día de entrada D = último día del mes + offset.
  Grilla offset ∈ {−1 día, 0} × H ∈ {72 h, 96 h}.
- **T2 cobro quincenal:** largo desde las 00:00 UTC del día 1 y del día 15 + offset. Grilla offset ∈ {−1 día, 0} × H ∈ {24 h, 48 h}.

## Reglas fijas
IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir `out/r7n_IS_frozen.json`. Costo 0,14 % ida y vuelta + funding real.
Mejor variante por Sharpe diario IS. Controles (no suman a N): walk-forward 730/182, ±20 % de H, costos ×2, mitades,
toro/oso (BTC vs SMA200), placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), DSR con N 767, corr. diaria con la 6.
Veredicto: edge si pasa CRITERIO §2 (≥100 trades, ±20 %, WF > 0, DSR ≥ 0,90) y neto ≥ 3× costo no se exige aquí por
ser multidía, pero se reporta; débil si IS > 0 y placebo p ≤ 0,05 sin pasar DSR; refutada si no.
