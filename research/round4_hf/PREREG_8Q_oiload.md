# Ronda 8Q · carga de OI con precio quieto → seguir la primera ruptura del rango de 24 h (@quant, familia 61, ronda 20, T-74) — registro previo

Escrito el 2026-12-01 ~01:00 Europe/Madrid, **antes de correr retornos**. Datos en caché: metrics 5 m de Binance (`sum_open_interest`, r5a) y klines 15 m → 1 h (hf_lib). 6 pares USDT-M, IS 2021-06-01 → 2026-05-31, OOS desde 2026-06-01 sellado hasta escribir `out/r8q_IS_frozen.json`.

Presupuesto: 1 hipótesis × 4 variantes. Contador releído al escribir: 961 → **965**.

## Mecanismo (flujo forzado)
OI nuevo que entra mientras el precio no se mueve deja stops y precios de liquidación a ambos lados de un rango estrecho. La primera ruptura liquida al lado perdedor y la cascada empuja en el sentido de la ruptura. Movimiento esperado 1-3 %. Se diferencia de 7Q (compresión sin OI), 7O (OI después del salto) y M7 (caída de OI).

## Señal (barra 1 h, datos cerrados)
- dOI24 = log(OI_t / OI_{t−24}); zOI = z de dOI24 con media y desvío de 720 h.
- ret24 = log(C_t / C_{t−24}); σ24 = desvío de ret24 en 720 h.
- Setup en t si zOI ≥ k y |ret24| ≤ 0,5·σ24. Rango = máximo/mínimo de las 24 barras hasta t. Un setup nuevo por par solo 24 h después del anterior.
- En las 24 barras siguientes al setup, la primera barra que cierra sobre el máximo → largo; bajo el mínimo → corto. Entrada a la apertura de la barra siguiente, salida a H h. 1/6 de capital por par. Costo 0,14 % RT + funding real.

## Variantes (4)
k {1,5; 2} × H {12; 24} h.

## Filtro de repetida (antes de mirar retornos)
Jaccard de (par, día UTC) de entradas de la variante k 2, H 24 contra las entradas de 7Q elegida (q 0,10, H 24 h, 4 h). Si ≥ 0,5 → cerrada por repetida (las 4 variantes cuentan igual en N). Se informan también los días independientes (días UTC distintos con al menos una entrada) de k 1,5 y k 2.

## Reglas
Elige por Sharpe diario IS. Controles que no suman a N: ±20 % de k y H, placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), costos ×2, mitades, pre-2025 / 2025-26, toro/oso BTC SMA200, IS sin los 10 mejores días, WF 730/182 entre las 4, corr. diaria con la 6 y con F1 (`out/daily_8_F1.csv`), DSR con N 965. Edge exige neto/trade ≥ 0,42 % o §5.1 de CRITERIO.md, ≥ 100 trades, placebo p < 0,05.
