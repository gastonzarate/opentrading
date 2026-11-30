# Pre-registro · Investigación familia #20 · Fees de gas por cadena → token nativo (G1)

Escrito antes de mirar precios con esta señal. N global antes: 901 (última fila de contador-intentos.md y de n-vigente-dsr.md, releídas 2026-11-30 08:58 CET, tras Inv #19). Esta ronda suma 4 → **905**.

## Hipótesis
G1: el gas se paga en el token nativo, así que más uso de una cadena obliga a comprarlo (y en ETH/BNB se quema). El dato diario de fees está on-chain y en DefiLlama, no en las pantallas de perps. Las cadenas cuyo uso crece más que su actividad de trading en el perp rinden más la semana siguiente.
Movimiento esperado: 1-2 % por semana de diferencia bruta entre grupos.

## Datos
- DefiLlama `api.llama.fi/summary/fees/{cadena}?dataType=dailyFees` (USD diario, gratis), 34 cadenas de count_chainfees.py; incluida desde ≥ 120 días de serie.
- Cadena → perp USDT-M: el mapa CH de count_chainfees.py (Polygon = MATIC→POL empalmado; Fantom = FTM y Sonic = S, empalmados como en Inv #18).
- Precios, funding y volumen: `~/.cache/opentrading_round5/allperps_daily.pkl`. Dato del día t usable en el índice t+2.

## Señal (residuo frente al volumen del perp, para no premiar fees que suben solo porque sube el precio del token)
G1_t = log(Σ fees L d / Σ fees L d previos) − log(Σ qvol perp L d / Σ qvol perp L d previos).
Rebalanceo los domingos al cierre: largo el grupo de mayor señal, corto el de menor, 0,5 de nocional por lado, mínimo 8 cadenas.
Variantes (4): L ∈ {7, 28} × grupo ∈ {quintil, tercil}.

## Reglas de siempre
- 0,14 % RT por pata + funding real diario. OOS 2026-06-01 → 2026-10-31 sellado.
- Diagnósticos (idénticos a Inv #18): placebo 200 permutaciones; sin las 10 mejores semanas; mitades; corte pre-2025 / 2025-26; costos ×2; L ±20 %; pata larga sola cubierta con β·BTC; walk-forward 730/182; DSR con N 905; correlación de rangos con F1 (TVL − precio) y con S1 (stablecoins) — si > 0,5 con alguna, se cierra como repetida.
- Edge (CRITERIO.md §2): neto/trade ≥ 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## No probado antes
Inv #5 F2 usó fees por protocolo DeFi (no por cadena), F1 TVL por cadena, «Blockspace condensation» (ronda 4d) la concentración del gas por contrato solo en Ethereum. Buscado «summary/fees», «chain fees», «gas» en signal-hypotheses.md y busqueda-continua.md.
