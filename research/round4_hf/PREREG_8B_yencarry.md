# PREREG 8B · desarme del carry en yenes → BTC/ETH (familia 35) · @quant · 2026-11-30

Escrito y commiteado antes de mirar ningún precio de cripto alrededor de los eventos (la descarga de USDJPY, `r8b_fetch.py`, corre en paralelo y solo trae datos). N global 855 → 859 (4 variantes), releído en contador-intentos.md a las 06:50 CET.

## Mecanismo (flujo forzado, retraso de información)
Una apreciación brusca del yen obliga a los fondos que se financian en yenes a recortar riesgo en todos los activos a la vez (agosto 2024). Cripto opera 24/7 y su base minorista no mira el mercado de divisas: la venta llega con horas de retraso.

## Regla
- USDJPY BID de Dukascopy, velas de 1 h (UTC). r_t = log-retorno de 1 h; z_t = r_t / σ(r, 168 velas de FX previas, sin la actual).
- Evento: z_t ≤ −k (el yen se aprecia). La vela de FX que empieza a la hora t cierra a t+1 h: la señal se marca en la barra de cripto que empieza en t y se entra en la apertura de la siguiente (t+1 h).
- Corto en BTCUSDT y ETHUSDT, salida a H horas. Una posición por par; costo 0,14 % ida y vuelta + funding real. Solo lado corto (no hay variante de lado largo).

## Variantes declaradas (4)
(k, H) ∈ {(2, 6), (2, 24), (3, 6), (3, 24)}. Se elige por Sharpe diario IS.

## Períodos y controles
- IS 2021-06-01 → 2026-05-31. OOS desde 2026-06-01 sellado: se calcula después de escribir `out/r8b_IS_frozen.json`.
- Placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), ±20 % de k y H, costos ×2, mitades, toro/oso, sin los 10 mejores días, WF 730/182 entre las 4, DSR con N 859, corr. diaria con la 6.
- Episodios independientes: eventos separados > 24 h. Si la elegida tiene < 100 episodios en IS, no puede ser candidata.

## Movimiento esperado y veredicto
Caída de 0,5-2 % en BTC/ETH en 6-24 h. Episodios IS estimados: k 2 ≈ 300-500, k 3 ≈ 100-200.
Edge solo si bruto ≥ 0,4 %/trade, neto > 0, placebo p ≤ 0,05, WF > 0, sin los 10 mejores días > 0 y OOS > 0; débil si IS > 0 y placebo p ≤ 0,05; si no, refutada.

## No probado antes
7T (tasas a 2 años) y 7U (VIX) usaban series diarias y quedaron refutadas; ninguna ronda usó divisas ni datos de FX de 1 h. Prior bajo.
