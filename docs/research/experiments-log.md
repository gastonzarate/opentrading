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

### A4 · Listado KRW en Upbit de un token con perp USDT-M — **refutada**
N vigente 531 → **532** con A4. Código `research/round9b_alt/fetch_listings.py` + `run_9b_listings.py A4`.
Dato: 828 avisos de la categoría «거래» de api-manager.upbit.com (desde 2017-10), hora `first_listed_at` (KST → UTC, es la
publicación original aunque luego se edite el título). Filtro: título con «KRW» y «추가» o «신규 거래지원»; primer aviso por
ticker. 243 eventos, 234 tickers, **143 con perp USDT-M listado ≥1 día antes** (onboardDate de fapi exchangeInfo); el primero
es 2021-10-15. Sesgo: exchangeInfo solo trae perps vigentes (supervivencia, juega a favor de la regla). Regla única del
pre-registro: long en la apertura de la 1ª vela 15m ≥ aviso + 15 min, salida 96 velas después, 1/5 del capital por evento.

| métrica (IS 2021-10 → 2026-05) | valor |
|---|---|
| trades · ops/sem total · en bajista · últimos 90 d | 116 · 0,48 · 0,37 · 0,86 |
| bruto/trade · funding/trade (long cobra) | −3,23 % (mediana −6,9 %) · +3,41 % a favor |
| neto/trade 0,14 % RT + funding · 0,075 % maker | +0,03 % · +0,10 % (mediana −5,7 %) |
| Sharpe diario MTM · maxDD | 0,006 · −39,3 % |
| mitades (corte 2024-02-07) | −20,5 % · +21,2 % |
| WF 730/182 (regla sin parámetros: misma regla 2022 → IS_END) | Sharpe 0,15 · +17,9 % |
| costos ×2 | −2,5 % |
| salida 77/115 velas (±20 %, solo robustez) | Sharpe 0,00 · 0,15 |
| bajista (BTC < SMA200) · alcista | +25,4 % (40 trades, +3,7 %/trade) · −24,7 % |
| OOS 2026-06 → (solo reporte) | 27 trades, −3,5 %/trade, −18,7 %, Sharpe −1,8 |
| corr diaria con 6 · X7 · R7c · F1 | −0,01 · −0,06 · 0,02 · 0,06 |
| DSR v2 (N = 532) | 0,001 (SR requerido 1,87) |

Lectura: el perp no sube después del aviso + 15 min: en 24 h cae 6,9 % en la mediana. El reflejo se agota en los primeros
minutos y lo que sigue es reversión. El neto casi cero sale del funding muy negativo que cobran los largos (los cortos se amontonan)
y de pocos casos de cola (HYPER +106 %, LPT +73 %). Costos ×2 < 0, primera mitad negativa y OOS −18,7 %: refutada.
Observación no probada (no es variante nueva): el corto pagaría ese mismo funding (≈3,4 %/trade) y se comería el bruto (+3,2 %).

### A5 · Listado spot en Binance de un token que ya tiene perp — **refutada**
N vigente **533** con A5. Código `run_9b_listings.py A5`.
Dato: 2.304 artículos del CMS de Binance, catálogo 48 («New Cryptocurrency Listing», endpoint apex), hora `releaseDate`.
Filtro: título que empieza con «Binance Will List» y sin «Futures». 236 tickers; **solo 34 con perp previo** (primer trade
2023-11-24): Binance casi siempre lista el perp después del spot, o el mismo día. 28 trades IS, 4 OOS.

| métrica (IS 2023-11 → 2026-05) | valor |
|---|---|
| trades · ops/sem total · en bajista · últimos 90 d | 28 · 0,21 · 0,35 · 0,23 |
| bruto/trade · funding/trade | −1,65 % (mediana −2,3 %) · +0,77 % a favor |
| neto/trade 0,14 % RT + funding · 0,075 % maker | −1,01 % · −0,95 % (mediana −2,1 %) |
| Sharpe diario MTM · maxDD | −0,12 · −24,5 % |
| mitades (corte 2025-02-26) | −6,3 % · +0,6 % |
| WF 730/182 | Sharpe −0,12 · −5,7 % |
| costos ×2 | −6,5 % |
| salida 77/115 velas | Sharpe −0,55 · −0,29 |
| bajista · alcista | +8,3 % (16 trades) · −14,0 % |
| OOS (solo reporte) | 4 trades, +8,5 %/trade, Sharpe 1,6 (n insignificante) |
| corr diaria con 6 · X7 · R7c · F1 | 0,04 · −0,01 · 0,04 · 0,04 |
| DSR v2 (N = 533) | 0,001 (SR requerido 2,78) |

Lectura: además de no llegar a 100 trades ni a 1 op/sem, pierde con costos base y en WF. El listado spot ya está descontado
por el perp en los 15 min siguientes. Refutada.

Cierre A1-A5 de T-37: las 5 refutadas, 0 candidatas. N vigente **533**.

## Ronda 5B · on-chain (@investigacion, T-41) — 2026-11-30

Pre-registro: `research/round5b_onchain/PREREG_5B.md`, commit `0d2ac82` (O1-O8, antes de correr). Rama `research/r5b-onchain`.
N vigente antes: 533. Dato Coin Metrics Community (gratis, sin clave): BTC y ETH diarios desde 2017; el día t se cierra a
t+1 02:00-04:00 UTC (AssetEODCompletionTime, mediana 27,2 h desde el inicio del día) → decisión 06:00 UTC de t+1.
**Look-ahead:** Coin Metrics reescribe la historia al sumar etiquetas (los valores de 2017 tienen sello de 2021): estos
resultados son cota superior. Código `research/round5b_onchain/run_5b_cm.py`, salida `out/results_5b_cm.json`.
Costo 0,14 % RT + funding real, IS 2020-01 → 2026-05-31, OOS 2026-06-01 → 2026-11-28 sin tocar.

| métrica | O1 netflow BTC+ETH | O2 reservas en exchanges (régimen) | O3 netflow relativo ETH−BTC |
|---|---|---|---|
| N usado | 534 | 535 | 536 |
| trades IS · ops/sem · últimos 90 d | 300 · 0,90 · 1,09 | 434 · 1,30 · 1,40 | 386 · 1,15 · 1,56 |
| bruto/trade · neto/trade | −0,053 % · −0,189 % | +0,805 % · +0,653 % | +0,064 % · −0,077 % |
| PnL IS · mitades | −28,3 % · −2,5 / −25,9 | +134,0 % · +105,7 / +28,3 | −14,9 % · −26,7 / +11,7 |
| Sharpe diario · maxDD | −0,27 · −37,4 % | 0,47 · −51,2 % | −0,18 · −36,1 % |
| WF 2022 → 2026-05 Sharpe | −0,36 | 0,45 | 0,09 |
| maker · costos ×2 | −18,6 % · −49,3 % | +148,1 % · +103,6 % | −2,4 % · −42,0 % |
| OOS 2026-06 → | 23 trades, −4,3 %, Sharpe −1,14 | 35 trades, +7,9 %, Sharpe 0,75 | 38 trades, +5,4 %, Sharpe 1,93 |
| DSR v2 (N usado) | 0,00 | 0,03 | 0,00 |
| corr 6 · X7 · R7c · F1 | 0,01 · 0,02 · 0,03 · 0,00 | −0,07 · 0,02 · −0,07 · 0,03 | −0,03 · 0,00 · 0,03 · −0,04 |
| robustez ±20 % (Sharpe) | −0,19 / −0,10 / 0,03 / −0,26 / −0,89 / 0,10 | 0,34 / 0,34 / 0,25 / 0,53 | 0,32 / −0,51 / −0,53 / −0,29 |
| veredicto | **refutada** | **débil** | **refutada** |

- O1: el lado short (depósitos grandes → vender) pierde −0,31 %/trade; BTC +0,20 %/trade, ETH −0,58 %. Repite el nulo de #4.
- O2: casi todo el PnL viene del lado long (+1,25 %/trade vs −0,20 % short) y de días alcistas (+126,8 % vs +7,2 % en bajista).
  Está en posición el 95,6 % de los días; corr con comprar y mantener BTC/ETH 50/50 = 0,06, pero su Sharpe (0,47) es la mitad
  del de comprar y mantener (0,97) en el mismo IS. Falla WF ≥0,5, DSR y ops/sem (1,4). Con el look-ahead de etiquetas, no se promueve.
- O3: el OOS positivo no compensa un IS negativo y ×2 −42 %.

### O4 · STH-SOPR en el punto de equilibrio (BGeometrics) — **refutada**
Regla: BTC > SMA200 y STH-SOPR_t < 1 → long; BTC < SMA200 y STH-SOPR_t ≥ 1 → short; decisión 06:00 UTC de t+1, salida 72 h,
100 % BTCUSDT. Dato gratis desde 2022-11-30 (los últimos 7 días solo con plan pago): IS 2022-12 → 2026-05. N usado 537.
Código `research/round5b_onchain/run_5b_o4.py`, salida `out/results_5b_o4.json`.

| métrica | valor |
|---|---|
| trades IS · ops/sem · últimos 90 d | 164 · 0,49 · 0,86 |
| bruto/trade · neto/trade | −0,007 % · −0,179 % (long −0,10 %, short −0,33 %) |
| PnL IS · mitades (desde primer trade) | −29,3 % · −30,1 / +0,8 |
| Sharpe · maxDD · WF | −0,22 · −60,0 % · −0,26 |
| maker · ×2 | −18,7 % · −52,3 % |
| OOS 2026-06 → | 26 trades, −18,4 %, Sharpe −1,39 |
| robustez (Sharpe) umbral 0,99/1,01 · SMA 160/240 · salida 230/344 | −0,41/0,07 · −0,12/−0,03 · −0,39/0,21 |
| DSR v2 · corr 6/X7/R7c/F1 | 0,00 · 0,05/−0,05/−0,07/−0,17 |

### O7 · Depósitos ≥1.000 ETH a exchange, horario (BigQuery) — **refutada**
Regla: si en la hora h hay ≥1 transferencia de ETH ≥1.000 desde una wallet no-exchange a una wallet de exchange →
short ETHUSDT en la apertura de h+1h15m, salida 16 velas (4 h), una posición a la vez. N usado 538.
Dato: `bigquery-public-data.crypto_ethereum.transactions` (primer nivel, receipt_status=1, ≥800 ETH), 490.610 tx, 335 GB.
**Desvíos declarados:** IS 2022-01 → 2026-05 (no 2020, por costo de BigQuery) y sin transferencias internas (traces = 2 TB).
Exchanges = nameTag de dawsbot/eth-labels que empieza con un CEX grande (26.641 direcciones; Bitget 19.143, Binance 5.473).
Eventos: 82.668 depósitos ≥1.000 ETH en 30.339 horas distintas (el filtro dispara casi en 1 de cada 2 horas).
Código `research/round5b_onchain/run_5b_o7.py`, salida `out/results_5b_o7.json`.

| métrica | valor |
|---|---|
| trades IS · ops/sem · últimos 90 d | 6.954 · 20,8 · 31,5 |
| bruto/trade · neto/trade | +0,005 % · −0,132 % |
| PnL IS · mitades | −916,9 % · −475,9 / −441,0 |
| Sharpe · maxDD · WF | −2,77 · −100 % · −3,36 |
| maker · ×2 | −464,9 % · −1.890 % |
| OOS 2026-06 → | 807 trades, −106,0 %, Sharpe −4,18 |
| robustez (Sharpe) umbral 800/1.200 · salida 13/19 | −2,86/−2,77 · −3,64/−2,61 |
| DSR v2 · corr 6/X7/R7c/F1 | 0,00 · 0,23/0,11/0,23/0,13 |

- El bruto es cero (+0,005 %/trade en 6.954 trades): el depósito grande no anticipa caída en 4 h. Con etiquetas
  incompletas parte de los «depósitos» son movimientos entre wallets del mismo exchange u OTC, pero subir el umbral a
  1.200 ETH no cambia nada. Repite el nulo de #4 y O1 a resolución horaria.

### O5 · Mineros, dato gratis (T-41) — 2026-11-30 — refutada
- Dato: netflow total de wallets de mineros BTC, diario 2022-12 → 2026-11 (repo público ErcinDedeoglu/crypto-market-data,
  valores reescritos ⇒ cota superior). Proxy −netflow en lugar de minero→exchange (desvío declarado).
- Regla: z90 ≥ 2 → short BTCUSDT 95 velas. 7 variantes (1 + 6 de robustez); N vigente 541.
- IS: 38 trades, +0,14 %/trade neto, PnL +5,2 %, Sharpe 0,24, WF 0,29, ×2 −0,15 %, DSR 0,006; OOS 7 trades +2,45 %.
- Veredicto: refutada (×2 < 0). 0,11 ops/sem. No justifica pagar BGeometrics Advanced (A-26).

### O6 · Stablecoins a exchanges (T-41) — 2026-11-30 — refutada
- Dato: flujo neto diario USDT+USDC (ERC-20) a wallets etiquetadas de exchange, BigQuery 2022-01 → 2026-11-28.
  Desvíos: IS desde 2022-03 (costo BigQuery) y ΔS en USD en lugar de ΔS/S (sin saldo inicial).
- Regla: z90 ±2 → long/short BTCUSDT+ETHUSDT (½ c/u) 95 velas, entrada 01:00 UTC t+1. 5 variantes (1 + 4 de
  robustez); N vigente 539.
- IS: 186 trades, bruto −0,59 %/trade, neto −0,72 %, PnL −66,9 %, Sharpe −0,72, WF −0,87, ×2 −79,9 %, DSR 0,00;
  OOS 18 trades −3,21 %. Negativo en ambas mitades, ambos lados y toda la robustez. 0,56 ops/sem.
- Veredicto: refutada. Código `research/round5b_onchain/run_5b_o6.py`, salida `out/results_5b_o6.json`.

### O8 · Market makers y fondos depositando tokens a exchanges (T-41) — 2026-11-30 — refutada
- Dato: `bigquery-public-data.crypto_ethereum.token_transfers` 2022-01 → 2026-11-28 (565 GB), origen = wallet con nameTag
  de MM/fondo en dawsbot/eth-labels (Wintermute, Jump, Alameda, Auros, 3AC, Galaxy, etc.), destino = wallet de exchange.
  31.817 transferencias MM→CEX, 23.789 de tokens con perp USDT-M, 179 ≥ US$1 M (176 horas, 33 pares; Jump 74, Alameda 66).
  Desvíos: IS desde 2022-01 (costo BigQuery), solo Ethereum L1, etiquetas actuales (riesgo medio de look-ahead).
- Regla del registro: ≥ US$1 M → short del perp en h+1h15m, salida 95 velas, 1/5 del capital por evento, máx. 5 abiertas.
  5 variantes (1 + 4 de robustez); N vigente 540 (cada hipótesis suma 1; la ronda cierra en 541).
- IS: 158 trades, 0,47 ops/sem (0,08 en los últimos 90 d), bruto +0,13 %/trade, neto −0,05 %, PnL −1,5 %, Sharpe −0,03,
  maxDD −20,2 %, mitades +0,9/−2,4, WF −0,03, maker +0,5 %, ×2 −6,0 %, DSR 0,00; OOS 1 trade +0,29 %.
- Robustez (Sharpe): umbral 0,8/1,2 M 0,20/0,10; salida 76/114 −0,20/−0,15. corr 6/X7/R7c/F1 0,11/0,01/0,05/0,11.
- Veredicto: refutada (WF ≤ 0 y ×2 < 0). El evento casi desapareció tras 2022 (Alameda/3AC): no aporta frecuencia.
  Código `research/round5b_onchain/run_5b_o8.py` + `bq_o8.py`, salida `out/results_5b_o8.json`.

### Cierre Ronda 5B · on-chain (T-41)
8 hipótesis pre-registradas, 8 corridas: 0 edge, 1 débil (O2), 7 refutadas, 0 sin datos. N vigente 533 → **541**
(+8, una por hipótesis según el registro; además se corrieron 38 variantes de robustez ±20 % que no eligieron nada).
Ninguna pasa a @validacion. Conclusión: los flujos on-chain públicos (exchange, stablecoins, mineros, ballenas, MM) no
dan ventaja neta de costos en perps de Binance a 4 h-3 d; repite los nulos de #4, 4d, 4f y 4g.
