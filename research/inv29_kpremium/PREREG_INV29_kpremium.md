# Pre-registro · Investigación familia #29 · Prima coreana propia por alt (Upbit) → perp cubierto con β·BTC (KP1)

Escrito el 2026-11-30 16:20 CET antes de mirar retornos con esta señal. N global antes: 921 (última fila de contador-intentos.md; 8G de @quant suma al correr y todavía no corrió). Esta ronda suma 4 → **925**.

## Hipótesis
Con control de capitales, el flujo minorista coreano abre en Upbit una prima propia en una alt (por encima de la prima de BTC, así que no depende del tipo de cambio ni de la prima general de Corea). Dos lecturas opuestas, las dos declaradas:
- **seguir (+1):** los arbitrajistas cierran la prima comprando la moneda fuera de Corea (en Binance) para mandarla a Upbit: el precio global sube en 1-3 días.
- **revertir (−1):** la manía local se apaga y la prima se cierra bajando el precio coreano, que arrastra al global.
Movimiento esperado: 1-3 % en 1-3 días frente a BTC.

## Datos
- Upbit `candles/days` (cierre diario UTC, `candle_acc_trade_price` en KRW) de todas las monedas KRW vivas hoy con perp USDT-M en Binance con el mismo ticker (sin prefijos 1000): 183 tokens en el conteo, 151 con episodios. Sesgo: faltan las monedas deslistadas de Upbit (supervivencia); se declara.
- Perp: cierre, volumen y funding de `~/.cache/opentrading_round5/allperps_daily.pkl` (cierre de la vela diaria de Binance = 00:00 UTC del día siguiente, el mismo instante que el cierre diario de Upbit).
- OOS: `fetch_oos.py` baja las velas 2026-04 → 2026-10-31 a `data/oos/`; se calculan en la misma corrida y no se usan para elegir.

## Señal
prima_i(d) = (KRW_i / USDT_i) / (KRW_BTC / USDT_BTC) − 1. dev_i(d) = prima_i(d) − mediana de prima_i en los 30 días anteriores (≥ 20 obs, sin el día d). Episodio: dev ≥ k pp, volumen Upbit del día ≥ 1.000 M KRW, perp con precio, separado ≥ 7 días del episodio anterior del mismo token.
Entrada: **al cierre del día d+1** (un día de retraso, conservador: no supone ejecutar en el mismo segundo en que se conoce el cierre). Salida H días después.
Trade: lado × (perp_i − β_i·BTC), β 60 d desplazado un día, 1 de nocional por trade (0,1 del capital en la serie diaria, como Inv #24).

## Variantes (4)
lado ∈ {+1 seguir; −1 revertir} × k ∈ {3; 5} pp, H = 2 días.

## Conteo previo (sin retornos, count_kpremium.py)
IS 2020-01 → 2026-05: k 3 = 600 episodios en 387 días distintos (2020: 14, 2021: 58, 2022: 60, 2023: 96, 2024: 96, 2025: 227, 2026: 49); k 5 = 392 en 285 días.
Filtro de duplicado contra 8E (jaccard_8e.py, data/jaccard_8e.json): Jaccard de días 0,03-0,09 y de (token, día) en ETH/XRP/DOGE 0,00. No es la misma señal. 8C K2 (prima de ETH/XRP/DOGE) tuvo 10-28 trades; aquí esas 3 monedas aportan 3 episodios.

## Reglas de siempre
- 0,14 % RT por pata (2 patas: costo × (1 + |β|)) + funding real diario. OOS 2026-06-01 → 2026-10-31 sellado.
- Controles que no suman a N: H 1 y H 3; k ±20 % (2,4/3,6 y 4/6); entrada sin retraso (cierre de d); costos ×2; placebo 200 (mismas cantidades por token en fechas al azar entre sus días elegibles con volumen ≥ 1.000 M KRW en IS); IS sin los 10 mejores; mitades; pre-2025 / 2025-26 (2025 tiene el 38 % de los episodios); régimen BTC sobre/bajo SMA200; walk-forward 730/182 entre las 4; DSR con N 925; ops/semana.
- Edge (CRITERIO.md §2): neto/trade > 0, SR IS ≥ 1, WF ≥ 0,5, placebo p ≤ 0,05, sin top-10 > 0, ambos cortes > 0, OOS no negativo, DSR ≥ 0,95. Débil si pasa la mayoría sin DSR/OOS. Refutada si pierde en IS o placebo p > 0,1.

## No probado antes
Buscado «prima», «kimchi», «Upbit», «KRW» en signal-hypotheses.md, busqueda-continua.md, memory/ (aprendizajes, contador-intentos) y el log de quant: 8C K2 usó la prima de solo ETH/XRP/DOGE (hora a hora, «sin episodios»); 8E el volumen de Upbit; A4/7W el listado KRW. Ninguna usó la prima propia en sección amplia de alts.
