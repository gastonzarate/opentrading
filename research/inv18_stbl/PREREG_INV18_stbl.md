# Pre-registro · Investigación familia #18 · Stablecoins circulantes por cadena → token nativo (S1)

Escrito antes de mirar precios con esta señal. N global antes: 893 (última fila de contador-intentos.md, 2026-11-30 08:44 CET). Esta ronda suma 4 → **897**.

## Hipótesis
S1: los dólares que se emiten o se puentean a una cadena son capital que llega para operar ahí (gas, colateral, compras del ecosistema). El dato está on-chain el mismo día, pero no en las pantallas de perps; la compra del token nativo llega con días de demora. Las cadenas con mayor flujo de stablecoins en L días rinden más que las de menor flujo la semana siguiente.
Movimiento esperado: 1-3 % por semana de diferencia bruta entre grupos (≥ 0,4 %/trade para pagar 0,14 % RT por pata).

## Datos
- DefiLlama `stablecoins.llama.fi/stablecoincharts/{cadena}`, `totalCirculatingUSD.peggedUSD` diario (gratis). Cadena incluida desde que pasa 50 M USD y tiene ≥ 120 días de serie.
- Cadenas → perp USDT-M: Ethereum ETH, Solana SOL, BSC BNB, Tron TRX, Avalanche AVAX, Arbitrum ARB, Polygon MATIC→POL (empalme), OP Mainnet OP, Aptos APT, Sui SUI, TON TON, Near NEAR, Sei SEI, Fantom FTM, Sonic S, Cardano ADA, Algorand ALGO, Stellar XLM, XRPL XRP, Celo CELO, Mantle MNT, Kava KAVA, Hedera HBAR, Injective INJ, Starknet STRK, zkSync Era ZK, Hyperliquid L1 HYPE, Berachain BERA.
- Precios, funding y volumen: `~/.cache/opentrading_round5/allperps_daily.pkl` (mismo de Inv #5).
- Conteo previo (count_stbl.py): 653 episodios cadena-día |z| ≥ 2 en IS, 226 semanas IS con ≥ 8 cadenas.

## Regla (idéntica en forma a Inv #5 F1 para que la comparación sea directa)
Señal = log(stable_t / stable_{t−L}). Dato del día t usable en el índice t+2. Rebalanceo los domingos al cierre: largo el grupo de mayor señal, corto el de menor, 0,5 de nocional por lado repartido en partes iguales; mínimo 8 cadenas.
Variantes (4): L ∈ {7, 28} × grupo ∈ {quintil, tercil}.

## Reglas de siempre
- 0,14 % RT por pata + funding real diario. OOS 2026-06-01 → 2026-10-31 sellado (se calcula en la misma corrida y no se usa para elegir).
- Diagnósticos: placebo 200 permutaciones de la sección cruzada; IS sin las 10 mejores semanas; mitades del IS; corte pre-2025 / 2025-26; costos ×2; L ±20 %; pata larga sola cubierta con β·BTC (β 60 d) como control de dirección; walk-forward 730/182; DSR con N 897.
- Repetición con F1: correlación de rangos media semanal entre S1 y F1 (TVL − precio, misma L). Si > 0,5, S1 se cierra como repetida de F1 sea cual sea el resultado.
- Edge (CRITERIO.md §2): neto/trade ≥ 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## No probado antes
4d «Stablecoin Supply Flow → BTC» usó la oferta total contra BTC; L4 el balance de la tesorería de Tether; 5B stablecoins hacia exchanges; Inv #5 F1 el TVL por cadena (historicalChainTvl). Ninguna usó la serie por cadena ni la sección cruzada de tokens nativos (buscado en signal-hypotheses.md, busqueda-continua.md y trials_round3_manifest.csv por «stable», «chain», «defillama»).
