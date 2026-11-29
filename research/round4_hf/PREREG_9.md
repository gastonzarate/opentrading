# Ronda 9 (T-35) · réplicas literales de papers · pre-registro

Autor @investigacion, 2026-11-29 23:28. Commiteado **antes de correr** cualquier réplica. Registro completo de papers
(corridos y descartados) en `research/literature/REGISTRY.md`. Papers marcados «por verificar» en el registro se agregan
acá con un commit aparte **antes** de correrlos; este documento solo crece, no se edita lo ya fijado.

## Marco común (igual que rondas 8a/8b salvo lo indicado)
- Datos: velas 15m de fapi Binance USDT-M en `round4_data.pkl` (mismo set de T-12/T-31); funding real.
- IS 2020-01-01 → 2026-05-31. OOS 2026-06-01 → hoy: se reporta, ya está mirado, **no decide nada**.
- WF 730/182 desde 2022-01-01: con una regla sin parámetros, cada segmento usa la misma regla (no hay elección); se reporta el Sharpe del WF.
- Sharpe diario MTM √365 con ceros. Bajista = BTC diario < media 200 d (día anterior).
- Costos: principal **0,14 % RT** + funding; además **0,075 % RT maker** y **costos ×2** (0,28 %).
- ±20 %: solo robustez declarada por réplica, nunca para elegir.
- Correlación diaria IS (días con alguna serie ≠ 0) con la 6, X7, R7c y F1.
- DSR v2 (`research/validation/dsr.py`) dos veces: (a) **N vigente = 510 + reglas de esta ronda** (hoy 513 con L1); (b) **N §2.2-bis = número de reglas corridas del registro**.
- Veredicto: **edge** si pasa CRITERIO §5.1 con N vigente; **débil** si WF SR > 0 y costos×2 ≥ 0 pero falla otra; **refutada** si WF SR ≤ 0 o costos×2 < 0.

## L1 · Shen, Urquhart y Wang (2022), Financial Review 57(2)
Fuente: versión aceptada, ec. (1)-(3) y (7)-(8), §3.4 «Market Timing».

Fijado por el paper:
- Activo: BTC (el paper solo usa BTC/USD). Acá **BTCUSDT perpetuo**.
- Cierre del día = **5 pm EST** (inicio de la pausa de CME). EST fijo: **22:00 UTC** todo el año (el paper dice EST, no ET).
- r_ONFH,t = p(apertura + 30 min, día t) / p(cierre, día t−1) − 1.
- r_SLH,t = p(cierre − 30 min) / p(cierre − 60 min) − 1 → 21:00 a 21:30 UTC.
- Posición en la última media hora (21:30 → 22:00 UTC), entrada al inicio, salida al cierre, todos los días, tamaño 1× nocional (sin apalancamiento).
- Tres reglas, las tres del paper, **cada una se juzga por separado (N += 3)**, ninguna se elige:
  - **L1a** η(r_ONFH): long si r_ONFH > 0, short si ≤ 0.
  - **L1b** η(r_SLH): long si r_SLH < 0, short si ≥ 0.
  - **L1c** η(ambas): long si r_ONFH > 0 y r_SLH < 0; short si r_ONFH ≤ 0 y r_SLH ≥ 0; si no, fuera.

Declarado por mí (el paper no lo fija para Binance):
- Apertura: el paper usa la hora del pico de volumen de cada exchange (su Tabla 1, que aún no leí). Valor único declarado:
  **apertura 14:30 UTC (9:30 EST)**, primera media hora 14:30-15:00, r_ONFH = close 15:00 / close 22:00 del día anterior − 1.
  Si al leer la Tabla 1 la hora de apertura de los exchanges USD difiere, se corrige **en un commit antes de correr** y queda anotado.
- Precios: close de la vela 15m que termina en cada hora (precio de transacción de fapi, no mark).
- Funding: la posición no cruza 00/08/16 UTC → funding 0 (se verifica en el código).
- Costo principal 0,14 % RT taker (la entrada es a hora fija y la salida al cierre: no hay espera posible para un límite);
  0,075 % maker se reporta como cota optimista.
- Robustez ±20 % (no elige): apertura corrida ±30 min (14:00 y 15:00 UTC) y cierre corrido ±30 min.
- Ops/sem esperadas: L1a y L1b 7/sem; L1c ≈ la mitad.
- Expectativa escrita antes de correr: la Tabla 8 del paper da break-even sin apalancamiento de 3, 7 y 10 pb por trade,
  debajo de 14 pb RT; espero **refutada** con costos.

### Nota L1 posterior a la corrida (2026-11-29 23:20, sin cambio de reglas)
Tabla 1 del paper leída después de correr (debí leerla antes): horas de apertura en EST = Bitfinex 9:05, Bitstamp 9:00, CEX.IO 9:00,
Coinbase 9:40, Kraken 9:15 (14:00-14:40 UTC). La apertura declarada (14:30 UTC) cae dentro del rango; la variante de robustez 14:00 UTC
(= Bitstamp/CEX.IO) ya estaba corrida: L1a Sharpe −4,86, neto −0,128 %/trade; L1c −3,37. L1b no usa la apertura. El veredicto no cambia.
No se agregan reglas ni N.

## L17 · Bouri, Lau, Saeed, Wang y Zhao (2021), IRFA 76:101784 (commit antes de correr, 2026-11-29 23:25)
Fuente: versión aceptada (KAR Kent), ec. (1)-(5), §4 (procedimiento rolling) y §5 pasos 1-5.

Fijado por el paper:
- Activo BTC (Bitstamp spot en el paper). Acá **BTCUSDT perpetuo**. Día = 00:00-24:00 UTC (el paper usa días de 290 puntos de 5 min sin hora de corte distinta).
- CIDR y_t(u) = 100·(log P_t(u) − log P_t(0)).
- FPCA en una ventana móvil de **S = 182 días** (t−181 … t), K = mínimo número de componentes que explica **≥ 90 %** de la varianza.
- **FPAR**: para cada score, Ljung-Box; si rechaza independencia al 5 %, AR(1) y pronóstico a 1 día; si no, score pronosticado = 0 (curva = media funcional).
- Pronóstico ŷ_{t+1}(u) = μ(u) + Σ θ̂_j φ_j(u). u_min = argmin ŷ; u_max = argmax de ŷ truncada antes de u_min. Long en u_min, salida en u_max, el mismo día. **Solo long** (restricción del paper). Si u_max = u_min: no opera.
- Es **una regla** (FPAR, S=182, la principal del paper): **N += 1**. No corro Fmean, FPES ni S=365 (no se eligen ni se suman).

Declarado por mí (el paper no lo fija para estos datos):
- Grilla **15 min** (no tengo 5 min en `round4_data.pkl`): 97 puntos por día, P(k) = open de la vela 15m k (k = 0 … 95) y P(96) = open de las 00:00 del día siguiente.
- Ljung-Box con **lag 1** (default de `Box.test` en R, que es lo que usa el paper).
- AR(1) por OLS con constante sobre los scores de la ventana.
- Ejecución: entrada al open de la vela u_min, salida al open de la vela u_max (harness `trades_from_signals`, señal en la vela anterior). Funding real si la posición cruza 08/16 UTC.
- Tamaño 1× nocional. Costos como el marco común (0,14 % RT principal; la entrada/salida a hora fija no permite esperar un límite).
- Robustez ±20 % (no elige): S = 146 y S = 218.
- Ops/sem esperadas ≈ 6-7. Expectativa escrita antes de correr: **refutada** (el paper con 0,03 % de fee ya pierde un tercio del Sharpe; su curva se aplana después de 2017).

N vigente tras L17: **514**. N §2.2-bis (reglas corridas del registro): **4** (L1a, L1b, L1c, L17); se reporta además con 18 (filas del registro) como cota conservadora.

## L18 · Wu y Pinsky (2026), JRFM 19(9):692 (commit antes de correr, 2026-11-29 23:33)
Fuente: open access MDPI, abstract, §3.2-3.3 (ec. 3, definición de sesiones), §4.1 (ec. 5-6).

Fijado por el paper:
- Día de 24 h partido en dos sesiones de 12 h. Con inicio del «día» a la hora h UTC: noche = h+12 (día t−1) → h (día t); día = h → h+12 (día t).
- R_{t,s} = retorno simple compuesto de la sesión (close a close horario).
- Posiciones por sesión en {−1, 0, +1}, sin apalancamiento: Long = +1; Reversal = −sign(R_{t−1,s}) usando la sesión **del mismo tipo** del día anterior (la de día no mira la noche inmediata). Si el retorno rezagado es 0 o no existe: cash.
- Reglas seleccionadas por el paper (muestra completa 2016-2025, abstract y §5), dos reglas, **cada una se juzga por separado (N += 2)**, ninguna se elige:
  - **L18a** BTC, h = **08:00 UTC**, (Noche, Día) = (Reversal, Reversal).
  - **L18b** ETH, h = **05:00 UTC**, (Noche, Día) = (Long, Reversal).
- No corro las otras 298 combinaciones ni la regla BTC que el paper elige con 2016-2020 (no se eligen ni se suman).

Declarado por mí (el paper no lo fija para estos datos):
- Activos **BTCUSDT y ETHUSDT perpetuos** de Binance (el paper usa Kraken spot USD).
- Precios: open de la vela 15m que empieza en cada hora de sesión (= close de la anterior). Señal con el retorno de la sesión previa del mismo tipo, conocido al inicio de la sesión.
- Sesiones consecutivas con el mismo signo se mantienen como **una sola posición** (sin pagar costos por sesión); un cambio de signo cierra y abre (costo de salida + entrada), pasar a cash cierra. Cada posición continua = 1 trade.
- Funding real cuando la posición cruza 00/08/16 UTC. Tamaño 1× nocional.
- Costos del marco común (0,14 % RT principal, 0,075 % maker como cota optimista, ×2).
- Robustez ±20 % (no elige): h ± 1 hora (BTC 07 y 09 UTC; ETH 04 y 06 UTC).
- Ops/sem esperadas: L18a ≈ 3,5-7 (cambia de signo ~la mitad de las sesiones); L18b ≈ 3,5 (la noche siempre long, se corta cuando el día es short).
- Expectativa escrita antes de correr: **refutada** (el paper usa 0-2 pb sin funding; holdout BTC falla).

N vigente tras L18: **516**. N §2.2-bis (reglas corridas del registro): **6** (L1a-c, L17, L18a, L18b); se reporta además con 18 (filas del registro).

## L15 · Bianchi, Babiak y Dickerson (2022), JBF / Riksbank WP 413 (commit antes de correr, 2026-11-29 23:36)
Fuente: WP 413 (mayo 2022), §2.1 (datos y universo), §2.2 (ec. 1, ordenamientos, costos), §3.1 (estrategia condicional).

Fijado por el paper:
- Día 00:00 UTC. Retorno de ayer r_{i,t−1:t} (cierre a cierre); posición de t a t+1; rebalanceo diario.
- Universo: cada mes, los **100 pares más líquidos** por la media del **ratio de Amihud** del mes anterior (|r| / volumen en USD), con **≥ 365 días** de historia; sin stablecoins, oro ni wrapped.
- Volumen sin tendencia (ec. 1) con **m = 30**: v = log V_t − log(media de V_{t−1..t−30}), estandarizado por el desvío del log del volumen en la misma ventana.
- Doble orden: primero 3 grupos por r_{t−1:t}; dentro de cada uno, 3 subgrupos por v_t (contemporáneo al retorno).
- **L15**: reversión condicionada a volumen bajo, **equal-weighted**: long el subgrupo (retorno bajo, volumen bajo), short (retorno alto, volumen bajo). **N += 1**.
- No corro: VW (sin market cap point-in-time; no se sustituye), volumen alto, m = 60 ni las decenas univariadas.

Declarado por mí:
- Datos: `~/.cache/opentrading_round5/allperps_daily.pkl` (data.binance.vision, 923 perpetuos USDT-M con deslistados, cierre 1d, volumen en USDT, funding). Precio = perpetuo de Binance, no agregado de CryptoCompare.
- Exclusión de stablecoins/oro por símbolo base: USDC, BUSD, TUSD, FDUSD, DAI, USDP, PAXG, XAUT, y los que empiezan con «1000» se mantienen (son memecoins).
- Pesos: long 1/n_L cada uno sobre 0,5 del nocional, short 1/n_S sobre 0,5 (dollar-neutral, bruto 1×). Si un lado queda vacío, ese día no opera.
- Ejecución al cierre del día t (el mismo cierre que define la señal, como el paper; con datos de cierre no hay otra opción). Lo declaro como optimista y reporto además, solo como robustez, la entrada al cierre de t+1 (una vela de retraso).
- Costos: 0,14 % RT = 0,07 % por lado × Σ|Δw| diario; maker 0,0375 % por lado; ×2. Funding diario real de cada par: long paga, short cobra.
- «Trades» = cada alta de un par en un lado (entrada). ops/sem = altas / semanas.
- Par deslistado: sale en su último cierre.
- Robustez ±20 % (no elige): m = 24 y m = 36; entrada con un día de retraso.
- Expectativa escrita antes de correr: **refutada** o débil; con rebalanceo diario el giro es alto y el bruto por pata en perpetuos líquidos debería ser chico.

N vigente tras L15: **517**. N §2.2-bis (reglas corridas): **7**; también con 18 filas del registro.

## L2 · Wen, Bouri, Xu y Zhao (2022), NAJEF 62:101733 (commit antes de correr, 2026-11-29 23:47)
Fuente: versión SSRN 4080253 (rev. 14-jun-2022), §2 ec. (1), §3.1-3.2 ec. (4)-(6), §5.1 ec. (8) y Tabla 7.

Fijado por el paper:
- Día GMT partido en 24 retornos horarios: r_i = log p_i − log p_{i−1}, p_0 = precio a las 00:00 → r_i es la hora [(i−1):00, i:00) UTC.
- Regresión r_j = α + β·r_i (mismo día, i < j); β estimado con ventana **expansiva re-estimada cada mes** (esquema OOS §3.2).
- Regla ec. (8): en la hora j, long si β·r_i ≥ 0 y short si β·r_i < 0; se cierra al final de la hora j. 1 trade por día y por par.
- Pares: los que el paper declara con valor económico en §5.1 / Tabla 7 (excluye él mismo r3~r17 y r10~r11): **L2a r3→r5, L2b r3→r15, L2c r8→r22, L2d r12→r13, L2e r22→r23**. Cada uno se juzga por separado (**N += 5**); no se elige ninguno.

Declarado por mí:
- Activo **BTCUSDT perpetuo** de Binance (el paper usa Bitstamp spot). Precios: open de las velas 15m en la hora en punto.
- β: OLS expansivo desde el primer día de datos; el β usado en el mes m se estima con todos los días anteriores al mes m. Calentamiento: sin trades antes de que haya 180 días de estimación.
- Entrada al open de la hora j (= cierre de la hora j−1, la señal r_i ya se conoce porque i < j y, en r22→r23, i termina justo cuando empieza j), salida al open de la hora j+1. Funding real si la hora cruza 00/08/16 UTC (solo L2c termina 22:00: no cruza). Tamaño 1× nocional.
- Costos del marco común (0,14 % RT, 0,075 % maker, ×2).
- Robustez ±20 % (no elige): entrada 15 min tarde (3 de 4 velas de la hora j).
- Ops/sem esperadas: 7 por par.
- Expectativa escrita antes de correr: **refutada**. La Tabla 7 del paper da 2-9 pb brutos por día, por debajo de 14 pb RT.

N vigente tras L2: **522**. N §2.2-bis (reglas corridas): **12** (L1a-c, L17, L18a-b, L15, L2a-e); también con 18 filas del registro.

## L19 · Long, Zaremba, Demir, Szczygielski y Vasenin (2020), FRL 35:101566 (commit antes de correr, 2026-11-30 00:00)
Fuente: versión de autor (repository.up.ac.za), §2 ec. (1), §3.1 y §4.1 (Tabla 2).

Fijado por el paper:
- SEAS_{i,t} = (1/20)·(R_{i,t−7} + R_{i,t−14} + … + R_{i,t−140}), R = log-retorno diario cierre a cierre.
- Cada día: ranking de todas las monedas por SEAS, **quintiles**, long-short **equal-weighted** Q5 (SEAS alto) menos Q1 (SEAS bajo); retorno del día siguiente; rebalanceo diario.
- Mínimo 20 monedas en el corte para operar ese día; precio > 0,005 USD; volumen > 0.
- **L19**: solo EW. **N += 1**. No corro VW (sin market cap point-in-time; no se sustituye) ni las ventanas 5/10/25/52 semanas que el paper menciona solo para el factor UMD.

Declarado por mí (valor único, antes de correr):
- Datos: `~/.cache/opentrading_round5/allperps_daily.pkl` (mismo que L15: perpetuos USDT-M de data.binance.vision con deslistados, cierre 1d 00:00 UTC, funding real). Exclusión de stablecoins/oro igual que L15.
- Universo: el paper toma las 150 mayores por market cap de dic-2019 (sesgo de supervivencia). Sin market cap, uso point-in-time **los 150 perpetuos con mayor volumen medio en USDT de los 30 días previos** (t−30…t−1), con SEAS completo (20 observaciones, ≥ 141 días de historia).
- Pesos: long 0,5/n_L, short −0,5/n_S (dollar-neutral, bruto 1×). Ejecución al cierre de t, el mismo que define la señal (la señal usa R hasta t−7, así que no hay mirada adelante; el día t no entra en SEAS).
- Costos: 0,07 % por lado × Σ|Δw| diario; maker 0,0375 % por lado; ×2. Funding real (long paga, short cobra). Trades = altas de un par en un lado. Par deslistado: sale en su último cierre.
- Robustez ±20 % (no elige): 16 y 24 semanas; entrada con un día de retraso.
- Expectativa escrita antes de correr: **refutada**. El giro diario de quintiles con SEAS ruidoso es alto (≈ 1×/día); 0,31 %/día bruto de 2016-2019 en alts chicas difícilmente sobrevive en perpetuos líquidos 2020-2026 con 14 pb por vuelta.

N vigente tras L19: **524** (523 + 1). N §2.2-bis (reglas corridas): **14** (L1a-c, L17, L18a-b, L15, L2a-e, B1, L19); también con 21 filas del registro.

## L21 · Cortese (2021), Ledger 6:58-80, «On the Intraday Behavior of Bitcoin» (commit antes de correr, 2026-11-30 00:15)
Fuente: PDF open access (ledgerjournal.org, artículo 213), §4.3, Tabla 5 y Fig. 10.
- **Señal (literal, §4.3):** al cierre de cada barra de 2 h, si el retorno de esa barra fue negativo → long; si fue positivo → short.
  Umbral k = 0 σ (el de la Fig. 10, «a trade gets executed every two hours»). Retorno exactamente 0 → sin posición.
- **Horizonte:** se cierra tras una barra de 2 h. Tamaño fijo 1 unidad, sin compounding (como el paper).
- **Mercado:** BTCUSDT perpetuo Binance (el paper usa BTC/USD Bitstamp; es el único activo del paper).
- **Lo que el paper no fija, declarado con valor único:** barras de 2 h alineadas a 00:00 UTC (00, 02, …, 22); entrada al open de la
  barra siguiente (= close de la barra de señal); barras consecutivas con la misma señal se unen en una sola posición y pagan un solo RT
  (misma exposición que el paper, que abre y cierra en el mismo precio).
- **Robustez declarada (no elige):** barras desplazadas ±1 h (01, 03, …) y regla literal sin unir (un RT por barra).
- **No se corre** el resto de la grilla de la Tabla 5 (7 timeframes × 6 umbrales).
- Marco común: IS 2020-01-01 → 2026-05-31, OOS reportado, WF 730/182, costos 0,14 % RT + funding / 0,075 % maker / ×2.
- DSR v2: N vigente **526** (= 525 + L21) y N §2.2-bis = **15** reglas corridas del registro (y N = 25 filas del registro, informativo).

## L6 · Liu, Tsyvinski y Wu (2022), JF 77(2), «Common risk factors in cryptocurrency» (T-39, commit antes de correr, 2026-11-30 00:15)
Fuente: versión Yale (economics.yale.edu, LiuTsyvinskiWu2019), §2 (datos y semanas), Tabla 2, §3.2 y Tabla 4 (momentum), §4 (CMOM, nota 7).

Fijado por el paper:
- Semanas de calendario: cada año en 52 semanas; la 1.ª son los primeros 7 días del año; las 51 primeras tienen 7 días y la última
  tiene los últimos 8 días (9 en año bisiesto). Retornos semanales desde cierres diarios.
- Universo: monedas con precio, volumen y market cap; se excluyen las de **market cap < USD 1.000.000**. Variables no-retorno
  winsorizadas al 1/99 % cada semana (aquí solo afecta al market cap usado como peso).
- Señal **r_{3,0}** = retorno de las 3 semanas de formación (la de mayor spread 5−1 y la elegida por los autores para CMOM, nota 7).
- Cada semana: quintiles por r_{3,0}; portafolios **value-weighted** (market cap del último día de la semana de formación);
  **L6 = Q5 − Q1**, se mantiene la semana siguiente; rebalanceo semanal. **N += 1**. No corro r_{1,0}, r_{2,0}, r_{4,0}, CMOM 30/40/30,
  CSMB ni las versiones EW/terciles del apéndice.

Declarado por mí (valor único, antes de correr):
- Precios: perpetuos USDT-M de Binance, `~/.cache/opentrading_round5/allperps_daily.pkl` (cierre 1d 00:00 UTC, con deslistados,
  funding real); exclusión de stablecoins/oro igual que L15/L19. El paper usa el precio agregado de CoinMarketCap.
- Market cap point-in-time: snapshots semanales históricos de CoinMarketCap (domingos, top 1.500, endpoint público
  `api.coinmarketcap.com/data-api/v3/cryptocurrency/listings/historical`, 2019-06-02 → hoy, en `~/.cache/opentrading_round9/cmc/`).
  Market cap en el último día de la semana de formación = market cap del último snapshot ≤ ese día × (cierre Binance ese día /
  cierre Binance el día del snapshot) (oferta constante ≤ 6 días). Fuera del top 1.500 de CMC = sin market cap = fuera del universo.
- Cruce de símbolos: base del perpetuo sin el prefijo de multiplicador (1000, 10000, 1000000, 1M) contra el símbolo de CMC; si el
  símbolo se repite en CMC, el de mejor rank; se descarta el par en esa semana si el precio CMC y el de Binance/multiplicador
  difieren más de ×2 (colisión de símbolo).
- Historia mínima: precio Binance en el último día de la semana w−3 y de la semana w (r_{3,0} completo). Mínimo 20 monedas para operar.
- Pesos: long 0,5 × mcap_i/Σmcap en Q5, short −0,5 × mcap_i/Σmcap en Q1 (dollar-neutral, bruto 1×), comprados al cierre del
  último día de la semana de formación (el mismo cierre de la señal, como el paper) y **mantenidos sin rebalancear** dentro de la semana
  (las posiciones derivan con el precio); MTM diario. Rebalanceo al cierre del último día de cada semana.
- Costos: 0,07 % por lado × Σ|Δw| en cada rebalanceo (Δ contra los pesos derivados); maker 0,0375 %; ×2. Funding real diario
  (long paga, short cobra) sobre la exposición derivada. Par deslistado: sale en su último cierre. Trades = altas de un par en un lado.
- Robustez ±20 % (no elige): entrada con un día de retraso; equal-weighted (solo informativo, no cuenta en N).
- Correlación con X7: si |ρ diaria| ≥ 0,5, §2.2-bis no aplica a L6 (pedido de @lead en T-39) y lo digo en el resultado.
- Expectativa escrita antes de correr: **refutada**. El 4,1 %/semana es 2014-2018 con monedas chicas; en perpetuos líquidos con VW
  dominado por BTC/ETH el spread debería ser mucho menor; el giro semanal de quintiles cuesta ~1,5-2× nocional por semana.

N vigente tras L6: **527** (526 + 1). N §2.2-bis (reglas corridas): **16** (… L21, L6); también con 25 filas del registro.
L3 (Zaremba et al. 2021) se pre-registra aparte cuando lea el texto completo (§3-4).

## L3 · Zaremba, Bilgin, Long, Mercik y Szczygielski (2021), IRFA 78:101908 (T-39, commit antes de correr, 2026-11-30 00:20)
Fuente: versión publicada open access (CC BY) leída en ScienceDirect desde el Chrome de la persona: §3 (datos, filtros, ec. 1) y
Tabla 3 con su nota (§4.2). No leí §5 (momentum en las monedas grandes): **no se corre** esa parte.

Fijado por el paper:
- Señal ec. (1): LRET_{i,t} = ln P_{i,t−1} − ln P_{i,t−2} (retorno del último día); predice el retorno del día t.
- Universo: todas las monedas con precio, volumen y market cap; sin precio 0; **≥ 20 semanas de historia**; log-retornos winsorizados a ±200 %.
  Sin filtro de tamaño ni liquidez.
- Quintiles diarios por LRET; estrategia High−Low del paper tiene retorno negativo (−2,96 %/día VW, −12,99 %/día EW, 2015-2021), así
  que la regla operable es **long Low, short High** (reversión), rebalanceo diario.
- Tabla 3 reporta las dos ponderaciones y el paper no elige: **L3a value-weighted** (market cap del día anterior) y **L3b equal-weighted**.
  Se juzgan por separado. **N += 2**.

Declarado por mí (valor único, antes de correr):
- Datos, exclusiones, market cap PIT (snapshots CMC × ratio de precio) y cruce de símbolos: iguales a L6. Universo = perpetuos con
  market cap CMC ese día (top 1.500) y ≥ 140 días de precio Binance. Sin mínimo de USD 1 M (el paper no lo pone). Mínimo 20 monedas.
- Pesos: long 0,5 en Q1 (LRET bajo), short −0,5 en Q5 (LRET alto), dentro de cada pata por market cap (L3a) o iguales (L3b).
  Ejecución al cierre del día t−1 (el mismo cierre que cierra LRET, como el paper); robustez: entrada con un día de retraso.
- Costos, funding, trades, deslistados: igual que L15/L19 (`run_round9f.run`, rebalanceo diario contra pesos objetivo).
- Expectativa escrita antes de correr: **refutada** las dos. Es la misma reversión diaria de L15 sin el filtro de volumen; L15 dio
  bruto −0,5 pb/día en perpetuos. El −13 %/día EW del paper viene de miles de monedas ilíquidas que Binance no lista.

N vigente tras L3: **529** (527 + 2). N §2.2-bis (reglas corridas): **18**; también con 25 filas del registro.
