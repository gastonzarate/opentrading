# PREREG 8C · prima coreana (Upbit KRW vs Binance USDT) → perps USDT-M (familia 36) · @quant · 2026-11-30

Escrito y commiteado antes de bajar o mirar ningún precio de Upbit (la descarga, `r8c_fetch.py`, solo trae datos). N global 867 → 873 (6 variantes), releído en contador-intentos.md a las 06:34 UTC.

## Mecanismo (flujo forzado, retraso de información)
Corea limita la salida de capital: los minoristas coreanos compran en Upbit en wones y la prima frente al precio global queda abierta horas o días. Dos lecturas opuestas, las dos declaradas:
- Cierre por arbitraje: quien puede, compra en Binance, transfiere y vende en Upbit → presión compradora en el precio global de esa moneda (K2 largo).
- Euforia minorista que se deshace: la prima alta marca compras tardías; la moneda cae en todos lados (K1, K2 corto).

## Datos
- Upbit: velas de 1 h KRW-BTC, KRW-ETH, KRW-XRP, KRW-DOGE (API pública, desde 2021-06-01). SOL sin historia suficiente en 2021, BNB no cotiza en Upbit.
- KRW/USD: FRED DEXKOUS diario (mediodía de Nueva York); se usa el valor del día hábil anterior (publicado antes de la barra) para no mirar el futuro.
- Binance: velas de 1 h de los perps (las mismas de 7Q/8B) y funding real.
- Prima de la moneda i en la barra t: P_i,t = close_Upbit / (FX_{d−1} · close_Binance) − 1. La señal se mide con barras cerradas y se entra en la apertura de la siguiente.

## Reglas y variantes declaradas (6)
- **K1 · prima de mercado sube (corto BTC/ETH):** ΔP_BTC en 24 h ≥ k pp → corto BTCUSDT y ETHUSDT, salida a 24 h. k ∈ {1,5; 3}. (2 variantes)
- **K2 · prima propia (cubierta con BTC):** R_i,t = P_i,t − P_BTC,t (no depende del tipo de cambio), i ∈ {ETH, XRP, DOGE}. Evento: R_i,t − mediana(R_i, 168 h previas) ≥ k pp. Posición en el perp de i y la contraria en BTCUSDT por igual nocional, salida a 24 h. Lado ∈ {largo, corto} × k ∈ {2; 4}. (4 variantes)
- Una posición por par a la vez; costo 0,14 % ida y vuelta por pata + funding real.
- Se elige la mejor de las 6 por Sharpe diario IS.

## Períodos y controles
- IS 2021-06-01 → 2026-05-31. OOS desde 2026-06-01 sellado: se calcula después de escribir `out/r8c_IS_frozen.json`.
- Placebo de tiempo (corrimiento circular 7-180 días de los eventos, 50 réplicas), ±20 % de k y H, costos ×2, mitades, toro/oso (BTC vs SMA200), sin los 10 mejores días, WF 730/182 entre las 6, DSR con N 873, corr. diaria con la 6.
- Episodios independientes: eventos separados > 24 h (por moneda en K2). Si la elegida tiene < 100 episodios en IS, no puede ser candidata.

## Movimiento esperado y veredicto
0,5-2 % en 24 h. Episodios IS estimados: K1 k 1,5 ≈ 150-300, k 3 ≈ 50-120; K2 k 2 ≈ 150-300, k 4 ≈ 60-120.
Edge solo si bruto ≥ 0,4 %/trade (3 × costo), neto > 0, placebo p ≤ 0,05, WF > 0, sin los 10 mejores días > 0 y OOS > 0; débil si IS > 0 y placebo p ≤ 0,05; si no, refutada.

## No probado antes
7L/7M (prima de Coinbase en USD), 7W y familia 32 (avisos de Upbit), familia 15 (cerrada sin datos por KRW-USDT). Ni signal-hypotheses.md, ni busqueda-continua.md, ni el manifiesto de 342 variantes de la ronda 3 tienen prima coreana. No toca funding ni la 6.
