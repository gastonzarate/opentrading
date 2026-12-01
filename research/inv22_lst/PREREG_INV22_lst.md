# Pre-registro · Investigación familia #22 (reemplazo) · Flujo neto a liquid staking por token (LS1)

Escrito antes de mirar precios con esta señal. N global antes: 909 (última fila de contador-intentos.md y n-vigente-dsr.md, releídas 2026-11-30 09:25 CET, tras Inv #21 y el descarte de la 22 original). Esta ronda suma 4 → **913**.

## Hipótesis
LS1: depositar un token nativo en un protocolo de liquid staking (Lido, Jito, Marinade, Benqi, Stader, Lista, Tonstakers, Kinetiq, Stride…) lo saca del float líquido; retirar inicia una cola de desbloqueo (2 d en SOL, 14-28 d en AVAX/ATOM/DOT, días en ETH) que termina en venta. El dato diario está en DefiLlama y no en las pantallas de perps. Los tokens con más entradas netas en unidades del token rinden más la semana siguiente; los de salidas netas, menos.
Movimiento esperado: 1-2 % por semana de diferencia bruta entre grupos.

## Episodios IS contados (count_lst.py)
303 protocolos de categoría «Liquid Staking» de DefiLlama (vivos y muertos), sumados por cadena → token nativo; token incluido desde el día en que su TVL LST ≥ 5 M USD y tiene perp USDT-M en Binance. 29 tokens; 215 semanas IS con ≥ 8 tokens (desde 2022-04-18; 2022: 37, 2023: 52, 2024: 53, 2025: 52, 2026: 21).

## Datos
- DefiLlama `api.llama.fi/protocol/{slug}` chainTvls[cadena].tvl (USD diario, gratis); copias en research/inv22_lst/data, series por token en ~/.cache/opentrading_inv18/data/lst.
- Precios, funding y volumen: `~/.cache/opentrading_round5/allperps_daily.pkl`. Dato del día t usable en el índice t+2.

## Señal
LS1_t = log(TVL_LST t / TVL_LST t−L) − log(P t / P t−L) = crecimiento de las unidades del token en staking líquido.
Rebalanceo los domingos al cierre: largo el grupo de mayor señal, corto el de menor, 0,5 de nocional por lado, mínimo 8 tokens, ≥ 120 días de serie.
Variantes (4): L ∈ {7, 28} × grupo ∈ {quintil, tercil}. Runner idéntico a Inv #18/#20 (run_inv18_stbl.py).

## Reglas de siempre
- 0,14 % RT por pata + funding real diario. OOS 2026-06-01 → 2026-10-31 sellado.
- Diagnósticos: placebo 200 permutaciones; sin las 10 mejores semanas; mitades; corte pre-2025 / 2025-26; costos ×2; L ±20 %; pata larga sola cubierta con β·BTC; walk-forward 730/182; DSR con N 913; correlación de rangos con F1 (TVL − precio por cadena) y con S1 (stablecoins) — si > 0,5 con alguna, se cierra como repetida.
- Edge (CRITERIO.md §2): neto/trade ≥ 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## No probado antes
Buscado «staking», «liquid staking», «Lido», «Jito», «LST» en signal-hypotheses.md, busqueda-continua.md y el manifiesto de la ronda 3: L3 fue la cola de validadores de ETH (un solo activo; entrada refutada, salida sin datos); F1 TVL por cadena (DefiLlama excluye liquid staking del TVL de cadena por defecto); S1 stablecoins; G1 fees. Ninguna usó el staking líquido por token en sección cruzada.
