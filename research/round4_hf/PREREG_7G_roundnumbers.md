# Pre-registro ronda 7G · números redondos (familia 9 de busqueda-continua) — @quant, 2026-11-30 03:15 UTC

Escrito antes de correr nada. Código: `r7g_run.py`. N acumulado 667 → **683** (16 reglas).

## Mecanismo (por qué el mercado reacciona tarde)
Las órdenes condicionales se amontonan en números redondos (Osler 2003, FX; Osler 2005 "stop-loss cascades").
Los take-profit y límites quedan justo en el número: el precio frena y rebota antes de llegar.
Los stops quedan justo del otro lado: cuando el precio cruza, se disparan en cadena y el movimiento sigue unas horas.
En perps cripto hay además liquidaciones en niveles redondos de entrada. Los market makers no cubren ese flujo
condicional porque no es visible en el libro.

## No probado antes
Rondas 1-9/5A/5C/6B-6F/7E/7F: solo «Bet-size round-number mass» (tamaño de las órdenes, 20 días de aggTrades, refutada 2026-07-18).
Ninguna ronda usó el **nivel de precio** redondo como disparador.

## Datos y simulación
- Velas 1 h (de 15 m), BTC, ETH, SOL, BNB, XRP, DOGE USDT-M, 2020-01-01 → 2026-05-31 IS. OOS desde 2026-06-01 sellado:
  se calcula después de congelar la variante (`out/r7g_IS_frozen.json`).
- Señal al cierre de la barra; entrada y salida al open de barras posteriores (`hf_lib.trades_from_signals`).
- Costo 0,14 % ida y vuelta + funding. Sharpe sobre serie diaria MTM, 1/6 por par.
- Paso redondo `s = 10^(floor(log10(close_{t-1})) − 1)` (BTC 90k → 1.000; ETH 3k → 100; SOL 150 → 10; XRP 2 → 0,1; DOGE 0,15 → 0,01).
  Nivel mayor: múltiplos de `5·s`.

## Hipótesis y variantes (declaradas)
- **G1 · rechazo antes del nivel (paso s).** Close a menos de b por debajo del próximo nivel L, high < L, close > close_{t−24} → short H barras.
  Espejo: close a menos de b por encima del nivel inferior, low > nivel, close < close_{t−24} → long H.
  Variantes b ∈ {0,2 %, 0,5 %} × H ∈ {4, 12}.
- **G2 · continuación tras cruzar (paso s).** close_{t−1} < L ≤ close_t y close_t ≥ L·(1+c) → long H; espejo → short H.
  Variantes c ∈ {0, 0,3 %} × H ∈ {4, 12}.
- **G3** = G1 con niveles mayores (5·s). **G4** = G2 con niveles mayores. Mismas grillas.

Elección: mejor Sharpe diario IS de cada hipótesis. Walk-forward 730/182 desde 2022-01-01.

## Controles (no suman a N)
- **Placebo de nivel:** la variante elegida con los niveles corridos medio paso (L + s/2, o L + 2,5·s en mayores).
  Si el número redondo importa, el placebo rinde menos. Se reporta neto/op real − placebo.
- ±20 % de b/c y de H (H redondeado) sobre la elegida.

## Veredicto
- **edge:** cumple CRITERIO §5.1 (≥100 trades, Sharpe IS ≥ 1, WF ≥ 0,5, DSR ≥ 0,90 con N 683, costos ×2 > 0, ±20 % sin cambio de signo)
  y real > placebo.
- **débil:** PnL IS > 0, WF > 0 y real > placebo, pero falla algún punto de §5.1.
- **refutada:** el resto.
