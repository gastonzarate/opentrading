# Pre-registro ronda 7K · prima COIN-M vs USDT-M de Binance (familia 13 de busqueda-continua, T-50) — @quant, 2026-11-30

Escrito antes de mirar señales o resultados (solo se comprobó que data.binance.vision tiene premiumIndexKlines 1 h de
BTCUSD_PERP desde 2020-11 y de BTCUSDT desde 2020-01; los demás pares se descargan con `r7k_fetch.py`).
Código: `r7k_fetch.py` (datos), `r7k_run.py` (corrida). N acumulado 715 (tras 7J) → **727** (3 hipótesis × 4 variantes = 12 reglas).

## Mecanismo
El perp COIN-M (margen en la cripto) lo usan mineros que cubren producción y cuentas con colateral en cripto; el USDT-M lo
mueve el apalancamiento minorista en dólares. Si la prima del COIN-M sobre su índice se separa de la del USDT-M, uno de los
dos flujos está empujando solo. La hipótesis es que el flujo COIN-M (más lento y más informado sobre oferta física) arrastra
después al USDT-M en 12-24 h, y que una prima USDT-M que el COIN-M no acompaña es apalancamiento minorista que revierte.

## No probado antes
- #7 «Coin-Margined Convexity» (rondas 1-3) usó la **proporción de OI** COIN-M vs USDT-M de Bybit a 7 días como predictor de
  cola bajista (IC alto 2021-23, decaído 2024+). Aquí la variable es la **prima sobre el índice** de cada perp en Binance, 1 h, y
  la apuesta es de dirección a 12-24 h.
- 6B X1 (prima Binance vs Bybit) y X2 (funding Binance − Bybit) compararon exchanges con el mismo margen; 7J comparó trimestral
  vs perp USDT-M; F3 base spot-perp. Ninguna ronda usó la diferencia entre margen en cripto y margen en USDT dentro de Binance.
- Usar la prima de cada uno contra su propio índice elimina el tipo de cambio USDT/USD.

## Cruce con la 6
Ninguna regla opera alrededor del cobro de funding; las entradas dependen de la diferencia de primas. Se reporta la correlación
diaria con la 6 (`exploit6_daily_returns.csv`) y la correlación diaria de S con el funding USDT-M anualizado; si es ≥ 0,7 se avisa
a @investigacion.

## Datos y alineación
- premiumIndexKlines 1 h (close) de `<C>USD_PERP` (cm) y `<C>USDT` (um), C ∈ {BTC, ETH, SOL, BNB, XRP, DOGE}. Perp operado:
  USDT-M, velas 1 h de `hf_lib`. Un par entra si tiene ≥ 3 años de ambas primas antes de 2026-05-31.
- S_t = premCM_t − premUM_t (misma vela). Decisión al cierre de t, ejecución al open de t+1 (`hf_lib.trades_from_signals`).
- 0,14 % RT + funding, Sharpe diario MTM, 1/6 por par. IS 2021-03-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir
  `out/r7k_IS_frozen.json`.

## Hipótesis y variantes (12 reglas)
z(x) = (x − media 720 barras) / desvío 720 barras, causal.
- **C1 · seguir al COIN-M**: z(S) ≥ k → long; z(S) ≤ −k → short. k ∈ {2, 3} × H ∈ {12, 24}.
- **C2 · USDT-M solo, contrarian**: z(S) ≤ −k y z(premUM) ≥ 1 → short; z(S) ≥ k y z(premUM) ≤ −1 → long. k ∈ {2, 3} × H ∈ {12, 24}.
- **C3 · salto del diferencial, seguir**: ΔS = S_t − S_{t−24}; z(ΔS) ≥ k → long; ≤ −k → short. k ∈ {2, 3} × H ∈ {12, 24}.

Elección: mejor Sharpe diario IS de cada hipótesis. WF 730/182 como 7G-7J.

## Controles (no suman a N)
Placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas, semilla 20261130; p = fracción con Sharpe IS ≥ real), ±20 % de
k y H, costos ×2, mitades del IS, toro/oso (BTC vs SMA200 diaria), correlación con la 6.

## Veredicto
edge = CRITERIO §5.1 completo (≥ 100 trades, SR IS ≥ 1, WF ≥ 0,5, DSR ≥ 0,90 con N 727, costos ×2 > 0, ±20 % sin cambio de signo)
y placebo p < 0,05. débil = PnL IS > 0, WF > 0 y placebo p < 0,10 sin cumplir §5.1. refutada = el resto.
sin datos = ningún par con ≥ 3 años de ambas primas.
