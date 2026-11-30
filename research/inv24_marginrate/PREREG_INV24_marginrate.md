# Pre-registro · Investigación familia #24 · Tasa de préstamo de margen de Binance por token → perp (MR1-MR2)

Escrito el 2026-11-30 11:55 CET antes de mirar precios o retornos con esta señal. N global antes: 917 (última fila de contador-intentos.md y n-vigente-dsr.md). Esta ronda suma 4 → **921**.

## Hipótesis
En Binance la única forma de ponerse corto en spot es pedir el token prestado en margen cruzado. La tasa flotante (Binance la recalcula cada hora según la utilización del pool) sube cuando crece la demanda de préstamo: cortos de spot y coberturas que todavía están vendiendo. Esa venta llega al perp en los días siguientes, y el dato está en la página de tasas de margen, no en las pantallas de perps. Dirección declarada: **corto** en los tokens con mayor alza de tasa.
Movimiento esperado: −1 a −3 % en 1-2 semanas frente a BTC.

## Datos
- Endpoint público `https://www.binance.com/bapi/margin/v1/public/margin/vip/spec/history-interest-rate` (VIP 0, sin key), desde 2021-01-01; `fetch_marginrate.py` guarda cada cambio de tasa (timestamp, dailyInterestRate).
- Serie diaria = media de la tasa vigente hora por hora (la tasa se mantiene hasta el próximo cambio).
- Universo: los 150 perps USDT-M de mayor volumen mediano con historia antes de 2025-06-01 (allperps_daily.pkl), activo de margen = base sin prefijo 1000/10000/1000000; se excluyen BTC y stablecoins (BTC es la pata de cobertura). Sesgo conocido: el universo se elige con volumen hasta 2026-05 (incluye supervivencia); se declara.
- Precios, funding y volumen de `~/.cache/opentrading_round5/allperps_daily.pkl`. Señal del día t usable en el índice t+2 (igual que Inv #19).
- 2021-2022: Binance usaba tasas por tramos fijos (cambios discretos); se mantiene en IS y se reporta el corte pre-2023 / 2023-26.

## Señal
z_t = (Δ7d log(tasa)_t − media) / desvío de Δ7d log(tasa) en la ventana [t−97, t−7] (≥ 60 obs).

## Variantes (4)
- MR1 sección cruzada: los domingos, corto el tercil de mayor z, largo el tercil de menor z, 0,5 de nocional por lado; mínimo 8 tokens. H ∈ {7, 14} días.
- MR2 umbral: z ≥ 2 (episodios del mismo token separados ≥ 7 d) → corto el perp cubierto con β·BTC (β 60 d), 1 de nocional por trade, H ∈ {7, 14} días.

## Reglas de siempre
- 0,14 % RT por pata (MR2: 2 patas) + funding real diario. OOS 2026-06-01 → 2026-10-31 sellado: se calcula en la misma corrida y no se usa para elegir.
- Diagnósticos: placebo 200 (MR1 permutación de la sección cruzada; MR2 fechas al azar por token dentro de sus días elegibles en IS); IS sin los 10 mejores; mitades del IS; cortes pre-2023 / 2023-24 / 2025-26; costos ×2; ventana de z ±20 % (78/116); MR1: pata corta sola cubierta con β·BTC; walk-forward 730/182 entre las 4; DSR con N 921.
- Repetición: correlación de rangos semanal de z con la señal B2 de Inv #19 (Aave/Venus) en los tokens comunes. Si es > 0,5, se cierra por repetida y no se juzga.
- Edge (CRITERIO.md §2): neto/trade ≥ 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## Conteo previo (sin retornos)
Con los primeros 18 tokens bajados: 222 episodios MR2 en IS (2021: 4, 2022: 10, 2023: 44, 2024: 57, 2025: 73, 2026: 34), 30 en OOS, 187 semanas con ≥ 8 tokens. El conteo completo queda en data/count.json (count_marginrate.py).

## No probado antes
Buscado «margin interest», «interestRate», «history-interest-rate», «borrow» en signal-hypotheses.md, busqueda-continua.md y trials_round3_manifest.csv: K1-24 y K4-20 usaron tasas de Aave v3 de ETH/USDT/USDC contra funding (un activo); B1-B2 (Inv #19) la utilización on-chain de Aave/Venus en 35 tokens. Ninguna usó la tasa de margen de Binance.
