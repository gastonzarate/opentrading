# Pre-registro · Investigación familia #19 · Demanda de préstamo on-chain por token → perp (B1-B2)

Escrito antes de mirar precios con esta señal. N global antes: 897 (última fila de contador-intentos.md y de n-vigente-dsr.md, releídas 2026-11-30 08:55 CET). Esta ronda suma 4 → **901**.

## Hipótesis
Pedir prestado un token en Aave/Venus/Compound/Spark es la forma on-chain de ponerse corto (se pide y se vende) o de apalancar. Cuando la demanda de préstamo de un token sube fuerte, la venta de ese préstamo llega al perp en los días siguientes; el dato está on-chain pero no en las pantallas de perps. Dirección declarada: **corto** en los tokens con mayor alza de demanda de préstamo.
Movimiento esperado: −1 a −3 % en 1-2 semanas frente a BTC.

## Datos
- DefiLlama yields: el pool de depósito más grande (TVL actual) por token en aave-v3, aave-v2, compound-v3, spark, radiant-v2, venus-core-pool (selección de count_aave.py, sin BTC/ETH ni stablecoins); serie diaria `/chart/{pool}`: apyBase (tasa de préstamo × utilización), apyReward.
- 35 tokens con perp USDT-M; precios, funding y volumen de `~/.cache/opentrading_round5/allperps_daily.pkl`.
- Señal del día t usable en el índice t+2 (igual que Inv #5/#18).
- Exclusión: token-día con apyReward > 0 no es elegible (loops de farming = demanda sin venta).
- Sesgo conocido: el pool se elige por TVL de hoy (supervivencia); se acepta y se declara.

## Señal
z_t = (Δ7d apyBase_t − media) / desvío de Δ7d en la ventana [t−97, t−7] (≥ 60 obs).

## Variantes (4)
- B1 sección cruzada: los domingos, corto el tercil de mayor z, largo el tercil de menor z, 0,5 de nocional por lado; mínimo 8 tokens. H ∈ {7, 14} días (H 14 rebalancea domingo por medio).
- B2 umbral: z ≥ 2 (episodios del mismo token separados ≥ 7 d) → corto el perp cubierto con β·BTC (β 60 d), 1 de nocional por trade, H ∈ {7, 14} días.

## Reglas de siempre
- 0,14 % RT por pata (B2: 2 patas) + funding real diario. OOS 2026-06-01 → 2026-10-31 sellado: se calcula en la misma corrida y no se usa para elegir.
- Diagnósticos: placebo 200 (B1 permutación de la sección cruzada; B2 fechas al azar por token dentro de sus días elegibles en IS); IS sin las 10 mejores semanas/episodios; mitades del IS; corte pre-2025 / 2025-26; costos ×2; ventana de z ±20 % (78/116); B1: pata corta sola cubierta con β·BTC como control de dirección; walk-forward 730/182 entre las 4; DSR con N 901.
- Edge (CRITERIO.md §2): neto/trade ≥ 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## No probado antes
K1-24 (borrow ETH − stETH) y K4-20 (borrow USDT/USDC − funding) usaron tasas de un solo activo contra funding; K4-22 la stability fee de CDP. Buscado por fuente («yields.llama», «apyBase», «aave», «borrow», «utiliz») en signal-hypotheses.md, busqueda-continua.md y trials_round3_manifest.csv: ninguna usó la demanda de préstamo por token en sección cruzada ni por umbral.
