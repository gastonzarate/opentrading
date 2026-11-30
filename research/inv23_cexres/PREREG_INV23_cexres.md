# Pre-registro · Investigación familia #23 (T-69) · Flujo neto a wallets de exchanges por token (CX1)

Escrito antes de mirar precios con esta señal. N global antes: 913 (última fila de contador-intentos.md y n-vigente-dsr.md, releídas 2026-11-30 09:38 CET, tras Inv #22b). Esta ronda suma 4 → **917**.

## Hipótesis
CX1: quien deposita un token en un exchange centralizado casi siempre lo hace para venderlo (receptores de desbloqueos, fondos, mineros/validadores, tesorerías); quien lo retira lo saca del float vendible. El saldo diario de las wallets publicadas por los exchanges (prueba de reservas) está on-chain y en DefiLlama, no en las pantallas de perps, y la venta del depósito se ejecuta con días de demora (flujo forzado + retraso de información). Los tokens con más entradas netas a exchanges (en unidades del token) rinden menos la semana siguiente; los de salidas netas, más.
Movimiento esperado: 1-2 % por semana de diferencia bruta entre grupos.

## Episodios IS contados (count_cexres.py)
DefiLlama `api.llama.fi/protocol/{cex}` campo `tokens` (saldo diario en unidades por token, historia desde 2022-11) de 9 exchanges: binance-cex, okx, bybit, bitfinex, bitget, kucoin, gate, htx, crypto-com, sumados por token. 214 tokens con perp USDT-M de Binance y ≥ 200 días de saldos en IS. Episodios (token, día) con |z| ≥ 2 del flujo de 7 d frente a su historia de 90 d, separados ≥ 7 d, sin saltos de etiquetado: **1.869** en IS (2023: 261, 2024: 397, 2025: 759, 2026 hasta mayo: 452), 719 días distintos, 165 tokens; 985 entradas y 884 salidas. Sección cruzada: 171 semanas IS con ≥ 8 tokens (desde 2023-02-20, mediana 68 tokens). Pasa el umbral de 100. Riesgo declarado: 65 % de los episodios en 2025-26.

## Datos
- Copias de DefiLlama en research/inv23_cexres/data (fuera de git por tamaño; se regeneran con count_cexres.py). Series por token en ~/.cache/opentrading_inv18/data/cexres.
- Limpieza fijada antes de correr: un cambio de 1 día > 40 % del saldo se toma como alta/baja de direcciones en DefiLlama (no flujo de clientes) y se anula (Δlog = 0 ese día). Stablecoins fuera. Universo: todo token con ≥ 200 días de saldos y perp USDT-M (467 símbolos), elegible desde 120 días de serie.
- Precios, funding y volumen: `~/.cache/opentrading_round5/allperps_daily.pkl`. Dato del día t usable en el índice t+2.
- Sesgo conocido: DefiLlama recalcula la historia con la lista actual de direcciones (los saldos pasados son on-chain reales, pero direcciones que el exchange dejó de usar antes de ser etiquetadas no están). No hay look-ahead de precio.

## Señal
CX1_t = −log(U_t / U_{t−L}), U = saldo agregado en unidades del token (signo: entradas → corto).
Rebalanceo los domingos al cierre: largo el grupo de mayor señal (más salidas), corto el de menor, 0,5 de nocional por lado, mínimo 8 tokens. Variantes (4): L ∈ {7, 28} × grupo ∈ {quintil, tercil}. Runner idéntico a Inv #18/#20/#22b (run_inv18_stbl.py).

## Reglas de siempre
- 0,14 % RT por pata + funding real diario. OOS 2026-06-01 → 2026-10-31 sellado.
- Diagnósticos: placebo 200 permutaciones; sin las 10 mejores semanas; mitades; corte pre-2025 / 2025-26; costos ×2; L ±20 %; pata larga sola cubierta con β·BTC; walk-forward 730/182; DSR con N 917; correlación de rangos con F1 (TVL − precio) y con LS1 (liquid staking) — si > 0,5 con alguna, se cierra como repetida.
- Edge (CRITERIO.md §2): neto/trade ≥ 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## No probado antes
Buscado «netflow», «reservas», «exchange flow», «binance-cex», «inflows» en signal-hypotheses.md, busqueda-continua.md y el manifiesto de 342 variantes de la ronda 3: Whale flows (Tier B, 2026-07-21) fue netflow de ETH a ~20 wallets por BigQuery, un solo activo en serie temporal (refutado); «Proof-of-Reserves Sawtooth» quedó data-gated porque se creyó que DefiLlama daba solo el saldo actual (falso: `tokens` trae historia diaria desde 2022-11); la propuesta 22-23 de T-69 la había dejado sin datos por la misma razón. Ninguna ronda usó saldos de exchanges por token en sección cruzada.
