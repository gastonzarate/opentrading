# Pre-registro ronda 7J · base de los trimestrales USDT-M de Binance (familia 12 de busqueda-continua, T-50) — @quant, 2026-11-30

Escrito antes de mirar señales o resultados (solo se comprobó que data.binance.vision tiene klines 1 h de BTCUSDT_/ETHUSDT_AAMMDD desde 2021).
Código: `r7j_fetch.py` (datos), `r7j_run.py` (corrida). N acumulado 703 (tras 7I) → **715** (3 hipótesis × 4 variantes = 12 reglas).

## Mecanismo
La prima del trimestral la fijan traders de base lentos (cash-and-carry a plazo fijo, fondos que no operan perpetuos). Esa prima
se ajusta con retraso a la demanda apalancada que el perp ya refleja en su funding, o la adelanta cuando el comprador lento trae
información. Un desvío extremo de la base, una brecha entre la base trimestral y el carry del perp, o un salto de la base
anticiparían la dirección del perp en 12-24 h.

## No probado antes
F3 (ronda 5.5a de @investigacion) usó la base spot-perp (premiumIndexKlines, 1 d) y quedó refutada: contrarian con IC ~0,05,
permutación p = 0,066/0,17, efecto solo en 2020-22; carry-unwind con signo invertido. D5 (6D) usó la term structure de IV de Deribit.
Ninguna ronda usó la curva de futuros con vencimiento de Binance. @investigacion confirmó (2026-11-30) que no hay solapamiento con su cola.

## Cruce con la 6
Ninguna regla opera el cobro de funding: las entradas dependen solo de la base, sin ventana alrededor de 00/08/16 UTC.
Igual se reporta la correlación diaria con la 6 (`exploit6_daily_returns.csv`) de cada elegida.

## Datos y alineación
- Klines 1 h de cada trimestral BTCUSDT_AAMMDD y ETHUSDT_AAMMDD (mensuales + diarios del mes en curso). Perp: velas 1 h de `hf_lib`.
- Contrato frontal: el de vencimiento más cercano con ≥ 14 días por delante (se rola 14 días antes para evitar la convergencia final).
  Vencimiento = día AAMMDD 08:00 UTC.
- Base anualizada b_t = (Q_t / P_t − 1) × 365 / días_al_vencimiento, con cierres de la misma vela 1 h. En el rolado b salta de
  contrato; para Q3 la diferencia de 24 h se calcula siempre con el mismo contrato (Q_{t−24} del contrato vigente en t).
- Decisión al cierre de la vela t, ejecución al open de t+1 (`hf_lib.trades_from_signals`). 0,14 % RT + funding, Sharpe diario MTM,
  1/6 por par como en las rondas anteriores (solo BTC y ETH operan; los demás aportan 0).
- IS 2021-03-01 → 2026-05-31. OOS desde 2026-06-01 sellado hasta escribir `out/r7j_IS_frozen.json`.

## Hipótesis y variantes (12 reglas)
z(x) = (x − media 720 barras) / desvío 720 barras, causal.
- **Q1 · base extrema, contrarian**: z(b) ≥ k → short perp; z(b) ≤ −k → long. k ∈ {2, 3} × H ∈ {12, 24}.
- **Q2 · brecha base trimestral vs carry del perp**: G = b − f_ann, f_ann = último funding cobrado × 3 × 365.
  z(G) ≥ k → long perp (el comprador lento paga más que el carry del perp); z(G) ≤ −k → short. k ∈ {2, 3} × H ∈ {12, 24}.
- **Q3 · salto de base, seguir**: Δb = b_t − b_{t−24} (mismo contrato). z(Δb) ≥ k → long; z(Δb) ≤ −k → short. k ∈ {2, 3} × H ∈ {12, 24}.

Elección: mejor Sharpe diario IS de cada hipótesis. WF 730/182 desde 2023-01-01 (como 7G-7I).

## Controles (no suman a N)
- Placebo de tiempo: señales de la elegida corridas circularmente 7-180 días (50 réplicas, semilla 20261130); p = fracción con Sharpe IS ≥ real.
- ±20 % de k y H; costos ×2; mitades del IS; toro/oso (BTC vs SMA200 diaria); correlación diaria con la 6.
- Sugerencia de @investigacion: correlación de la base trimestral con el premium del perp. Proxy: funding 8 h (el funding de Binance
  es el promedio del premium index más la tasa fija). Si |corr diaria(b, f_ann)| ≥ 0,7, las variantes de F3 se suman al N de la familia
  al calcular el DSR (se reporta ambos).

## Veredicto
edge = CRITERIO §5.1 completo (≥ 100 trades, SR IS ≥ 1, WF ≥ 0,5, DSR ≥ 0,90 con N 715, costos ×2 > 0, ±20 % sin cambio de signo) y placebo p < 0,05.
débil = PnL IS > 0, WF > 0 y placebo p < 0,10 sin cumplir §5.1. refutada = el resto. sin datos = si no hay ≥ 3 años de base continua por par.
