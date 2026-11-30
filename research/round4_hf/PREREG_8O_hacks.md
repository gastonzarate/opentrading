# Pre-registro 8O · hackeos grandes de protocolos → corto en el token de la cadena (familia 56, @quant)

Escrito el 2026-11-30 18:45 CET antes de calcular la señal o mirar retornos. N global antes: 953 (contador-intentos.md, fila 8N); esta ronda suma 4 → 957.

**Filtro de familias 54-56 (fuera de «reversión de precio intradía»).**
- 54 · avisos de Launchpool / Megadrop / Launchpad de Binance → largo BNB (demanda forzada de BNB para hacer staking). Descartada por diseño, +0: en el IS 2021-06-01 → 2026-05-31 el catálogo 48 de la CMS de Binance (2.306 avisos, `data_8o/cms48.json`) tiene 97 avisos de esos tipos en 85 fechas distintas, unos 70 eventos (una venta de Launchpad trae 2-3 avisos). Son menos de 100 trades y 0,27 ops/sem; los HODLer Airdrops (64) son retroactivos, sin flujo forzado, y no se pueden sumar sin cambiar de mecanismo. Solo se contaron títulos y fechas, sin precios.
- 55 · picos de fees de Bitcoin (mempool.space) → corto BTC. Descartada por diseño, +0: la historia gratis es diaria antes de 2023-11 y de 12 h después (`/api/v1/mining/blocks/fee-rates/{3y,all}`), un solo par, y desde 2023 los picos los causan inscripciones (Ordinals/Runes), no depósitos de pánico a exchanges, así que el signo no tiene mecanismo. La fuente diaria de fees por cadena ya cayó en Inv #20.
- 56 · hackeos de protocolos → esta ronda.

**Mecanismo.** Tras un hackeo grande el atacante vende lo robado (tokens del protocolo, stablecoins congelables, tokens puenteados) y la noticia castiga la confianza en el ecosistema de la cadena; el token nativo de esa cadena (ETH en Ethereum y sus L2, BNB en BSC, SOL en Solana, BTC en Bitcoin) sufriría venta en 1-3 días. Riesgo conocido del signo: en Ethereum el atacante suele cambiar lo robado a ETH para lavarlo (compra de ETH); por eso la regla es corto sin variantes de lado y el veredicto decide.

**No probado antes.** El log no tiene «hack» ni «robo» en ninguna ronda; F4/Inv #2 (unlocks), 7V (deslistados) e Inv #7 (gobernanza) son otros eventos con fecha.

**Datos.** DefiLlama `https://api.llama.fi/hacks` (gratis, 1.381 incidentes, `data_8o/hacks.json`, bajado 2026-11-30): fecha del incidente con resolución de día (todas a 00:00 UTC), monto en USD, cadenas. Cadena = primera de la lista; mapa Ethereum/Arbitrum/Optimism/Base → ETH, BSC → BNB, Solana → SOL, Bitcoin → BTC; el resto se ignora. El dataset no es point-in-time (los montos se corrigen después); se acepta y se anota como riesgo. Velas 1 h de Binance USDT-M (caché r7p) y funding real. IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir `out/r8o_IS_frozen.json`.

Conteo de eventos en el IS (solo fechas y montos, sin precios): monto ≥ 5 M USD: 157 (ETH 124, BNB 14, SOL 13, BTC 6); ≥ 20 M USD: 74.

**Señal.** Incidente con fecha D y monto ≥ A → corto en el perp del token de su cadena, entrada en la apertura de D+1 00:00 UTC (el día D ya cerró; evita usar la hora del incidente que no está en los datos), salida por tiempo a H horas. ETH, BNB y SOL cubiertos con β·BTC (β de 720 barras 1 h causales, misma regla que 8L); BTC sin cobertura. Una posición por token; un evento con posición abierta en ese token se ignora.

**Variantes (4, todas suman a N).** A ∈ {5 M; 10 M} USD × H ∈ {24; 72} h. Elección por Sharpe diario IS. Con A 10 M se espera menos de 100 trades: si la elegida no llega a 100, no es candidata.

**Controles (no suman a N).** ±20 % de H, costos ×2, sin cobertura, placebo de tiempo (50 corrimientos de la fecha de ±5-60 días), mitades, toro/oso (BTC vs SMA200), sin los 10 mejores días, WF 730/182, DSR con N 957, corr. diaria con la 6 (`exploit6_daily_returns.csv`), diagnóstico por cadena.

**Costos.** 0,14 % ida y vuelta por pata (la cobertura paga su propia pata) + funding real.

**Veredicto.** Mismo umbral que 8J: edge solo si ≥ 100 trades IS, neto ≥ 3 × 0,14 % por trade, SR IS ≥ 1, placebo p ≤ 0,05, WF > 0, ambas mitades positivas, sin top-10 positivo, ±20 % sin cambio de signo y DSR ≥ 0,90; débil si gana en IS pero falla alguno; refutada si el neto por trade o el SR IS ≤ 0 o el placebo gana igual.
