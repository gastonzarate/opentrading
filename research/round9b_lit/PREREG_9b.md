# Ronda 9b (T-36) · réplicas literales de papers · pre-registro

Autor @quant, 2026-11-29. Commiteado **antes de correr** cualquier réplica. Registro de papers en
`research/literature/REGISTRY_9b.md`. Este documento solo crece: lo fijado no se edita; cada réplica nueva entra con su commit
antes de correrla.

## Marco común (el de PREREG_9.md de T-35, sin cambios)
- Datos: velas 15m fapi Binance USDT-M de `round4_data.pkl` (set de T-12/T-31), funding real. Harness `research/round4_hf/hf_lib.py`
  (entrada en la barra siguiente a la señal, MTM diario por día UTC).
- IS 2020-01-01 → 2026-05-31. OOS 2026-06-01 → hoy: se reporta, ya está mirado, **no decide nada**.
- WF 730/182 desde 2022-01-01: regla sin parámetros estimados → misma regla en cada segmento; se reporta Sharpe del WF.
- Sharpe diario MTM √365 con ceros. Bajista = BTC diario < SMA200 (día anterior).
- Costos: principal **0,14 % RT** + funding; **0,075 % RT maker** como cota; **×2** (0,28 %).
- ±20 %: solo robustez, nunca elige.
- Correlación diaria IS con la 6, X7, R7c y F1 (mismas series que T-35).
- DSR v2 (`research/validation/dsr.py`) dos veces: (a) **N vigente** = 522 (último de T-35 al commitear) + reglas de 9b corridas (con B1: 523; si T-35 sube su N en paralelo, se usa la suma al correr);
  (b) **N §2.2-bis = papers de REGISTRY.md (18) + REGISTRY_9b.md (14, sin contar la fila B15 «de T-35») = 32**.
- Veredicto: **edge** si pasa CRITERIO §5.1 con N vigente; **débil** si WF SR > 0 y costos×2 ≥ 0 pero falla otra; **refutada** si
  WF SR ≤ 0 o costos×2 < 0.

## B1 · Caporale y Plastun (2019), CESifo WP 7917, «Momentum effects … after one-day abnormal returns»
Fuente: §2 ec. (1)-(5); §3 Tablas 3-6 y «Strategy 1 / Strategy 2» (p. 8).

Fijado por el paper:
- Activos: BTC y ETH (LTC no está en nuestro universo). Acá **BTCUSDT y ETHUSDT perpetuos**.
- Retorno diario R_i = Close_i / Open_i − 1 (ec. 1).
- Sobrerreacción positiva: R_i > media_n + k·σ_n; negativa: R_i < media_n − k·σ_n (ec. 2-5). **k = 2 BTC, k = 1,5 ETH.**
- Hora de detección (Tablas 3-4, «timing of overreaction»): BTC+ 18:00, BTC− 16:00, ETH+ 12:00, ETH− 13:00.
- Ventanas del día siguiente (Tablas 3-4): BTC+ contrarian desde el inicio hasta 16:00; BTC− momentum hasta 11:00;
  ETH+ momentum hasta 21:00; ETH− contrarian hasta el fin del día.
- **B1a = Strategy 1**: si a la hora de detección el retorno open→hora ya cruza el umbral del día, entrar en la dirección de la
  sobrerreacción a esa hora y cerrar al fin del día. Se evalúa primero la dirección cuya hora llega antes; una sola posición por día y par.
- **B1b = Strategy 2**: si el día d (R_d completo) fue sobrerreacción, abrir al inicio de d+1 en la dirección indicada por Tablas 3-4
  (momentum o contrarian) y cerrar a la hora de la tabla.
- Tamaño: 1 posición sin apalancamiento por trade; con 2 pares cada uno lleva 1/2 del capital (serie diaria / 2).
- **Regla juzgada = B1 = B1a + B1b juntas** en BTC y ETH (el set que el paper propone en p. 8). **N += 1.** B1a y B1b se
  reportan por separado solo como descomposición: no se juzgan ni se eligen (si se eligiera una, N += 2 y no corresponde).
- B1a y B1b no se pisan en el mismo par (B1a cierra a las 24:00, B1b abre a las 00:00).

Declarado por mí (el paper no lo fija en lo leído, pp. 1-12):
- **Huso: UTC** (día 00:00-24:00 UTC; horas de Tablas 3-4 leídas en UTC).
- **n = 30 días** previos al día i (excluye el día i), media y σ muestrales (ddof = 1). Valor único; ±20 % (n = 24 y 36) solo robustez.
- Precios: open de la vela 15m que empieza a cada hora (= close de la anterior). Señal de B1a con la vela que cierra a la hora de
  detección → entrada a la hora de detección (decisión con datos cerrados). Señal de B1b con la vela 23:45 de d → entrada 00:00 de d+1.
- Costo principal 0,14 % RT taker (entradas a hora fija), 0,075 % maker como cota.
- Robustez (no elige): n ±20 % y hora de detección/salida +1 h.
- Frecuencia esperada con los conteos del paper (Tablas 5-6): (95 + 115) eventos / 140 sem ≈ 1,5/sem por estrategia; ≈ 3/sem B1.
