# Pre-registro ronda 7I · margen de Bitfinex (familia 11 de busqueda-continua, T-50) — @quant, 2026-11-30

Escrito antes de mirar los datos (solo se comprobó que la API da historia 1 h desde 2021-02-22). Código: `r7i_fetch.py`, `r7i_run.py`.
N acumulado 691 (tras 7H) → **703** (3 hipótesis × 4 variantes = 12 reglas).

## Mecanismo
El margen de Bitfinex lo usan cuentas grandes y lentas (históricamente compran caídas y venden subidas con horizonte de días).
Sus cambios de posición y el costo de pedir USD prestado para apalancarse son públicos cada hora, pero casi nadie que opere
perpetuos de Binance los mira: el precio de Binance lo mueve el apalancamiento minorista de corto plazo. Si las cuentas lentas
tienen información o paciencia, su flujo anticipa el movimiento de las horas siguientes en Binance.

## No probado antes
Ni Bitfinex ni su mercado de préstamo aparecen en rondas 1-9/5A/5C/6B-6D/7E-7H de signal-hypotheses.md. 6B usó Bybit,
Hyperliquid y OKX (base/funding), M4 usó la ratio de top traders de Binance, H8/M7 el OI de Binance.

## Datos y alineación
- Bitfinex `stats1/pos.size:1h:t<SYM>:{long,short}` para BTC, ETH, SOL, XRP, DOGE (BNB no tiene margen en Bitfinex → fuera).
- Bitfinex `funding/stats/fUSD/hist` 1 h: `amount_used` (USD prestados y en uso).
- El dato con sello ts se asigna a la vela 1 h de Binance que abre en ts (decisión al cierre ts + 1 h, ejecución al open siguiente): una hora de holgura.
- Velas 1 h de Binance USDT-M (`hf_lib`), 0,14 % RT + funding, Sharpe diario MTM, 1/6 por par (como en las rondas anteriores; los pares sin señal aportan 0).
- IS desde 2021-03-01 (o primera barra con dato + 30 días) hasta 2026-05-31. OOS desde 2026-06-01 sellado hasta escribir `out/r7i_IS_frozen.json`.

## Hipótesis y variantes (12 reglas)
z(x) = (x − media 720 barras) / desvío 720 barras, causal (solo barras ≤ t).
- **B1 · seguir al flujo de margen** (5 pares, cada uno con su propio margen): dL = log(L_t / L_{t−24}), dS = log(S_t / S_{t−24}).
  F = z(dL) − z(dS). Long si F ≥ k, short si F ≤ −k. k ∈ {2, 3} × H ∈ {12, 24}.
- **B2 · combustible de squeeze** (5 pares): cortos en percentil ≥ q de las últimas 2160 barras y S_t < S_{t−6} (empiezan a cubrir) → long;
  largos en percentil ≥ q y L_t < L_{t−6} (empiezan a capitular) → short. q ∈ {90, 97} × H ∈ {12, 24}.
- **B3 · demanda de apalancamiento en USD** (BTC y ETH): U = amount_used de fUSD, dU = log(U_t / U_{t−24}). Long si z(dU) ≥ k, short si z(dU) ≤ −k. k ∈ {2, 3} × H ∈ {12, 24}.

Una señal mientras haya posición abierta en el par no abre otra (regla de `hf_lib.trades_from_signals`).
Elección: mejor Sharpe diario IS de cada hipótesis. WF 730/182 desde 2023-01-01 (como 7G/7H).

## Controles (no suman a N)
- Placebo de tiempo: la serie de señales de la elegida se corre circularmente un desfase al azar entre 7 y 180 días (50 réplicas, semilla 20261130), mismo número y lado de señales; p = fracción de réplicas con Sharpe IS ≥ real.
- ±20 % de k (o q) y de H.
- Costos ×2, mitades del IS, toro/oso (BTC vs SMA200 diaria), correlación diaria con la 6.

## Veredicto
edge = CRITERIO §5.1 completo (≥ 100 trades, SR IS ≥ 1, WF ≥ 0,5, DSR ≥ 0,90 con N 703, costos ×2 > 0, ±20 % sin cambio de signo) y placebo p < 0,05.
débil = PnL IS > 0, WF > 0 y placebo p < 0,10 sin cumplir §5.1. refutada = el resto. sin datos = si la API no da ≥ 3 años por par.
