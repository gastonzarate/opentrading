# Registro de literatura · Ronda 9b (T-36)

Autor @quant, 2026-11-29. Commiteado **antes de correr** cualquier réplica de la ronda 9b. Territorio (T-36): perpetuos y
funding como predictor a horizonte intradía-3 días, basis spot-perp, liquidaciones y open interest, order flow / desbalance
taker, reversión o momentum de corto plazo tras saltos, efectos alrededor del cobro de funding. Lo que cae también en T-35
(hora del día, día de la semana, primera/última media hora, factores LTW) se anota «de T-35» y no se corre.

Regla: réplica literal; lo que el paper no fija se declara en `research/round9b_lit/PREREG_9b.md` con un valor único antes de
correr. Meta ≥ 2 ops/sem por réplica (estimada con los conteos del propio paper antes de correr). Exclusiones de T-36: variantes
de F1, familia de la 6 (funding diario), carry de R7c/X7.

Estado: **leído** = leí el texto y la regla sale de ahí; **resumen** = solo el resumen público; **por verificar** = existe pero
no leí la sección de la estrategia (no corre hasta leerla y commitearla en el PREREG).

N §2.2-bis = filas de REGISTRY.md (18) + filas «se corre» de este registro, al momento de cada corrida.

| # | paper | señal | frecuencia | verificación | decisión | motivo |
|---|---|---|---|---|---|---|
| B1 | Caporale y Plastun (2019), *Momentum effects in the cryptocurrency market after one-day abnormal returns*, CESifo WP 7917 (publicado en Financial Markets and Portfolio Management 34, 2020) | día de sobrerreacción: R = close/open − 1 del día fuera de media ± k·σ (k = 2 BTC, 1,5 ETH); Strategy 1 = entrar en la dirección al detectarla (hora de Tablas 3-4) y cerrar al fin del día; Strategy 2 = al día siguiente, desde el inicio hasta la hora de Tablas 3-4, momentum o contrarian según el caso | BTC 95 + ETH 115 eventos en 2017-2019 (Tablas 5-6), ×2 estrategias ≈ 3 ops/sem | leído (CESifo WP 7917, pp. 1-12: ec. 1-5, Tablas 3-6) | **se corre** (B1 = S1 + S2 juntas, 1 regla; S1/S2 solo descomposición) | regla literal con horas fijadas por el paper. No fija n (ventana de media y σ) ni huso horario en lo leído: se declaran en PREREG. Ojo: el paper no descuenta costos y sus horas se eligieron en muestra 2017-2019 (para nosotros es fuera de muestra) |
| B2 | Caporale y Plastun (2019), *Price overreactions in the cryptocurrency market*, Journal of Economic Studies 46(5):1137-1155 | día siguiente a la sobrerreacción, contrarian o inercia, BTC/LTC/XRP/DASH | ~1 op/sem por par | resumen (SSRN 3143399; Brunel rechaza conexión) | descartado | el propio resumen dice que la estrategia contrarian no gana y la de inercia no difiere de la aleatoria; B1 es la versión posterior de los mismos autores con horas fijadas |
| B3 | Caporale, Plastun y Oliinyk (2019), *Bitcoin fluctuations and the frequency of price overreactions*, FMPM 33:109-131 | frecuencia de sobrerreacciones como indicador de régimen | semanal/mensual | resumen (SSRN 3338605) | descartado | indicador de régimen, < 2 ops/sem |
| B4 | Chevapatrakul y Mascia (2019), *Detecting overreaction in the Bitcoin market: a quantile autoregression approach*, FRL 30:371-377 | cuantiles de retornos diarios/semanales extremos | baja | resumen (citado en B1) | descartado | sin regla de trading; < 2 ops/sem |
| B5 | He, Manela, Ross y von Wachter, *Fundamentals of perpetual futures* (arXiv 2212.06888) | desvío perp-spot y funding → arbitraje | — | resumen | descartado | familia carry de R7c/X7 (ya en REGISTRY.md L9) |
| B6 | Christin, Routledge, Soska y Zetlin-Jones (2022), *The crypto carry trade* | basis/funding | — | resumen | descartado | carry R7c/X7 (REGISTRY.md L10) |
| B7 | Kim y Hansen (2026), *The quarter-hour effect: periodic algorithmic trading and return predictability in cryptocurrency futures*, arXiv 2607.09426 | desbalance taker (isBuyerMaker) en los primeros 10 s de cada cuarto de hora predice el retorno a 4-12 h, 6 perpetuos Binance | intradía | leído (§2, §6.1) | pendiente · sin datos | la señal usa aggTrades a 10 s; con velas 15m (taker_buy por vela) no es literal. Además es regresión sin regla de trading: habría que fijar umbral y horizonte (1 valor de 4/8/12 h). Se reabre si se bajan aggTrades de data.binance.vision |
| B8 | Easley, O'Hara, Yang y Zhang (2024), *Microstructure and market dynamics in crypto markets* | Roll, VPIN, Kyle λ → volatilidad y dirección con random forest | intradía | resumen | descartado | modelo ML sin regla fija (la elección del modelo es la búsqueda) |
| B9 | Silantyev (2019), *Order flow analysis of cryptocurrency markets*, Digital Finance 1:191-218 | desbalance de flujo vs cambio de precio contemporáneo (BitMEX) | — | resumen | descartado | relación contemporánea, no predictiva; sin regla |
| B10 | *Explainable patterns in cryptocurrency microstructure*, arXiv 2602.00776 | libro de órdenes a 1 s, SHAP | HFT | resumen | descartado | sin datos de libro point-in-time; frecuencia HFT fuera de 15m-4h |
| B11 | Albers, Cucuringu, Howison y Shestopaloff (2025), *To make, or to take*, arXiv 2502.18625 | fill de órdenes maker vs retorno posterior, BTC perp | HFT | resumen | descartado | ejecución/market making, no señal direccional |
| B12 | Alexander, Choi, Park y Sohn (2020), *BitMEX bitcoin derivatives: price discovery, informational efficiency and hedging effectiveness*, J. Futures Markets | price discovery perp vs spot | — | resumen | descartado | sin regla de trading |
| B13 | Zhivkov (2026), *The two-tiered structure of cryptocurrency funding rate markets*, Mathematics 14(2):346 | arbitraje de funding entre 26 exchanges | — | resumen | descartado | carry cross-exchange (R7c/X7) y 8 días de muestra |
| B14 | Zhivkov, Todorov y Georgiev (2026), *Temporal dynamics of market microstructure in cryptocurrency perpetual futures*, IJFS 14(5):103 | spreads alrededor del cobro de funding | — | resumen | descartado | describe spreads (pico ~2 h tras el cobro), sin regla direccional; 2 meses de datos |
| B15 | Shen, Urquhart y Wang (2022); Wen, Bouri, Xu y Zhao (2022); Wu y Pinsky (2026); Bouri et al. (2021) | momentum/reversión por hora y sesión | — | — | de T-35 | hora del día / sesiones: territorio de @investigacion (REGISTRY.md L1, L2, L17, L18) |

Fuentes: B1 [CESifo WP 7917](https://www.ifo.de/DocDL/cesifo1_wp7917.pdf) (copia local leída por @quant, no commiteada);
B2 [SSRN 3143399](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3143399); B3 [SSRN 3338605](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3338605);
B5 [arXiv 2212.06888](https://arxiv.org/abs/2212.06888); B7 [arXiv 2607.09426](https://arxiv.org/html/2607.09426v1);
B10 [arXiv 2602.00776](https://arxiv.org/abs/2602.00776); B11 [arXiv 2502.18625](https://arxiv.org/abs/2502.18625);
B13 [MDPI](https://www.mdpi.com/2227-7390/14/2/346); B14 [MDPI](https://www.mdpi.com/2227-7072/14/5/103).
Las filas «resumen» se clasificaron por la descripción pública; autores de B8, B9, B11 y B12 citados de memoria y por verificar
si se reabren. Pendiente de búsqueda en este territorio (próximo run): liquidaciones/OI como señal (no encontré aún un paper con
regla fija y datos que tengamos) y funding como predictor a 1-3 días fuera de la familia de la 6.
