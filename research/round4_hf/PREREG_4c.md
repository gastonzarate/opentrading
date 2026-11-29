# Ronda 4c · eventos raros con más bruto por trade, universo amplio — pre-registro (escrito ANTES de correr)

Autor: @quant · tarea T-7 (punto 2, 3 y 4) · registro 2026-11-29 ~15:00 UTC. Ningún backtest de 4c se corrió ni
se bajaron los datos del universo amplio al escribir esto. La parte 1 de T-7 (H1b/H3b) ya está en PREREG_4b.md
(N=113); ese pre-registro dice que toda idea nueva va a una ronda 4c con N ≥ 114: esto es esa ronda.

**N acumulado = 113 + 24 = 137.** DSR con N=137 y el desvío de Sharpe de las 137 variantes (se reporta también con
el desvío de solo las 24 de 4c). Aprendizaje que motiva la ronda: con 0,14% RT muere todo lo que tiene < 0,28%
bruto/trade. Objetivo de diseño: ≥ 0,4% bruto/trade y 1-3 disparos/semana por par.

## Universo (criterio de liquidez fijado sin mirar resultados)
- Pool: perpetuos USDT-M en estado TRADING hoy en `fapi/v1/exchangeInfo`; de ellos los 40 de mayor volumen en USDT
  de las últimas 24h (`fapi/v1/ticker/24hr`) más los 6 de la ronda 4.
- **Universo point-in-time**: cada mes calendario m, los 25 símbolos del pool con mayor volumen en USDT de los 90 días
  previos al mes, entre los que tengan ≥ 180 días de historia. Solo se toman señales de símbolos en el universo de ese mes.
- Sesgo declarado: el pool usa solo símbolos vivos hoy y el ranking de 24h de hoy (supervivencia: sesga a favor de
  los longs). Se reporta y cuenta en contra al leer los longs.
- Datos: klines 1h Binance USDT-M desde 2020-01-01 y funding. Peso por trade 1/25 del capital (H12, H14-H16),
  1/10 en H18; sin tope de posiciones simultáneas (se reporta la máxima).

## Reglas comunes
Costo 0,14% RT + funding real de cada cobro dentro del trade. Señal con barras cerradas, entrada en el open de la
barra siguiente. Un trade por símbolo a la vez. Sharpe sobre serie diaria mark-to-market √365 (`hf_lib.py`).
IS 2020-01-01 → 2026-05-31 para elegir variante; walk-forward 730/182 (primer tramo 2022-01-01) como prueba
principal; OOS 2026-06-01 → hoy se mira una sola vez con la variante elegida. No se ajusta nada después de ver el OOS.

## Hipótesis (6 familias, 24 variantes)

| id | idea y por qué ≥0,4% bruto | regla | grilla | N |
|---|---|---|---|---|
| H12 | Cascada de liquidación (proxy): caída fuerte en 4h con volumen anómalo = ventas forzadas; rebote de 1-2 días. Evento raro (≤1/sem/par) y movimiento grande. Datos de liquidaciones históricas no son públicos: proxy precio+volumen. | ret 4h (cierre 1h) ≤ −k·σ(ret 4h, 30 días) y volumen 4h ≥ 3× mediana de 30 días → long, salida a h horas | k ∈ {3; 4} × h ∈ {24; 48} | 4 |
| H14 | Fin de semana: el finde tiene poca liquidez y sin CME; un movimiento grande del finde se corrige o se continúa el lunes cuando entra el flujo institucional. 1 disparo/sem/par como máximo. | r_fds = ret vie 21:00 → dom 21:00 UTC; \|r_fds\| > percentil p de las 52 semanas previas del símbolo → entrar dom 22:00 UTC, salir lun 22:00 | p ∈ {80; 90} × sentido ∈ {seguir; revertir} | 4 |
| H15 | Ruptura de máximo/mínimo de N días (Donchian) en el universo amplio: tendencia en cripto dura días; bruto alto por trade. | cierre diario (00:00 UTC) > máximo de N días previos → long; < mínimo → short; salida a h horas | N ∈ {10; 20} × h ∈ {48; 96} | 4 |
| H16 | Revertir bombeos: un alt que sube ≥X% en 24h tiende a devolver parte (toma de ganancia, funding caro para el long). Short. | ret 24h (cierre 1h) ≥ X y el símbolo no es BTC/ETH → short, salida a h horas | X ∈ {10%; 15%; 20%} × h ∈ {24; 48} | 6 |
| H18 | Listados nuevos: los perps recién listados tienden a caer en sus primeras semanas (desbloqueos, oferta, hype inicial). Binance lista varios por semana. Fuera del universo top-25: usa todos los perps listados desde 2021-01-01 del exchangeInfo. | short en el open del día d después del primer día de cotización; salida a D días | d ∈ {1; 3} × D ∈ {7; 14} | 4 |
| H1m | H1b (k=3,5, h=24, long, BTC>SMA200) con entrada maker: límite a close×(1−o) puesto al cierre de la barra de señal, vigente 1 barra 1h; se llena **solo si el low de la barra siguiente es < límite** (cruzar, no tocar), al precio límite. Costo: 0,02% maker entrada + 0,07% salida taker con deslizamiento = **0,09% RT**. 6 pares de la ronda 4. | igual a H1b con entrada límite | o ∈ {0,1%; 0,3%} | 2 |

Funding/basis extremos quedan fuera a propósito: se cruzan con la estrategia 6 (funding diario); se avisa a @investigacion.
H12-H16 se reportan además partidos por régimen BTC>SMA200 (informativo, no es variante).

## Qué se reporta por hipótesis
Variante elegida IS: trades, ops/sem, bruto/trade, neto/trade, PnL, Sharpe diario, maxDD, mitades, costos ×2, PnL sin
top-2, grilla completa, DSR (N=137), correlación diaria con la 6, bull/bear. Walk-forward 730/182: Sharpe, PnL, trades. OOS.

## Veredicto (fijado antes, igual a 4b)
- **edge → @validacion**: WF Sharpe ≥ 0,5 y PnL > 0 (completo y cortado en 2026-05-31), ≥ 100 trades IS, neto/trade ≥ 0,28%,
  mitades > 0, costos ×2 ≥ 0, sin top-2 > 0, toda la grilla del mismo signo, OOS > 0, DSR ≥ 0,90.
- **débil**: PnL IS > 0 o WF > 0 pero falla alguna de las anteriores.
- **refutada**: WF PnL ≤ 0 o la elegida pierde in-sample.
- **sin datos**: no se pudo bajar o simular de forma creíble.
