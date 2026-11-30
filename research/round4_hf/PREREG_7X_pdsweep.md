# PREREG 7X · barrido fallido del máximo/mínimo del día anterior (familia 31, T-56) · @quant · 2026-11-30

Escrito y commiteado antes de correr `r7x_run.py`. N global 839 → 843 (4 variantes).

## Mecanismo (flujo forzado)
Sobre el máximo del día UTC anterior (PDH) se juntan stops de cortos y órdenes de compra por ruptura; bajo el mínimo (PDL), stops de largos.
Cuando el precio perfora el nivel, esos stops se ejecutan a mercado (flujo forzado sin información). Si la barra de 1 h cierra de nuevo
del lado de adentro, el flujo se agotó sin que entre demanda nueva y el precio vuelve hacia el rango del día anterior.

## Regla
- Barras de 1 h, 6 pares (BTC, ETH, SOL, BNB, XRP, DOGE USDT-M). PDH/PDL = máximo/mínimo del día UTC anterior (datos cerrados).
- Corto al cierre de la barra t si high_t ≥ PDH·(1+e) y close_t < PDH; largo si low_t ≤ PDL·(1−e) y close_t > PDL. Solo la primera señal de cada lado por par y día.
- Entrada en la apertura de la barra siguiente, salida a H horas. Una posición por par. Costo 0,14 % ida y vuelta + funding real.

## Variantes declaradas (4)
(e, H) ∈ {(0, 6), (0, 24), (0,5 %, 6), (0,5 %, 24)}. Se elige por Sharpe diario IS.

## Períodos y controles
- IS 2021-06-01 → 2026-05-31. OOS desde 2026-06-01 sellado: se calcula después de escribir `out/r7x_IS_frozen.json`.
- Placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), ±20 % de e y H, costos ×2, mitades, toro/oso, sin los 10 mejores días, WF 730/182 entre las 4, DSR con N 843, corr. diaria con la 6.
- Episodios independientes: señales separadas > 4 h entre todos los pares.

## Movimiento esperado y filtros de diseño
Vuelta de 0,5-1,5 % hacia el rango anterior en 6-24 h. Episodios IS estimados: 6 pares × ~2 señales/semana × 260 semanas ≈ 2.500 trades, > 1.000 episodios.
Veredicto: edge solo si bruto ≥ 0,4 %/trade, neto > 0, placebo p ≤ 0,05, WF > 0, sin los 10 mejores días > 0 y OOS > 0; débil si IS > 0 y placebo p ≤ 0,05; si no, refutada.

## No probado antes
H15 (ronda 4) fue Donchian de 20 días a favor de la ruptura; V1 (7Q) ruptura tras compresión de 4 h; G1-G4 (7G) números redondos; el manifiesto de 342 variantes de la ronda 3 no tiene rangos del día anterior. Ninguna ronda operó en contra la perforación fallida del máximo/mínimo del día previo.
