# Pre-registro ronda 7L · prima de Coinbase (familia 14 de busqueda-continua) — @quant, 2026-11-30

Escrito antes de bajar los datos (solo se comprobó que la API pública de Coinbase da velas 1 h desde 2021 y USDT-USD desde 2021-05).
Código: `r7l_fetch.py`, `r7l_run.py`. N acumulado 739 (tras 7K y la Inv #2 de @investigacion) → **751** (3 hipótesis × 4 variantes = 12 reglas).

## Mecanismo
Coinbase es el mercado spot de compradores en USD de EE. UU. (minoristas con banco local, custodios, ETF, tesorerías).
Ese flujo es lento, de mayor tamaño y no apalancado. El perp de Binance lo mueve el apalancamiento offshore de corto plazo.
Cuando Coinbase cotiza por encima de Binance spot (en USD), hay demanda en USD que todavía no pasó por arbitraje al resto
del mercado. Si los arbitrajistas tienen fricciones (rieles bancarios en USD, horarios), el perp de Binance sigue a la prima en 12-24 h.
La prima de USDT sobre el dólar (USDT-USD de Coinbase) mide lo mismo del lado offshore: USDT por encima de 1 = gente pagando
extra para entrar a exchanges offshore a comprar.

## No probado antes
- 6B X1-X5 comparó perps entre Binance, Bybit, OKX y Hyperliquid (mismo tipo de flujo apalancado); X5 fue lead-lag de ΔP a 1 h.
  Aquí se compara spot en USD de un exchange regulado de EE. UU. contra spot en USDT de Binance, en nivel y cambio a 24 h.
- F3 (ronda 3) usó la base spot-perp de Binance; 7J la base trimestral; 7K la prima COIN-M. S4 (6D) usó flujos diarios de ETF.
- Ninguna ronda 1-9/5A/5C/6B-6D/7E-7K usó Coinbase ni la cotización USDT-USD.

## Datos y alineación
- Coinbase Exchange `products/<C>-USD/candles?granularity=3600` (C ∈ BTC, ETH, SOL, DOGE, XRP; BNB no cotiza en Coinbase) y `USDT-USD`.
- Binance spot `<C>USDT` 1 h (api/v3/klines). Prima P_t = log(CB_t / (USDTUSD_t × BN_t)) con los cierres de la misma vela 1 h.
  Velas sin volumen en Coinbase (XRP deslistado 2021-01 → 2023-07) se tratan como faltantes; un par entra si tiene ≥ 3 años de P antes de 2026-05-31.
- Perp operado: USDT-M, velas 1 h de `hf_lib`. Decisión al cierre de t, ejecución al open de t+1 (`hf_lib.trades_from_signals`).
- 0,14 % RT + funding, Sharpe diario MTM, 1/6 por par. IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir `out/r7l_IS_frozen.json`.

## Hipótesis y variantes (12 reglas)
z(x) = (x − media 720 barras) / desvío 720 barras, causal.
- **P1 · seguir la prima de Coinbase** (pares con Coinbase): z(P) ≥ k → long; z(P) ≤ −k → short. k ∈ {2, 3} × H ∈ {12, 24}.
- **P2 · salto de prima, seguir**: ΔP = P_t − P_{t−24}; z(ΔP) ≥ k → long; ≤ −k → short. k ∈ {2, 3} × H ∈ {12, 24}.
- **P3 · prima de USDT** (6 pares, misma señal para todos): U = log(USDTUSD); z(U) ≥ k → long; z(U) ≤ −k → short. k ∈ {2, 3} × H ∈ {12, 24}.

Una señal con posición abierta en el par no abre otra. Elección: mejor Sharpe diario IS de cada hipótesis. WF 730/182 como 7G-7K.

## Controles (no suman a N)
- Placebo de tiempo: señales de la elegida corridas circularmente 7-180 días (50 réplicas, semilla 20261130); p = fracción con Sharpe IS ≥ real.
- ±20 % de k y H; costos ×2; mitades del IS; toro/oso (BTC vs SMA200 diaria); correlación diaria con la 6.

## Veredicto
edge = CRITERIO §5.1 completo (≥ 100 trades, SR IS ≥ 1, WF ≥ 0,5, DSR ≥ 0,90 con N 751, costos ×2 > 0, ±20 % sin cambio de signo) y placebo p < 0,05.
débil = SR IS > 0, WF > 0 y placebo p < 0,10 sin llegar a edge. Si no, refutada.
