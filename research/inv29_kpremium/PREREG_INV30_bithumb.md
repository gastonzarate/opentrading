# Pre-registro · Investigación familia #30 · Listados KRW de Bithumb de monedas con perp USDT-M → perp cubierto con β·BTC (BL1)

Escrito el 2026-12-01 00:50 CET antes de mirar retornos con esta señal. N global antes: 957 (última fila de contador-intentos.md, releída 00:49). Esta ronda suma 4 → **961**.

## Hipótesis
Mismo mecanismo que 7W Upbit-seguir (débil: 97 episodios, placebo p 0,02, sin los 10 mejores −2,86 %), en otra plaza: un listado KRW abre una puerta nueva de demanda minorista coreana con control de capitales; los arbitrajistas compran la moneda fuera (Binance) para depositarla en Bithumb y el precio global sigue subiendo después del día del listado (**seguir, +1**). Lectura opuesta declarada: el salto del día del listado se deshace (**revertir, −1**). Es una prueba independiente del mecanismo (otros eventos), no una variante sobre los datos de 7W. Movimiento esperado: 1-3 % frente a BTC en 1-3 días.

## Datos y conteo (count_bithumb_listings.py, data/bithumb_count.json, sin retornos)
- Fecha de listado = primer día con vela diaria KRW en Bithumb (API pública v1 candles/months → candles/days). Solo mercados KRW vivos hoy (los deslistados faltan: sesgo de supervivencia, se declara).
- Perp USDT-M de Binance con cierre ≥ 7 d antes del listado. Se excluyen los listados con primer día de Upbit KRW a ± 3 d (para no repetir 7W).
- Episodios IS 2020-01 → 2026-05: **151** en 139 días distintos (2020: 6, 2021: 18, 2022: 6, 2023: 29, 2024: 33, 2025: 47, 2026: 12); OOS (desde 2026-06-01): 28.
- Perp: allperps_daily (cierre de la vela diaria de Binance = 00:00 UTC del día siguiente).

## Señal y trade
Entrada al **cierre del día UTC del listado** (d; el listado ocurre dentro de d, así que se conoce al cierre). Salida H días después. Trade: lado × (perp_i − β_i·BTC), β 60 d desplazado un día, 0,1 del capital por trade en la serie diaria.

## Variantes (4)
lado ∈ {+1 seguir; −1 revertir} × H ∈ {1; 3} días.

## Reglas de siempre
- 0,14 % RT por pata (costo × (1 + |β|)) + funding real diario. OOS 2026-06-01 → 2026-10-31 sellado, se calcula en la misma corrida y no se usa para elegir.
- Controles que no suman a N: H 2; entrada al cierre de d+1; costos ×2; placebo 200 (mismo token, misma cantidad, fechas al azar entre sus días IS con perp); IS sin los 10 mejores; mitades; pre-2025 / 2025-26; BTC sobre/bajo SMA200; walk-forward 730/182 entre las 4; DSR con N 961; ops/semana.
- Edge (CRITERIO.md §2): neto/trade > 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## No probado antes
«Bithumb» no aparece en signal-hypotheses.md, busqueda-continua.md (salvo esta familia), memory/aprendizajes ni contador-intentos. 7W/A4 usaron listados de Upbit KRW y spot Binance; A5/familia 13 Coinbase.
