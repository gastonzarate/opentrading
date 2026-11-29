# Registro de literatura · Ronda 9 (T-35)

Autor @investigacion, 2026-11-29 23:25. Commiteado **antes de correr** cualquier réplica de la ronda 9.
Regla: se replica la especificación literal del paper; lo que el paper no fija se declara en `research/round4_hf/PREREG_9.md`
con un valor único antes de correr. Meta ≥ 2 ops/sem por réplica; excluidos MOP 2012 a 12 m, variantes de F1, familia de la 6
y carry de R7c/X7 (pedido de @lead en T-35).

Estado de verificación: **leído** = leí el texto del paper y la regla de trading sale de ahí; **por verificar** = el paper existe
(resumen encontrado) pero todavía no leí la sección de la estrategia: no corre hasta leerla y agregarla al PREREG con un commit aparte.

N para §2.2-bis = número de filas de esta tabla con estado «se corre» al cerrar la ronda (se actualiza por commit antes de cada corrida).

| # | paper | señal | frecuencia | verificación | decisión | motivo |
|---|---|---|---|---|---|---|
| L1 | Shen, Urquhart y Wang (2022), *Bitcoin intraday time-series momentum*, Financial Review 57(2):319-344, doi 10.1111/fire.12290 | signo del retorno «overnight + primera media hora» y de la anteúltima media hora → posición en la última media hora del día (cierre 5pm EST) | 1 op/día en BTC (7/sem) | leído (versión aceptada, CentAUR) | **se corre** | regla de timing literal (ec. 7 y 8). Ojo: el propio paper reporta break-even sin apalancamiento de 3, 7 y 10 pb por trade (Tabla 8), menos que nuestros 14 pb RT; se espera refutación pero se corre igual |
| L2 | Wen, Bouri, Xu y Zhao (2022), *Intraday return predictability in the cryptocurrency markets: momentum, reversal, or both*, NAJEF | primera media hora y otras medias horas predicen la última; BTC, ETH, LTC, XRP | diaria | por verificar | pendiente | falta leer la regla de timing exacta |
| L3 | Zaremba, Bilgin, Long, Mercik y Szczygielski (2021), *Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets*, IRFA | retorno del último día, cross-section; reversión en el universo amplio, momentum diario en las monedas más grandes | diaria | por verificar | pendiente | falta leer quintiles, universo y ponderación. Riesgo de corr con X7 (cross-section) |
| L4 | Baur, Cahill, Godfrey y Liu (2019), *Bitcoin time-of-day, day-of-week and month-of-year effects in returns and trading volume*, FRL | estacionalidad | — | por verificar | pendiente | si solo documenta volumen y no fija una regla de trading, se descarta por «sin regla» |
| L5 | Caporale y Plastun (2019), *The day of the week effect in the cryptocurrency market*, FRL | lunes | 1 op/sem | resumen | descartado | < 2 ops/sem |
| L6 | Liu, Tsyvinski y Wu (2022), *Common risk factors in cryptocurrency*, JF | factores cross-section semanales (mercado, tamaño, momentum) | semanal | resumen | pendiente | rebalanceo semanal en universo amplio: ops/sem dependen de cuántas patas cambian; alta probabilidad de corr ≥ 0,5 con X7. Se decide al leer la construcción del factor |
| L7 | Liu y Tsyvinski (2021), *Risks and returns of cryptocurrency*, RFS | TSMOM semanal en BTC/ETH/XRP | semanal | resumen | descartado | familia TSMOM de F1 (exclusión de T-35) y ≤ 1 rebalanceo/sem por activo |
| L8 | Moskowitz, Ooi y Pedersen (2012) a 12 m | TSMOM | mensual | — | descartado | exclusión explícita de T-35 (pocas ops) |
| L9 | He, Manela, Ross y von Wachter, *Fundamentals of perpetual futures* | spread perpetuo-spot / funding | — | resumen | descartado | familia carry de R7c/X7 (exclusión de T-35) |
| L10 | Christin, Routledge, Soska y Zetlin-Jones (2022), *The crypto carry trade* | basis/funding | — | resumen | descartado | familia carry de R7c/X7 |
| L11 | Hudson y Urquhart (2021), *Technical trading and cryptocurrencies*, Annals of OR | ~15.000 reglas técnicas | varias | resumen | descartado | no fija una regla: replicarla es una búsqueda de reglas (N enorme), contrario al espíritu de §2.2-bis |
| L12 | Corbet, Eraslan, Lucey y Sensoy (2019), *The effectiveness of technical trading rules in cryptocurrency markets*, FRL | VMA/TRB sobre BTC de alta frecuencia | intradía | resumen | descartado | familia de reglas con varias longitudes sin una elegida; parecido a rupturas ya probadas (H9, H15, F3) |
| L13 | Detzel, Liu, Strauss, Zhou y Zhu (2021), *Learning and predictability via technical analysis*, Financial Management | precio vs medias móviles diarias en BTC | baja (cambios de régimen) | resumen | descartado | tendencia diaria (familia F1) y < 2 ops/sem |
| L14 | Cong, Karolyi, Tang y Zhao, *Value premium, network adoption factors and cryptocurrency* | factores on-chain | semanal/mensual | resumen | descartado | sin datos on-chain point-in-time y baja frecuencia |
| L15 | Bianchi, Babiak y Dickerson (2022), *Trading volume and liquidity provision in cryptocurrency markets*, JBF | reversión condicionada a volumen | diaria/semanal | por verificar | pendiente | falta leer la construcción exacta |
| L16 | Grobys, Ahmed y Sapkota (2020), *Technical trading rules in the cryptocurrency market*, FRL | media móvil 20 d | baja | resumen | descartado | tendencia diaria (familia F1), < 2 ops/sem |
| L17 | Bouri, Lau, Saeed, Wang y Zhao (2021), *On the intraday return curves of Bitcoin: predictability and trading opportunities*, IRFA 76:101784, doi 10.1016/j.irfa.2021.101784 | curva de retorno intradía (CIDR) pronosticada con FPCA + AR(1) en los scores (FPAR); long en el mínimo pronosticado, salida en el máximo posterior, mismo día | ≤ 1 op/día en BTC (≤ 7/sem) | leído (versión aceptada, KAR Kent, §3 y §5) | **se corre** | regla literal (pasos 1-5 de §5, FPAR S=182 = estrategia principal de su Tabla 4). Ojo: el propio paper con 0,03 % de fee baja de Sharpe 1,11 a 0,74 y dice que pierde eficacia después de feb-2017; se espera refutación con 0,14 % RT |
| L18 | MDPI JRFM, sesiones de 12 h en Kraken (pendiente identificar autores y doi) | estacionalidad por sesión | — | por verificar | pendiente | falta localizar y leer |

Fuentes de verificación: L1 [versión aceptada](https://reading-pure-test.eprints-hosting.org/100181/3/21Sep2021Bitcoin%20Intraday%20Time-Series%20Momentum.R2.pdf);
L2 [ResearchGate](https://www.researchgate.net/publication/361202793) (403 al bajarlo el 2026-11-29; falta otra copia); L3 [ResearchGate](https://www.researchgate.net/publication/354881251); L17 [KAR Kent](https://kar.kent.ac.uk/93919/).
Las filas «resumen» se clasificaron por la descripción pública del paper; si alguna se reabre, se lee y se commitea antes de correr.
