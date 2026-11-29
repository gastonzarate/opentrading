# Log de experimentos

Rondas 1-9 (T-35) están en `docs/research/signal-hypotheses.md`. Este archivo arranca con la ronda 9b (pedido de @lead en T-36)
para que @quant y @investigacion no se pisen al escribir el log en paralelo.

## Ronda 9b · réplicas literales de papers: perpetuos, funding, liquidaciones, order flow, saltos (@quant, T-36) — 2026-11-29

Registro: `research/literature/REGISTRY_9b.md` (14 papers: 1 se corre, 1 pendiente sin datos, 12 descartados con motivo).
Pre-registro: `research/round9b_lit/PREREG_9b.md`, commit `cbfbd67` antes de correr. Rama `research/r9b-literature`.
N vigente 523 (522 de T-35 + B1). N §2.2-bis = 32 (18 papers de REGISTRY.md + 14 de REGISTRY_9b.md).

### B1 · Caporale y Plastun (2019), CESifo WP 7917 — **refutada**
Regla (literal, Tablas 3-6): día de sobrerreacción si close/open − 1 sale de media₃₀ ± k·σ₃₀ (k = 2 BTC, 1,5 ETH).
S1: a la hora de detección del paper (BTC+ 18, BTC− 16, ETH+ 12, ETH− 13 UTC) entrar en la dirección y cerrar a las 24.
S2: al día siguiente, desde 00 UTC hasta la hora del paper (BTC+ contrarian a 16, BTC− momentum a 11, ETH+ momentum a 21,
ETH− contrarian a 24). Se juzga S1 + S2 juntas en BTCUSDT y ETHUSDT, ½ del capital por par. Declarado: UTC, n = 30.
Código `research/round9b_lit/run_9b_b1.py`, salida `out/results_9b_b1.json`.

| métrica | valor |
|---|---|
| trades IS 2020-01 → 2026-05 | 642 (S1 175, S2 467) |
| ops/sem total · en bajista · últimos 90 d | 1,92 · 1,68 · 2,02 |
| bruto/trade | +0,092 % |
| neto/trade 0,14 % RT + funding | **−0,059 %** |
| neto/trade 0,075 % maker | +0,006 % |
| PnL IS (serie diaria, capital total) | −19,1 % (1ª mitad +36,8 %, 2ª −55,8 %) |
| Sharpe diario MTM | −0,15 · maxDD −55,8 % |
| WF 730/182 (2022 → 2026-05) | Sharpe −0,59, PnL −42,7 % |
| costos ×2 | −64,0 % |
| robustez n = 24 / 36 / horas +1 h | Sharpe −0,06 / −0,19 / 0,00 |
| bajista / alcista | +15,1 % / −34,1 % |
| corr diaria con 6 / X7 / R7c / F1 | −0,05 / −0,08 / −0,10 / +0,07 |
| DSR v2 N = 523 · N = 32 | 0,00 · 0,01 |
| OOS 2026-06 → hoy (no decide) | 60 trades, +2,2 %, Sharpe 0,48 |

Veredicto: **refutada** (WF ≤ 0 y costos×2 < 0). El efecto del paper (2017-2019, sin costos) no aparece en perpetuos 2020-2026:
el bruto de 9 pb por trade no cubre 14 pb RT. Descomposición (no se juzga, no se elige): S1 sola +0,43 %/trade y Sharpe 0,42 con
solo 0,5 ops/sem; S2 sola −0,24 %/trade. Elegir S1 después de ver esto sería selección (N += 1) y además no llega a 2 ops/sem.

## Ronda 9b · datos alternativos (@quant, T-37) — 2026-11-30

Pre-registro: `research/round9b_alt/PREREG_9b.md`, commits `39a9ea3` (A1-A5 a correr, D1-D9 descartadas con motivo) y
`4612e96` (enmienda de A2 antes de correr: USD/KRW con 10 días de rezago). Rama `research/r9b-alt`.
N vigente antes: 523. A1 suma 1 → 524.

### A1 · Prima de Coinbase (BTC-USD Coinbase vs BTCUSDT/ETHUSDT perp Binance) — **refutada**
Regla: P = close Coinbase 1h / close perp − 1; z sobre 168 h; z ≥ 2 long, z ≤ −2 short; decisión 15 min después del
cierre de la vela 1h, salida a 4 h, ½ del capital por par. Código `research/round9b_alt/run_9b_a1.py`, salida `out/results_9b_a1.json`.

| métrica | valor |
|---|---|
| trades IS 2020-01 → 2026-05 | 3.932 (BTC 1.926, ETH 2.006) |
| ops/sem total · en bajista · últimos 90 d | 11,75 · 12,02 · 13,53 |
| bruto/trade | +0,133 % |
| neto/trade 0,14 % RT + funding | **−0,005 %** (bajista +0,031 %) |
| neto/trade 0,075 % maker | +0,060 % |
| PnL IS | −9,5 % (1ª mitad +65,9 %, 2ª −75,4 %); bajista +23,2 %, alcista −32,6 % |
| Sharpe diario MTM · maxDD | −0,05 · −71,8 % |
| WF 730/182 (2022 → 2026-05) | Sharpe −0,52, PnL −53,0 % |
| costos ×2 | −284,7 % |
| robustez z 1,6/2,4 · ventana 134/202 h · salida 13/19 velas | Sharpe −0,25/+0,35 · −0,27/−0,09 · −0,04/+0,07 |
| OOS 2026-06 → (solo reporte) | 345 trades, −22,2 %, Sharpe −2,0 |
| corr diaria con 6 · X7 · R7c · F1 | −0,00 · −0,03 · +0,04 · +0,14 |
| DSR v2 (N = 524) | 0,001 (SR requerido 1,59) |

Lectura: la prima sí anticipa el perp (bruto +13 pb/trade, positivo), pero el efecto es del tamaño del costo y se apagó:
la 1ª mitad gana y la 2ª pierde, y dos días (12-13 mar 2020) suman +75,8 %: sin ellos la 1ª mitad también es negativa. Con maker queda
+6 pb/trade, por debajo de 3 veces el costo. No es candidata.

### A2 · Prima coreana (Upbit KRW vs perp Binance × USD/KRW con 10 d de rezago) — **refutada**
N vigente: 524 → 525. Regla del pre-registro (`4612e96`): K = close Upbit 1h / (close perp × USDKRW_{d−10}) − 1; z sobre
168 h; z ≥ 2 long, z ≤ −2 short; decisión 15 min tras el cierre, salida a 4 h, ½ del capital por par. Código
`research/round9b_alt/run_9b_a2.py` (datos `fetch_upbit_fx.py`), salida `out/results_9b_a2.json`.

| métrica | valor |
|---|---|
| trades IS 2020-01 → 2026-05 | 4.102 (BTC 2.048, ETH 2.054) |
| ops/sem total · en bajista · últimos 90 d | 12,26 · 11,78 · 11,9 |
| bruto/trade | +0,037 % |
| neto/trade 0,14 % RT + funding | **−0,103 %** (bajista −0,148 %) |
| neto/trade 0,075 % maker | −0,038 % |
| PnL IS | −210,8 % (1ª mitad −42,9 %, 2ª −167,8 %); bajista −124,7 %, alcista −86,0 % |
| Sharpe diario MTM · maxDD | −1,07 · −91,3 % |
| WF 730/182 (2022 → 2026-05) | Sharpe −2,03, PnL −210,0 % |
| costos ×2 | −497,9 % |
| robustez z 1,6/2,4 · ventana 134/202 h · salida 13/19 velas | Sharpe −2,15/−0,87 · −1,19/−1,23 · −1,72/−1,28 |
| OOS 2026-06 → (solo reporte) | 334 trades, −15,3 %, Sharpe −1,48 |
| corr diaria con 6 · X7 · R7c · F1 | −0,03 · −0,01 · −0,01 · −0,20 |
| DSR v2 (N = 525) | 0,00 (SR requerido 1,82) |

Lectura: el bruto es +3,7 pb/trade, una cuarta parte del costo. La prima coreana se mueve pero no anticipa el perp a 4 h;
pierde en las dos mitades, en alcista y en bajista, y con maker. No es candidata.

### A3 · Flujos diarios de ETF spot de BTC (Farside) — **refutada**
N vigente: 529 (memoria `n-vigente-dsr`, ya con L21, L3a-b, L6; A2 no estaba sumado) → 530 con A2 → **531** con A3.
Regla del pre-registro (`39a9ea3`): flujo neto total del día t ≥ +US$100 M → long BTCUSDT; ≤ −US$100 M → short; entrada en la
apertura de la vela 15m de las 13:30 UTC de t+1, salida 24 h después, 100 % del capital. Dato: tabla «all data» de Farside
(739 días, 2024-01-11 → 2026-11-27; se verificó que la última columna es «Total»), bajada con el Chrome de la persona
(desde el entorno da 403) y parseada con `research/round9b_alt/parse_farside.py`. Código `run_9b_a3.py`, salida `out/results_9b_a3.json`.
Nota point-in-time: Farside muestra los valores corregidos de hoy; algún emisor reporta tarde y el total de t a veces se
completa en t+1. La entrada a las 13:30 UTC de t+1 deja ese margen, pero el sesgo, si existe, favorece a la señal.

| métrica | valor |
|---|---|
| trades IS 2024-01 → 2026-05 | 267 |
| ops/sem en el período con dato · en bajista · últimos 90 d | 2,15 · 0,62 · 2,41 |
| bruto/trade | +0,226 % |
| neto/trade 0,14 % RT + funding | +0,077 % (bajista +0,111 %) |
| neto/trade 0,075 % maker | +0,142 % |
| PnL IS | +20,5 % (mitades del período con dato, corte 2025-03-22: **−9,5 %** / +30,0 %); bajista +11,0 %, alcista +9,5 % |
| Sharpe diario MTM (período con dato) · maxDD | 0,34 · −30,7 % |
| WF 730/182 | un solo segmento (2,4 años de dato): Sharpe 0,25 sobre 2022 → 2026-05 con ceros antes de 2024 |
| costos ×2 | **−16,9 %** |
| robustez umbral 80/120 · salida 77/115 velas | Sharpe 0,09/−0,28 · −0,08/0,03; neto/trade +3,2/−10,7 · −2,3/+1,2 pb |
| salida a 95 velas (cierra 15 min antes y permite encadenar días; solo reporte) | 426 trades, −0,7 pb neto/trade, Sharpe −0,04 |
| OOS 2026-06 → (solo reporte) | 57 trades, −8,7 %, Sharpe −0,84 |
| corr diaria con 6 · X7 · R7c · F1 | −0,02 · 0,04 · 0,02 · 0,19 |
| DSR v2 (N = 531) | 0,005 (SR requerido 2,84) |

Lectura: refutada por costos ×2 < 0, y además pierde en la 1ª mitad y en OOS. El +7,7 pb del caso base depende de un
detalle del motor: con salida a 24 h exactas la señal del día siguiente cae en la barra bloqueada y se opera un día sí y otro
no (267 de ~430 días con señal). Con 95 velas, que opera todos los días, el neto es −0,7 pb y el umbral ±20 % cambia el signo.
El flujo de ETF del día ya está en el precio cuando se publica. No es candidata.

Nota de motor (afecta a todas las rondas por igual, no se corrige acá): en `hf_lib.trades_from_signals`, `busy_until = x − 1`
con la condición `i <= busy_until` bloquea también la señal de la barra x − 1, así que no se puede reentrar en la barra de salida
aunque el comentario diga que sí. Solo importa en reglas con señal periódica igual al hold (como A3).
