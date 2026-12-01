# Libro de hipótesis de señal — OpenTrading

> Documento vivo. Última actualización: 2026-07-14.
> Objetivo: buscar un **edge informacional** en cripto (no análisis técnico, que ya
> dio expectativa negativa). Flujo de trabajo: **idear → validar con evidencia →
> converger → recién ahí decidir si va al bot.** Nada de acá está implementado.

---

## 1. Cómo leer el score

Cada hipótesis se puntúa en 6 dimensiones (0–5) y se pondera. La escala **no** mide
"cuánto va a ganar" — mide **qué tan buena es la apuesta de dedicarle tiempo a
backtestearla**. Una idea con score alto es una que, si el edge existe, lo vamos a
poder *probar rápido, barato y sin autoengaño*.

| Dimensión | Peso | Qué pregunta |
|---|---|---|
| **Mecanismo** | 25% | ¿Hay una razón estructural clara de *por qué* debería funcionar? ¿O es data-mining? |
| **Lag / persistencia** | 20% | ¿Por qué el edge no se arbitra al instante? ¿Hay un retardo estructural que lo sostenga? |
| **Falsabilidad** | 15% | ¿Se puede *matar* rápido con un test limpio? (una idea que no se puede refutar no sirve) |
| **Costo de test** | 15% | Inverso al esfuerzo. 5 = data que ya bajamos; 1 = feed nuevo y difícil. |
| **Novedad / anti-crowding** | 15% | ¿Nadie lo usa? Si medio mundo ya lo mira, el edge ya se pagó. |
| **Retorno potencial** | 10% | Magnitud plausible del edge *si* es real. |

> **Filtro extra de fit con nuestro bot:** OpenTrading corre en un *scheduler*
> (minutos), no es un HFT sub-segundo. Las señales de **horas/días** encajan; las de
> **segundos/minutos** (microestructura pura) pueden ser reales pero **no las podemos
> ejecutar** con nuestra arquitectura. Eso baja mucho el atractivo práctico de las
> Tier 2, aunque el score de la idea en sí sea decente.

> **Sobre "cuánto podríamos ganar":** salvo #6 (que ya tiene backtest real), los
> números de las hipótesis nuevas son **expectativas a priori, NO medidas**. Están
> para ordenar prioridades, no para creerles. El número real sale recién después de
> backtestear.

---

## 2. El hallazgo de la ronda 2: la familia "entropía / sorpresa"

De 630 ideas generadas, 359 eran territorio nuevo (fuera de la ronda 1), y
**convergieron solas a una familia coherente** que no habíamos tocado.

**Tesis unificadora:** *el mercado se rompe justo cuando una distribución que
normalmente es diversa/ruidosa colapsa a un solo modo.* Una sola timezone operando,
un solo market-maker mecánico cotizando, una sola narrativa en los launchpads, un
solo origen de fondeo. **Concentración = fragilidad, y se mide *antes* de que
reaccione el precio** — con entropía de Shannon, divergencia KL, información mutua o
entropía de permutación. Es un ángulo que casi nadie usa en cripto retail.

---

## 3. Shortlist rankeada

| # | Hipótesis | Tier | Score | Fit bot | Estado |
|---|---|---|---|---|---|
| 2 | Cross-stablecoin Peg Synchronization | 🟢 1 | 4.3 | ✅ alto | ❌ **REFUTADA** (detector coincidente, no predictor) |
| 1 | Timezone Handoff Volume-Entropy | 🟢 1 | 3.9 | ✅ alto | ⚠️ **DÉBIL PERO REAL** (Sharpe 0.43; sirve de filtro de régimen) |
| 6 | Blob-fee KL Surprise | 🔵 3 | **3.7** | ✅ alto | media-alta |
| 3 | Quote-Lifetime Entropy Collapse | 🟡 2 | **3.6** | ⚠️ bajo (HFT) | media |
| 4 | Iceberg Absorption Surprise | 🟡 2 | **3.5** | ⚠️ bajo (HFT) | media |
| 7 | GPU-Spot → DePIN Spillover | 🔵 3 | **3.5** | ✅ alto | media-alta |
| 5 | Depth-Update Coupling (layering) | 🟡 2 | **3.2** | ⚠️ bajo (HFT) | baja-media |

---

## 4. Las hipótesis en detalle

### #2 — Cross-stablecoin Peg Synchronization · 🟢 Tier 1 · Score 4.3

> 🔴 **VERDICTO BACKTEST (2026-07-14): REFUTADA como predictor.** Data 1h 2022–2026,
> 5 stablecoins. El sanity check pasó (LUNA z=+6.98, SVB/USDC z=+1.60 → *detecta* el
> estrés), pero el test predictivo falló entero: event-study diff ON−OFF ≈ +0.011%
> (nulo, no-monotónico), IC continuo −0.007 (signo equivocado), permutación p=0.91,
> OOS cambia de signo (H1 +0.023 / H2 −0.040). **Es un detector coincidente de
> estrés, no un predictor adelantado** — para cuando los pegs se sincronizan, la vol
> ya está acá. Útil como confirmación risk-off, NO como alpha. Descartada.

**Cómo funciona (fácil).** Cada stablecoin (USDT, USDC, DAI, FDUSD…) tiene su propio
riel de emisión/redención y sus propios bancos. En condiciones normales, cada peg se
mueve con ruido *propio* e independiente. Pero **los mismos market-makers arbitran
todos los pegs a la vez**. Cuando ese capital compartido se retira (susto bancario,
estrés de funding), los pegs empiezan a **temblar todos juntos**. Esa sincronización
—que se mide con *información mutua* entre los pegs— se dispara **antes** de que
estalle la volatilidad de BTC/ETH. Es una señal de **estrés sistémico → subí cash /
reducí exposición / comprá volatilidad**.

**Score.**
- Mecanismo 4.5 — muy sólido y económico: capital de arbitraje compartido.
- Lag 4.0 — el estrés se propaga en horas.
- Falsabilidad 5.0 — **tiene chequeo de cordura incorporado**: debe encenderse sí o
  sí en SVB/USDC-depeg (mar-2023), FTX (nov-2022), LUNA (may-2022). Si no se
  enciende ahí, la hipótesis está muerta. Limpísimo.
- Costo test 4.5 — klines de pares stablecoin en Binance spot, gratis.
- Novedad 4.0 — la info mutua entre pegs casi no se usa en retail.
- Retorno 3.5.

**Cuánto podríamos ganar (prior).** No es una máquina de imprimir direccional; es una
señal **defensiva de timing**. Su valor es *evitar drawdowns* (salir antes del pico
de vol) y opcionalmente *comprar vol barata* antes del salto. Bien calibrada, el
aporte típico de una señal de riesgo así es recortar la peor caída y mejorar el
Sharpe general — no un % anual aislado.

**Qué hace falta.** (1) Panel 1-min 2022–2025 de 4–5 pares stablecoin. (2) Info
mutua rolling + z-score. (3) Sanity check en SVB/FTX/LUNA. (4) Event-study de vol
forward de BTC/ETH condicionada a la señal. **Todo con data que ya sabemos bajar.**

---

### #1 — Timezone Handoff Volume-Entropy Continuation · 🟢 Tier 1 · Score 3.9

> 🟡 **VERDICTO BACKTEST (2026-07-14): DÉBIL PERO REAL.** Data 1h 2022–2026, 5
> símbolos (8.125 filas símbolo·día). Gradiente monotónico correcto: CONCENTRADO →
> continuación (+0.097%/día), NEUTRO ~0, DIFUSO → reversión (−0.078%). IC continuo
> +0.021 con **permutación p=0.025** (efecto real). OOS consistente: ambas mitades
> positivas (H1 +0.031% / H2 +0.164%). P&L BTC operable: 393 trades, win 51%, avg
> +0.168%, +43% total en ~4,5a, **Sharpe 0.43**. Conclusión: efecto genuino pero
> demasiado chico para operarla sola; el valor real es como **variable de régimen**
> (concentración→momentum / difusión→reversión) para condicionar otras señales.

**Cómo funciona (fácil).** Cripto opera 24/7, pero la liquidez y la atención rotan
entre las horas laborales de Asia / Europa / EE.UU. Para cada día calculás la
**entropía de Shannon** de cómo se reparte el volumen por hora. Cuando esa entropía
**colapsa** (el volumen se concentró en una sola sesión), significa que ese día lo
manejó **una sola región operando sobre información local** (una noticia local, un
desk local reposicionándose) que los que dormían en otras zonas todavía no
procesaron. Predicción: ese movimiento **continúa** en la apertura de la región
siguiente.

**Score.**
- Mecanismo 3.5 — razonable, pero el "continuation" puede solaparse con momentum
  intradía ya conocido.
- Lag 3.5 — el handoff entre sesiones es un lag real de horas.
- Falsabilidad 5.0 — test trivial por buckets (z-score de entropía × sesión dominante).
- Costo test 5.0 — **solo velas 1h que ya bajamos.** La más barata de todas.
- Novedad 3.5 — la entropía de volumen es semi-novel; el momentum de sesión no tanto.
- Retorno 3.0.

**Cuánto podríamos ganar (prior).** Edge direccional chico pero de alta frecuencia
(hay un "handoff" todos los días). Si el efecto de continuación aguanta, se puede
componer seguido. Prior: modesto pero constante.

**Qué hace falta.** 3+ años de velas 1h de BTC/ETH + 10 alts líquidas. Entropía diaria
de volumen + z-score 30d + tag de sesión dominante + retornos con signo de sesión.
Bucketear retorno de la sesión siguiente por (tercil de z-score × sesión). **Se puede
probar esta semana.**

---

### #6 — Blob-fee KL Surprise (rotación risk-on a L2) · 🔵 Tier 3 · Score 3.7

> 🔴 **VERDICTO BACKTEST (2026-07-15): REFUTADA.** Backfill propio del blob-fee horario
> vía RPC público (Dencun mar-2024 → jul-2026, 20.374 muestras) + klines ARB/OP/BTC.
> Señal = surprise firmado del log-fee (6h vs baseline 30d). La tesis (blob surprise →
> L2 *le gana* a BTC) NO se cumple a 24h (IC ~0). En ventanas SOLAPADAS aparecía un
> efecto inverso fuerte (blob spike → L2 *pierde* vs BTC, 96h t=−6.26), pero el verify
> con **muestras NO-solapadas** (n=206 independientes) lo evaporó: t=−0.19, IC cambia
> de signo, OOS H1 +0.90% vs H2 −1.29%. El "efecto" era artefacto de autocorrelación de
> ventanas solapadas. Sin edge. Scripts: bt_blob_l2.py, bt_blob_verify.py, blob_backfill.py.

**Cómo funciona (fácil).** Desde EIP-4844, el espacio de "blobs" en Ethereum se
cobra con un mecanismo **totalmente desacoplado** del gas de ejecución. Entonces un
salto en el fee de blobs es una lectura *limpia* de que los rollups (Base, Arbitrum,
etc.) están posteando más batches → **más actividad especulativa retail en L2**
(oleadas de memecoins/airdrops/mints). Medís la **sorpresa** de ese fee con
divergencia KL (distribución reciente vs baseline de 30 días) y, cuando sorprende al
alza, **te ponés long una canasta de tokens L2 (ARB/OP) contra BTC**.

**Score.** Mecanismo 4.0 · Lag 3.5 · Falsabilidad 4.0 · Costo test 2.5 (data
on-chain de blobs vía Dune/RPC — feed nuevo) · Novedad 4.5 (casi nadie lo mira) ·
Retorno 3.5.

**Cuánto podríamos ganar (prior).** Las rotaciones L2 vs BTC pueden ser jugosas
(betas altos). Prior media-alta *si* el lead-lag se confirma. Riesgo: los tokens L2
son volátiles y la señal puede llegar tarde.

**Qué hace falta.** Reconstruir la sorpresa KL horaria del blob-fee desde mar-2024
(RPC/Etherscan/Dune) + velas de ARB/OP/ETH/BTC. Regresión de retorno forward 1/2/4d
de la canasta L2 − BTC sobre la sorpresa firmada, controlando por funding y vol.
**Requiere montar un feed on-chain nuevo.**

---

### #3 — Quote-Lifetime Entropy Collapse (QLEC) · 🟡 Tier 2 · Score 3.6

**Cómo funciona (fácil).** La liquidez sana es una *ecología diversa*: límites de
retail pacientes, arbitrajistas, varios MMs con cadencias distintas, icebergs. Eso
produce una distribución **ancha** (alta entropía) de "cuánto tiempo vive cada precio
en el tope del book". Cuando la liquidez informada y paciente se retira antes de un
movimiento, queda solo un **monocultivo de bots MM** repriceando mecánicamente → la
entropía de esos tiempos de vida **colapsa**. Eso anticipa vol/movimiento en los
próximos 15–60 min.

**Score.** Mecanismo 4.0 · Lag 3.0 (edge de minutos, territorio HFT) · Falsabilidad
4.0 · Costo test 2.5 (reconstruir bookTicker histórico, pesado) · Novedad 4.5 ·
Retorno 3.5.

**⚠️ Fit bot bajo:** horizonte de minutos → nuestro scheduler no lo ejecuta bien.

**Cuánto podríamos ganar (prior).** Media, pero **capturarla requiere infra de baja
latencia** que hoy no tenemos. Más útil como *filtro de régimen* (no operar cuando la
liquidez es monocultivo) que como señal de entrada.

**Qué hace falta.** bookTicker + aggTrades históricos de data.binance.vision;
reconstruir entropía rolling de lifetimes + z-score; medir vol/retorno forward
condicionado al desbalance de agresor. Procesamiento pesado.

---

### #4 — Iceberg Absorption Surprise (IAS) · 🟡 Tier 2 · Score 3.5

**Cómo funciona (fácil).** Un jugador informado grande que quiere acumular sin
señalizarse usa un **iceberg**: muestra solo la punta y la recarga tras cada fill. El
book lo esconde, pero **la cinta de trades lo delata**: mucho volumen agresivo pega
contra un nivel y el precio **no logra atravesarlo**. Esa "absorción" (volumen
ejecutado ≫ profundidad visible, con precio clavado) revela un iceberg defendiendo un
nivel → drift forward hacia el lado defendido.

**Score.** Mecanismo 4.0 · Lag 3.0 · Falsabilidad 4.0 · Costo test 2.5 · Novedad 4.0
· Retorno 3.5. **⚠️ Fit bot bajo (minutos).**

**Cuánto podríamos ganar (prior).** Media. Buen mecanismo, pero mismo problema de
latencia que QLEC.

**Qué hace falta.** aggTrades + bookDepth snapshots; detectar episodios de absorción
(ratio alto, precio clavado); medir retorno forward 10/20/30 min vs control de mismo
volumen sin absorción.

---

### #7 — GPU-Spot → DePIN Spillover · 🔵 Tier 3 · Score 3.5

**Cómo funciona (fácil).** Las redes DePIN de cómputo descentralizado (Render, Akash,
etc.) monetizan el spread entre su costo marginal y el precio del cloud centralizado.
Cuando el **precio spot de alquiler de GPUs** (H100/A100 en Vast.ai/RunPod) sube, el
arbitraje de sustitución se ensancha y las cargas migran a la oferta descentralizada
más barata → sube la utilización y el valor del token. Como **los traders de cripto
no miran precios de GPU**, hay un lag de varios días → long canasta de tokens
compute-DePIN.

**Score.** Mecanismo 3.5 · **Lag 4.0** (lag real y grande — nadie mira ese dato) ·
Falsabilidad 3.5 · Costo test 1.5 (historia de GPU spot es fina/difícil) · **Novedad
5.0** (nadie lo usa) · Retorno 3.5.

**Cuánto podríamos ganar (prior).** Media-alta *si* el lead-lag se confirma con
Granger; es de las más originales. Riesgo principal: **conseguir historia confiable
de precios de GPU** es el cuello de botella.

**Qué hace falta.** Índice diario de precio GPU-hora (H100/A100) desde ~2023 (Vast.ai/
RunPod). Alinear a retornos de tokens. Primero lead-lag/Granger para confirmar que el
hardware **lidera** (no solo co-mueve); después event-study.

---

### #5 — Depth-Update Coupling / Layering TE · 🟡 Tier 2 · Score 3.2

**Cómo funciona (fácil).** Participantes independientes cotizando en varios niveles
del book producen cambios de tamaño casi independientes. Un **spoofer** que arma una
pared falsa postea y cancela órdenes grandes *coordinadas* en varios niveles del mismo
lado para simular presión. Esa coordinación se detecta con **información mutua** entre
los cambios de nivel: cuando salta sin agresión real detrás, es una pared falsa →
señal **contraria** (el precio irá al lado opuesto de la pared).

**Score.** Mecanismo 3.5 · Lag 2.5 (segundos–minutos) · Falsabilidad 3.5 · Costo test
2.0 (depth diffs, muy pesado) · Novedad 4.5 · Retorno 3.0. **⚠️ Fit bot bajo.**

**Cuánto podríamos ganar (prior).** Baja-media; mucho ruido y territorio HFT. La menos
prioritaria del lote.

**Qué hace falta.** Reconstruir @depth diffs; info mutua/transfer-entropy cross-nivel;
definir eventos de layering con baja agresión real; medir retorno forward 1/5/15 min
controlando por desbalance de agresor.

---

## 4b. Convergencia ronda 2 (630 ideas → 2026-07-15)

Las 630 ideas de la ronda 2 (que se habían cortado sin converger por el límite de
sesión) se convergieron inline. Distribución por necesidad de data: onchain 405,
orderbook 132, external 40, **klines 53**. Tras filtrar temas de ronda 1 y las ya
testeadas quedaron 9 klines-testeables nuevas y 157 onchain nuevas.

**Hallazgo meta:** la frontera nueva es **percolación / colapso de entropía en una
red** como medidor de fragilidad — cuando un sistema diverso (memecoins, whales,
blockspace, builders, co-compras same-block) colapsa a un solo modo sincronizado, es
frágil. El tema se repite en ~6 ideas independientes.

### Shortlist convergida (rankeada por testeable-ya × mecanismo × novedad)

**🟢 Tier A — klines, testeable ya con data que tenemos:**
1. **Memecoin Co-Movement Percolation** — 🔴 **REFUTADA (2026-07-15).** Klines 1h de
   DOGE/SHIB/PEPE/FLOKI/BONK/WIF (2024-03→2026-07). Medidas de sincronización: PC1-share,
   avg-corr, giant-component. El efecto en ventanas solapadas (24h diff −0.185% t=−2.39)
   murió con muestras NO-solapadas (t=−0.18, IC +0.014, perm p=0.65, OOS inconsistente);
   a 72h nada. Además falla la premisa: **PC1-share promedia 0.83** (los memecoins ya
   están casi siempre sincronizados) → no hay estado "disperso" para contrastar. Sin
   edge. Script: bt_memecoin_percolation.py.
2. **00:00 UTC Synchronization Impulse** — 🔴 **REFUTADO (2026-07-18).** BTC 15m 2022→2026.
   Hay reversión intradía genérica (vela 15m revierte en 1-4h, t=−2.9), pero el CONTROL
   de las 12:00 revierte igual/más (t=−3.3) → 00:00 no es especial (no es reloj
   Schelling), y la magnitud (~0.05%) la come el spread. Premisa falsa. Script: bt_midnight_impulse.py.
3. **Gold→BTC Rotation Backlog (Little's Law)** — 🔴 **REFUTADO (2026-07-18).** PAXG (gold
   proxy) + BTC diario 2020→2026, 8 combos (k,m). Ninguna significativa ni consistente:
   IC no-solapado errático, permutación nunca <0.05 (mejor p=0.068 = ruido de comparaciones
   múltiples), OOS sin robustez. Sin rotación predecible. Script: bt_gold_btc.py.

**🔵 Tier B — necesitan data onchain (más esfuerzo, veta rica del mismo tema):**
4. **Whale flows (proxy: exchange netflow)** — 🔴 **REFUTADO (2026-07-21, BigQuery).** Netflow
   neto de ETH hacia/desde ~20 wallets de exchange (transactions, 2023-26). IC ~0 en 1/3/7d,
   no-solapado sin señal, permutación p=0.3-0.8. (La percolación de co-compras a nivel swap
   —versión completa— no se corrió: query más cara + prior bajísimo.) Script: bq_whale_netflow.py.
5. **Blockspace Condensation (Bose-Einstein)** — 🔴 **REFUTADO (2026-07-21, BigQuery).** Concentración
   diaria del gas por contrato (entropy/top1-share/HHI, crypto_ethereum, 2023-26, 107GB escaneados).
   IC de vol con SIGNO INVERTIDO (más concentración → menos vol forward), IC de retorno nulo en
   no-solapado (t=−2.03 a 7d se evapora). Script: bq_blockspace.py.
6. **Builder-share entropy collapse** — 🔴 **REFUTADO (2026-07-18).** Data conseguida gratis
   vía RPC (builder auto-identificado en `extraData`, ej. "Titan"). 12 meses, entropía diaria
   de builders vs fwd ETH vol: IC solapado 0.15-0.20 pero **no-solapado ~0.03, permutación
   p=0.40**. Otro espejismo de ventanas solapadas. Script: bt_builder_entropy.py.

### Rutas de data GRATIS encontradas (20-agent hunt, 2026-07-18) — desbloquean Tier B
- **Whale/co-buy percolation + Blockspace condensation** → **BigQuery público** `bigquery-public-data.crypto_ethereum` (genesis→hoy, 1TB/mes gratis, Sandbox sin tarjeta) para flujos y gas-por-contrato; labels vía `dawsbot/eth-labels` (115k, MIT) + `0xB10C/ofac` (point-in-time). Requiere que el usuario arme un GCP Sandbox (no puedo correr queries sin sus credenciales).
- **#7 Coin-M OI largo** → **Bybit V5 API** (gratis, sin key) — usado para el re-test de #7 arriba.
- **GPU→DePIN** → ⛔ sigue sin fuente: no hay historia gratis de precios *spot* de GPU (solo list-price coarse vía Wayback Lambda/CoreWeave 2019-23, o empezar a loguear hoy).
- Whale-labels de pago (Arkham/Nansen) NO hacen falta: BigQuery + repos MIT cubren el caso gratis.

### Microestructura order-book (research-only — horizonte HFT, el scheduler no ejecuta)
Data confirmada gratis en data.binance.vision (aggTrades/bookTicker).
- **Bet-size round-number mass** — 🔴 **REFUTADO (2026-07-18).** 20 días BTC aggTrades.
  RoundMass no predice fade (IC ~0; y es solo ~3% del volumen). SizeEntropy→vol tiene
  IC −0.165 pero SIGNO INVERTIDO y coincidente. Script: bt_betsize.py.
- QLEC / Iceberg / Layering — sin testear (data más pesada: bookTicker + depth; mismo
  mal-fit HFT y, dado el patrón 12/12, null casi seguro).

### Critical Slowing Down / Early-Warning Signals (familia genérica) — 🔴 REFUTADA (2026-07-21)
Cubre ~5 ideas onchain de ronda 2 (fallos judiciales, DePIN util, churn de operadores,
pre-graduación). Test genérico en BTC: la señal canónica **AR1 (autocorrelación) es nula**
(IC −0.02, no-solapado −0.03, perm p=0.65). La varianza "predice" vol forward pero es
**solo vol-clustering** (var ≡ vol actual, partial=NaN) — trivial, no alpha. Las DOS
meta-familias de ronda 2 (percolación/entropía Y critical-slowing/EWS) refutadas. Script: bt_critical_slowing.py.

### #7-GPU→DePIN — ⛔ data-gated (historia de precios GPU spot fina/no confiable).

**Recomendación:** testear **#1 (Memecoin Percolation)** primero — es klines, encaja
con el bot, y es la instancia más limpia y accionable del tema meta.

## 4c. Ideas bespoke-data (RWA / DePIN / PoR) — 2026-07-21

Investigadas + testeadas en el loop principal (los 3 agentes de scouting murieron por
límite de sesión; se hizo directo con DefiLlama/BigQuery/REST).

- **RWA / Tokenized T-Bill Rotation** — 🟡 **DÉBIL / INCONCLUSIVA.** Basket de AUM de
  treasuries tokenizados (Ondo/Superstate/OpenEden/Matrixdock/Securitize, DefiLlama,
  ~$9.5B, período maduro desde 2024-07). Señal = flujo diario del AUM (z-score). Signo
  CORRECTO (inflow a treasuries → cripto abajo) y consistente en BTC-7d (no-solapado
  IC −0.107, ambas mitades OOS negativas), pero NO significativa (permutación p=0.13) y
  historia madura corta (~1a). Mecanismo real, señal chica, sub-powered. Revisitar
  cuando crezca la historia. Script: bt_rwa_rotation.py.
- **DePIN Usage-Burn** — ⛔ **data-gated.** Los tokens DePIN líquidos (Render/Helium/
  Akash) no tienen serie de burn/uso en agregadores gratis (404 en DefiLlama fees); vive
  en APIs por-red (Solana/Cosmos), integración bespoke c/u. Los que sí (Filecoin/GEODNET)
  son proxies malos o ilíquidos. No testeable limpio sin armado por-red.
- **Proof-of-Reserves Sawtooth** — ⛔ **data-gated + sub-powered.** No hay historia diaria
  gratis de reservas de exchanges (DefiLlama da solo snapshot actual); armarla vía BigQuery
  captura solo ETH (se pierde BTC/otras cadenas), + fechas de PoR bespoke + pocos eventos
  (~mensuales). No hay ruta limpia.

## 4d. Insight meta + stablecoin-flow (2026-07-21)

- **Stablecoin Supply Flow → BTC** — 🟡 **DÉBIL/INCONCLUSIVA.** Minteo neto de stablecoins
  (DefiLlama supply 2020-26) vs BTC forward. 7d: signo correcto (minteo→BTC arriba, +1.37%
  vs +0.72% resto), OOS ambas mitades positivas, pero perm p=0.099 (no significativa). 3d nulo.
  Script: bt_stablecoin_flow.py.

**INSIGHT META (el hallazgo más útil de la búsqueda):** las hipótesis se parten en dos
familias con destinos opuestos:
- **FLUJO / OFERTA / posicionamiento** (#6 funding-dispersion, #1 timezone, RWA-rotation,
  stablecoin-flow): señal **REAL** — #6 fuerte, el resto débil-pero-con-signo-correcto-y-OOS-consistente.
- **ESTRUCTURA / topología de red** (percolación, entropía, mutual-info, critical-slowing-down,
  builder, blockspace): **NULOS puros** — se evaporan en el verify no-solapado o tienen signo invertido.

⇒ El edge en cripto líquido vive en **flujo/posicionamiento/oferta**, no en estadística de
topología. Implica: (a) dejar de perseguir ideas "de física de redes"; (b) el próximo tiro con
mejor prior es un **ENSEMBLE de las señales de flujo independientes** (#6 + stablecoin-flow +
RWA), que por ser todas signo-correcto y de fuentes distintas podrían sumar (a diferencia de
#6+#1, que mezcló una señal de flujo con una de régimen y no sumó).

## 4e. Flow Ensemble + reality-check de #6 (2026-07-22)

- **Flow Ensemble (#6 + stablecoin-flow)** — 🔴 **NO SUMAN.** Sharpe daily-rebalanced
  2021-2026: #6-short-only 0.00, stablecoin-dir −0.37, ensemble −0.39 (peor). Las señales
  de flujo no se apilan. Script: bt_flow_ensemble.py.
- **Reality-check de #6 (importante):** sobre el ciclo COMPLETO de 5,5 años (con bull runs)
  #6 como short-only da **Sharpe ~0** (vs 2.0 en la ventana bear 2025-26). Su P&L es
  **regime-dependiente** — sangra como solo-short en bull markets. La validación de #6 (IC/
  event-study direccional) es real, pero convertirla en P&L positivo depende del régimen +
  tailwind de funding + sizing. NO es un always-short money-printer. (El test omitió el
  funding-credit → subestima algo a #6, pero el punto del régimen se sostiene.) El
  forward-test en vivo es justo lo que mide si el régimen ACTUAL le sirve.

## 5. Estado de las validadas (contexto)

| # | Hipótesis | Veredicto | Números |
|---|---|---|---|
| **#6** | Funding Dispersion Collapse | ✅ **Edge chico pero real** (doble-verificado) | Backtest 1,34a: **+44%/año, Sharpe 2.0, maxDD −15%**, neto de fees+funding. Bate 8× al short indiscriminado (Sharpe 0.35) → el timing es real. **PERO** muestra de 1 solo régimen bajista + in-sample → expectativa realista descontada ~15–25%/año. Falta forward-test + muestra alcista. |
| **#7** | Coin-Margined Convexity | 🟡 **CONFIRMADA (2021-23) pero DECAÍDA (2024+) — no operable hoy** | Re-test con **6 años** de OI de **Bybit V5** (gratis, sin key; inverse BTCUSD vs linear BTCUSDT). Tesis confirmada: share coin-M alto → downside forward amplificado. 7d: IC=+0.30, no-solapado +0.30, permutación **p=0.000**, marginal sobre vol actual (parcial +0.25), y aguanta en período maduro (2021-05+, sin data naciente, p=0.000). PERO en **2024+ el IC cae a +0.06 (parcial +0.05, no-solapado +0.004)** → el edge se arbitró/decayó. Mecanismo real, no tradeable ahora. La 1ª vez fallaba por los ~30d de Binance. Scripts: bt_coinm_bybit.py, bt_coinm_verify2.py. |

> Detalle del método de #6/#7 y del estado de la ideación: ver memoria
> `signal-research-state`.

---

## 6. Recomendación (actualizada 2026-07-14 tras backtestear #1 y #2)

Estado del embudo Tier 1: **#2 refutada** (detector coincidente, no predictor); **#1
débil pero real** (Sharpe 0.43 — no operable sola, sí valiosa como filtro de régimen).

**Lección metodológica:** el score a priori (#2 tenía 4.3, el más alto) **no predijo
el resultado**. Confirma que el score ordena *qué probar*, no *qué gana* — el dato
manda. Dos de tres validadas (#2, #7) cayeron; el patrón hasta ahora es que los edges
sobrevivientes (#6, #1) son **reales pero chicos**, no máquinas de imprimir.

### Backtests adicionales (2026-07-14)

- **Combinar #6 + #1 (filtro de régimen) → ❌ NO MEJORA.** Filtrar el short de #6 por
  el régimen de #1 baja el Sharpe (1.81 baseline → 1.35 excl-concentrado / 1.41
  solo-difuso). #6 rinde parejo en todos los regímenes (retorno-short: concentrado
  +0.28% / neutro +0.53% / difuso +0.24%). **Hallazgo:** #6 es **robusta a régimen**,
  no necesita condicionamiento; los dos edges no son sinérgicos. Combinación cerrada.
- **Weekend/CME-gap reversal (del pool de 630) → ❌ REFUTADA.** IC +0.065 (signo
  equivocado: los findes *continúan*, no revierten), permutación p=0.86, P&L fadeando
  el finde −85% total / Sharpe −0.80. Descartada.

### Estado del embudo (6 hipótesis testeadas)

| Hipótesis | Veredicto |
|---|---|
| #6 Funding Dispersion | ✅ edge operable real (Sharpe ~1.8, robusto a régimen) |
| #1 Timezone Entropy | ⚠️ real pero flojo (Sharpe 0.43), no combina con #6 |
| #7 Coin-M Convexity | ❌ data insuficiente |
| #2 Peg Synchronization | ❌ detector coincidente, no predictor |
| #6+#1 combinación | ❌ no mejora |
| Weekend reversal | ❌ refutada |

**Lectura:** en cripto líquido los edges direccionales fáciles ya están arbitrados;
solo #6 sobrevive con edge operable. Seguir perforando ideas klines-only especulativas
tiene rendimiento decreciente (4 de las últimas 5 murieron).

### Recomendación (2026-07-14)

1. **Forward-test de #6 en demo** — es la ÚNICA con edge operable confirmado.
   Validarla en vivo fuera de muestra es el paso de mayor valor/riesgo-bajo.
2. **Ideas no-testeadas de mayor esfuerzo** (blob L2, microestructura order-book):
   requieren montar feeds de data nuevos; abordarlas solo si se decide invertir en eso.
3. **Dejar de perforar ideas klines-only especulativas** — el embudo muestra
   rendimiento decreciente.

---

## 4f. Ronda dirigida "familia flujo/posicionamiento" (2026-08-11)

Tras el insight meta (flujo/posicionamiento = señal real; topología = nulo), se generó
una tanda **dirigida** a la familia flujo, priorizando ideas testeables con **data gratis**.
6 candidatas (F1–F6), scoreadas con el framework de §1. Recon de datos primero (clave:
casi todo lo que mató candidatas antes fue *disponibilidad de datos*). Cada una corrió la
batería completa (event-study + IC continuo + **verify no-solapado** + permutación + OOS +
control por vol) en un agente separado.

| # | Idea | Fuente | Score prior | Veredicto |
|---|---|---|---|---|
| F1 | ETF spot flujo neto (T+1) | Farside/SoSoValue | 3.95 | ⛔ **DATA-GATED** (Farside 403, SoSoValue/Yahoo/CoinGlass bloqueados desde el entorno; requiere CSV manual del usuario) |
| F2 | Skew 25Δ opciones (risk reversal) | Deribit | 3.90 | ⛔ **DATA-GATED** (Deribit público da skew solo del snapshot actual; trade-history es ventana rodante ~24-36h → sin historia reconstruible). Snapshot hoy: BTC/ETH en put-skew (estado normal). Ruta: forward-collect diario o vendor pago (Laevitas/Amberdata). |
| F3 | Base spot-perp (contrarian / carry-unwind) | Binance premiumIndexKlines | 3.83 | ❌ **REFUTADO**. 5.5a. Contrarian: único efecto IC~0.05 a 1d, falla permutación (p=0.066/0.17) y OOS (todo en 2020-22). Carry-unwind: **signo invertido** (base colapsa → rebota, no continúa). Script bt_spot_perp_basis.py |
| F4 | Overhang de unlocks/vesting | DefiLlama datasets `/emissions` | 3.83 | ❌ **REFUTADO** (null bien-powered: 175 protocolos, 1544 eventos, 112 tokens). CAR pre/post negativos PERO **placebo con fechas random da igual de negativo (p=0.57)** → es el drift genérico de alts vs BTC, no el unlock. No monótono en tamaño, se anula OOS 2025-26. Mata la frontera "oferta forzada con fecha" de ronda 1. Script bt_unlock_overhang.py (+ unlock_cache.pkl) |
| F5 | DVOL (vol implícita = miedo) | Deribit get_volatility_index_data | 3.80 | 🟡 **DÉBIL-REAL**. Miedo alto→rebota, complacencia→floja (mean-reversion). IC level +0.07/+0.12 (1d→7d), **sobrevive no-solapado y control por vol** (no es vol realizada). Peros: IC chico (~0.1), permutación pasa solo la pata baja-DVOL, buckets discretos no-sig, "spike" es artefacto. VRP (impl−real) mejor en ETH. **Feature de régimen, no gatillo standalone.** Candidato a combinar con #6. Script bt_dvol.py |
| F6 | Divergencia OI-precio | Bybit V5 OI | 3.58 | ❌ **REFUTADO**. BTC null limpio (perm p 0.41-0.92). ETH susurro (IC -0.04) pero no-sig (mejor p=0.054) y **signo contrario al mecanismo**. Ningún cuadrante sobrevive. Script bt_oi_price_divergence.py |

**Resultado de la ronda:** 3 refutadas (F3/F4/F6), 2 data-gated (F1/F2), 1 débil-real (F5).
Cero edges operables nuevos. **F5 (DVOL) es el único sobreviviente** — un feature de
régimen/posicionamiento con el mismo perfil que #1 (real pero flojo), candidato a
condicionar #6 (ej. no shortear con miedo ya extremo).

**Corrección importante a ronda 1:** la frontera "oferta forzada con fecha" (unlocks),
que la ideación había marcado como ganadora, **nunca se había backtesteado — ahora sí, y
es null** (F4, placebo decisivo). La ideación ordena qué probar, no qué gana (otra vez).

**Refinamiento del insight meta:** dentro de la propia familia flujo, la mayoría también
muere. Lo que sobrevive es **posicionamiento/sentimiento medido por derivados** (#6 funding,
F5 vol implícita) — no los flujos de oferta on-chain (unlocks, stablecoin) ni la base/OI.
El edge fino vive en el *posicionamiento apalancado de derivados*, no en la contabilidad de oferta.

---

## 4g. Ronda "grey-hat / backdoor legal" (2026-08-11)

Brief: hipótesis rebuscadas de *info pública leída de forma astuta* (timing, metadata, colas,
filtraciones de infra). Línea roja explícita: solo data pública/observable — NADA de insider/MNPI,
acceso no autorizado, explotar vulnerabilidades, ni MEV/sandwich contra usuarios. Recon de datos
primero; 3 candidatas con historia pública testeadas en agentes separados, batería rigurosa completa.

| # | Idea | Fuente | Veredicto |
|---|---|---|---|
| L7 | **Mirror Hyperliquid smart-money** (posiciones+PnL públicos por wallet) | Hyperliquid info API + leaderboard (stats-data) | 🟡 **DÉBIL (→refutado)**. Universo 41.463 wallets (52% con PnL negativo → NO survivor-only); pool final 138 wallets, 171k fills BTC/ETH. Walk-forward estricto (rank por Sharpe de closedPnl in-sample → net-bias OOS → IC causal next-hour). Top IC +0.075 > random +0.014 > bottom −0.052 (eje de skill real), persistencia +0.18. PERO **placebo p=0.32 (falla <0.05)**, IC ~0.07 horario no sobrevive fees, solo 3 ventanas cortas (fetch cortado por rate-limit a 355/600 wallets). Sugestivo pero underpowered; el "más vivo de los muertos" — un re-run con más wallets/ventanas/historia PODRÍA moverlo. Scripts bt_hyperliquid_smartmoney.py / bt_analyze_cached.py |
| L4 | **Tether "autorizado-no-emitido"** (balance de tesorería) | BigQuery crypto_ethereum.token_transfers | ❌ **REFUTADO** (null contundente). 8a de balance de tesorería (0x5754…b949, 342GB facturados). IC negativo y minúsculo (signo AL REVÉS del mecanismo "dry powder"). Non-solapado |t|<1.3, permutación todos p>0.2. Es serie DISTINTA del supply circulante (corr −0.10, no es reempaquetado) pero cero edge incremental. Script bt_tether_treasury.py |
| L3 | **Cola de validadores ETH** (oferta de venta futura con delay de protocolo) | beaconcha.in (gated) / BigQuery (proxy) | ⚠️ **entrada REFUTADA / salida DATA-GATED**. La cola de SALIDA (el verdadero mecanismo) vive en la beacon chain y todas las fuentes gratis piden auth ahora (beaconcha.in/rated/Dune) → necesita API key GRATIS de beaconcha.in. Proxy testeable: flujo de depósitos al contrato de staking (BigQuery, 190GB, 2021-26 n=2002) → IC~0, permutación p>0.23 → REFUTADO. Script bt_eth_staking_flow.py |

**Resultado:** 0 edges operables. L4 refutado limpio; L3 entrada refutada (salida pendiente de key gratis);
L7 débil/underpowered pero con estructura sugestiva (único candidato a re-run más profundo).

**Aprendizajes:**
- Las ideas de *timing puro* más jugosas (mempool whale-deposit, listing-leak, cert-transparency)
  no tienen historia para backtestear → requieren **forward-collection desde hoy**, no se pueden validar retro.
- El acceso gratis a data on-chain "seria" se está cerrando: beaconcha.in y Etherscan ahora piden key;
  BigQuery público sigue siendo la mejor vía gratis que queda.
- Refuerza el patrón: el posicionamiento por DERIVADOS (funding #6, vol implícita F5) sigue siendo lo único
  con señal; los flujos de oferta on-chain (unlocks, Tether, staking) dan null tras null.

---

## 4h. #6.1 dos-lados (long+short) — 2026-08-11 · ❌ EMPEORA, no adoptar

Test: agregar la pata LONG espejo a #6 (long cuando funding muy NEGATIVO + dispersión comprimida =
"crowded shorts → squeeze"). Sin parámetros nuevos, pura simetría. BTC 2020-02→2026-08, neto de
fees 0.08% RT + crédito de funding. Script bt_exploit6_twosided.py.

**Resultado inequívoco: la pata long es lastre neto y destruye el edge bear de #6.**

| Variante | Sharpe (1x) | annRet (1x) | maxDD (1x) | N | win |
|---|---|---|---|---|---|
| #6 short-only | +0.09 | -1.22% | -56.8% | 338 | 50.3% |
| #6.1 two-sided | **-0.09** | -11.70% | -78.1% | 579 | 48.9% |

- **Por régimen (clave):** #6 short-only en BEAR = +236% (3x), Sharpe +0.90 — ES el motor. #6.1 lo
  convierte en -115% (los longs compran "crowded shorts" que siguen cayendo). En BULL ninguna funciona
  (#6.1 pierde un poco más). La simetría NO tapa el sangrado bull y canibaliza el alfa bear.
- **Pata long aislada:** 241 trades, win 45.6%, -148% acumulado (3x). Empíricamente el thesis
  "funding muy negativo → long" NO se sostiene.
- OOS ambas mitades: #6.1 peor que #6 en las dos. Sin período que rescate la pata long.

**DOS CONCLUSIONES:**
1. **#6 queda SHORT-ONLY.** La simetría es empíricamente falsa acá.
2. **Dato duro sobre #6:** sobre el ciclo completo #6 short-only es apenas break-even (Sharpe +0.09,
   annRet -1.2% 1x); TODO su alfa vive en BEAR (Sharpe +0.90) y sangra en BULL (Sharpe -0.31 a -0.64).
   → #6 es un "cosechador de downtrend", no un money-maker all-weather. **El próximo paso de valor NO es
   más simetría sino un GATE DE RÉGIMEN**: correr #6 solo cuando px<200d MA (donde tiene Sharpe +0.90).
   Un parámetro conocido, bajo riesgo de overfit, y la separación bull/bear es enorme y limpia.
3. **Apalancamiento:** 3x notional-fijo sobre el ciclo completo = RUINA (maxDD -97% #6, >-100% #6.1).
   El sizing en vivo (risk 1%/trade) es mucho más conservador que "3x siempre", pero confirma que
   apalancar #6 sin gate de régimen es jugar a que no venga el bull.

---

## 4i. Barrido de 10 variantes de #6 (2026-08-11) — dataset compartido, P&L 5.5y, batería por régimen

10 agentes paralelos, cada uno una variante, sobre shared_funding.pkl + shared_klines.pkl (13 syms, 2019-2026).
Todos net de 0.08% RT + crédito de funding, Sharpe 1x, split BULL/BEAR (200dMA). Baseline #6 short-only: full-cycle Sharpe ~+0.09/0.16, BEAR ~+0.90-1.08, BULL negativo. Scripts bt6v1..v10 en scratchpad.

| v | Variante | Veredicto | Resultado clave |
|---|---|---|---|
| **1** | **Gate de régimen** (short solo px<MA) | ✅ **MEJORA** | Sharpe +0.10→**+0.45** (50dMA) / +0.39 (100dMA); maxDD −56%→−26/−32%; annRet neg→+5%. Los 4 filtros coinciden (meseta). El 200d "de manual" es el MÁS FLOJO; la ventaja está en los filtros RÁPIDOS (50-100d = pullback de corto plazo). 100d = el más balanceado (retiene 93% del alfa bear). |
| **2** | **Reglas de salida** | ✅ **MEJORA** | Stop catástrofe 9%→**4%** ~triplica Sharpe (+0.16→**+0.49**), maxDD −59%→−45%. Meseta estable (4-5% en todo el grid), aguanta ambas mitades. TP no ayuda; trailing PERJUDICA (y ojo: un trailing "mágico" +1.57 era look-ahead de fills en gaps → corregido a gap-aware colapsó a −0.31). Cost-sensitive: se degrada >0.18% RT. |
| 3 | Mapa de robustez | ✅ **ROBUSTO** (validación) | Umbrales (0.5,−0.25) en meseta suave, valores en vivo CONSERVADORES (no pico de suerte). 29/30 celdas bear positivas. Ventana 30 es el óptimo del eje (magnitud algo sensible) pero signo robusto. #6 NO está overfitteado. |
| 4 | Tamaño por convicción | ❌ **PEOR** | La "strength" está DESCORRELACIONADA del P&L (Spearman ≈0); las señales fuertes ganan MENOS seguido (41% vs 54% win). El Sharpe full-cycle "mejora" pero es trampa (todo en período viejo, revierte OOS, empeora bear). Usar tamaño FLAT. |
| 5 | Moneda cross-sectional | ❌ **PEOR** full-cycle | Sharpe +0.09→−0.26. Nuance: en BEAR shortear la alt más crowded rinde más (Sharpe 1.28 vs 0.99, +163% vs +80%) pero el bull bleed lo tapa + iliquidez alts. Curiosidad bear-only. |
| 6 | Canasta de alts | 🟡 **SIN CAMBIO** | Fragilidad cruda mayor en alts (bear +27% vs +19%) pero es VOL extra, no señal: Sharpe sube solo +0.02-0.05, no estable en N. No arregla el defecto. |
| 7 | Ablación de dispersión | ✅ **DISPERSIÓN APORTA** (validación) | #6-completo bate a common-only en TODO (Sharpe +0.09 vs −0.21). PERO ningún término solo funciona; la novedad es la CONJUNCIÓN (AND-gate) que poda las peores entradas (win 49→50%, avg/trade −0.55%→−0.14%). |
| **8** | **Aceleración de funding** | ✅ **MEJORA** (V2) | Entrar cuando el crowding SE DA VUELTA (cchg<0): Sharpe +0.27, maxDD −34%. Entrar mientras SUBE (cchg>0) = desastre (−0.58). Overlay bull-safe (misma familia que el gate: evita shortear la suba). En BEAR el level-base sigue mejor. |
| 9 | Filtro DVOL (F5) | 🟡 **SIN CAMBIO** | Muestra 2021+ (base ya ~0 edge). Deltas minúsculas y no-monótonas (ruido). Solo leve baja de maxDD (−58→−48/53%) apoyada en 24-97 días → no confiable. |
| 10 | Vol-targeting | ❌ **PEOR** | Backfire elegante: el edge de #6 vive en ALTA vol (crashes); el inverse-vol achica la posición justo cuando el short paga. Retornos correlacionados POSITIVO con vol → vol-targeting está al revés acá. |

### Síntesis
- **Dos mejoras robustas e independientes (ortogonales → deberían STACKEAR):** (1) **gate de régimen** (WHEN: short solo en downtrend, 50-100dMA) y (2) **stop 4%** (HOW: control del left-tail). Una toca la entrada, la otra la salida.
- **Una tercera** (v8 rollover) ataca el mismo defecto que el gate (evitar shortear la suba) → posiblemente redundante con v1.
- **Dos validaciones fuertes:** #6 es robusto (v3) y la dispersión aporta vía la conjunción (v7).
- **Descartes útiles:** sizing por convicción (v4), cross-section (v5), canasta (v6), DVOL (v9), vol-target (v10) — no mejoran o empeoran.
- **Todo sigue siendo modesto (Sharpe <0.5), bear-dependiente y cost-sensitive.** Las mejoras son control de cola/bull-avoidance, NO mayor win-rate.
- **PRÓXIMO PASO:** combinar gate-de-régimen (100dMA) + stop-4% + sizing flat → "#6.2" y confirmar que stackean (esperado: Sharpe ~0.5-0.7, maxDD <−30%).

---

## 7. Dictámenes de @validacion (criterio: `research/validation/CRITERIO.md` v1)

### 7.1 #6.2 (exploit_6, funding dispersion, gate SMA100 + stop 4%) — 2026-11-29 · ❌ RECHAZADA como "validada"
Auditoría re-implementada desde `apps/genflows/exploits/funding_dispersion` (no reusa bt6v2, que se perdió con el scratchpad).
Datos Binance USDT-M públicos bajados 2026-11-29, BTC 2019-09-08 → 2026-11-28, sin días faltantes. Script: `research/validation/exploit6_audit.py`. Detalle: `research/validation/DICTAMEN_exploit6.md`.

| Prueba | Resultado | Pasa |
|---|---|---|
| Reproducción (0,08% RT) | Sharpe 0,60 vs +0,89 citado en config.py (maxDD −26% vs −45%); Δ 0,29, en el borde de ±0,3 | borde |
| Ciclo completo 0,14% RT + funding | +53%, Sharpe 0,52, maxDD −30%, 144 trades | ✅ |
| Costos ×2 (0,28%) | +33%, Sharpe 0,32 | ✅ |
| OOS verdadero (≥ 2026-08-12) | 1 trade, −0,16% | sin datos |
| Mitades H1 / H2 | +19% (0,35) / +34% (0,72); H1 90% en 2 trades | ✅ |
| Walk-forward 730/182 | Sharpe 0,26, +17% | ❌ (< 0,5) |
| ±20% por parámetro | peor z_window=24 → 0,20 (38% del central) | ❌ |
| Grilla 3×3 umbrales | 0,23–0,54 (common_z_min 0,6 ≈ 0,23) | ❌ |
| Sin 2 mejores trades | +36% | ✅ |
| Deflated Sharpe (N=50) | 0,50 | ❌ (< 0,90) |
| Regímenes | BTC<SMA200: +69% (Sharpe 1,07); BTC>SMA200: −16% (−0,62) | todo el PnL en bajista |
| Ops/semana | 0,38 promedio; 0,77 en bajista; 0,06 en alcista | — |

Lectura: edge real pero chico y frágil, dependiente del régimen bajista y de cómo se eligieron los parámetros (barrido 4i sobre toda la historia). Hoy BTC está bajo su SMA200 (desde 2026-11-12), el régimen donde la 6 rinde. Para re-evaluar: ≥ 30 trades OOS después del 2026-08-12 (~9 meses al ritmo bajista).

---

## Ronda 4 · alta frecuencia (@quant, T-6) — pre-registro 2026-11-29

Lista declarada ANTES de correr nada: `research/round4_hf/PREREG.md` (reglas, grillas y regla de veredicto).
11 hipótesis, **N = 95 variantes**, 6 pares USDT-M, 15m-4h, 0,14% RT + funding, OOS desde 2026-06-01
(no se mira al elegir variante), Sharpe diario, DSR con N=95. Código: `research/round4_hf/run_round4.py`.

Corrida 2026-11-29 15:44 (datos bajados 14:16 UTC). Salida: `research/round4_hf/out/results.json`.
Variante elegida = mejor Sharpe diario IS (2020-01-01 → 2026-05-31). PnL de portafolio = suma de netos /6 (1/6 por par).
DSR con N=95: **0,00 en las 11** (el mejor Sharpe IS es 0,40).

| id | hipótesis | N | variante elegida | trades IS | ops/sem | neto/trade | PnL port. IS | Sharpe IS | maxDD | mitades H1/H2 | costos ×2 | OOS (trades · neto/trade · Sharpe) | grilla >0 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 | reversión tras extremo 1h | 18 | k=3,5 · h=8 · long | 1.736 | 5,2 | +0,137% | +39,7% | 0,36 | −41% | +28,5 / +11,2 | −0,8% | 164 · +0,24% · 1,33 | 7/18 | **débil** |
| H2 | reversión tras extremo 4h | 9 | k=3 · h=1 | 1.494 | 4,5 | −0,173% | −43,2% | −0,43 | −46% | −37,7 / −5,5 | −78% | 133 · −0,20% · −1,16 | 0/9 | refutada |
| H3 | momentum de sesión EU→US | 6 | p=90 · salida 24:00 | 1.394 | 4,2 | +0,256% | +59,6% | 0,40 | −38% | +55,0 / +4,6 | +27,0% | 128 · +0,03% · 0,12 | 3/6 | **débil** |
| H4 | reversión de Asia en Europa | 6 | p=90 · salida 16:00 | 1.428 | 4,3 | −0,245% | −58,2% | −0,52 | −63% | −84,0 / +25,8 | −92% | 132 · −0,22% · −0,89 | 0/6 | refutada |
| H5 | deriva alrededor del cobro de funding | 9 | u=0,05% · pre | 3.043 | 9,1 | −0,095% | −48,0% | −0,63 | −53% | −43,9 / −4,2 | −119% | 0 · — · — | 0/9 | refutada |
| H6 | estacionalidad horaria rolling | 4 | L=180 · k=1 | 23.720 | 70,9 | −0,115% | −456% | −5,12 | −99% | −193 / −263 | −1.009% | 2.092 · −0,16% · −14,6 | 0/4 | refutada |
| H7 | capitulación 15m | 18 | v=5 · r=3 · h=16 | 8.548 | 25,6 | −0,101% | −144% | −0,80 | −82% | −23 / −121 | −343% | 747 · −0,13% · −1,69 | 0/18 | refutada |
| H8 | caída de OI + caída de precio | 9 | x=3% · y=2,5 | 1.260 | 3,8 | +0,045% | +9,4% | 0,16 | −14% | +5,5 / +4,0 | −20% | 47 · −0,23% · −1,83 | 2/9 | **débil** |
| H9 | ruptura del rango de apertura UTC | 4 | R=4 · salida 24:00 | 13.112 | 39,2 | −0,023% | −50,7% | −0,15 | −95% | +1,7 / −52,3 | −357% | 1.058 · −0,18% · −1,86 | 0/4 | refutada |
| H10 | reversión cross-section 6 pares | 6 | L=1h · H=8h | 14.460 | 43,2 | −0,161% | −387% | −2,46 | −98% | −181 / −206 | −724% | 1.292 · −0,22% · −8,77 | 0/6 | refutada |
| H11 | lead-lag BTC → alts 1h | 6 | k=3 · h=2 | 819 | 2,5 | −0,047% | −6,4% | −0,16 | −15% | +5,0 / −11,4 | −26% | 24 · +0,62% · 2,68 | 0/6 | refutada |

**Resultado: 0 edge, 3 débiles, 8 refutadas, N=95.** Ninguna candidata para @validacion en esta tanda.

Lectura:
- Los costos deciden: en 10 de 11 la media bruta por trade queda bajo 0,28% (2× costo; solo H3 la supera). Las de alta frecuencia
  (H6, H9, H10, H7) tienen bruto de 0,00-0,12% y pierden casi todo con 0,14% RT.
- H1 (comprar tras caída de ≥3,5σ en 1h, salir a 8h) es la única con algo en todas las mitades y OOS positivo
  (+0,24%/trade, 164 trades), pero falla Sharpe ≥1 (0,36), costos ×2 (−0,8%) y la grilla (7/18 positivas; el lado `both` pierde siempre).
  El PnL IS viene todo de mercado alcista: BTC>SMA200 941 trades a +0,35%/trade (+55,5%); BTC<SMA200 795 a −0,12% (−15,8%).
  Es lo opuesto a la 6 (correlación diaria −0,05). Un filtro de régimen sería una variante nueva, post hoc: si se prueba,
  va como hipótesis nueva de la ronda 4b con N acumulado (≥96) y con el OOS ya visto declarado como contaminado.
- H3 (seguir el movimiento de Europa si supera el p90, de 13:00 a 24:00 UTC) tiene +0,26%/trade y sobrevive costos ×2 (+27%),
  pero la mitad 2 casi no gana (+4,6%) y el OOS es plano (+0,03%/trade). También es alcista: bull +0,38%/trade, bear +0,08%.
- H8: +0,045%/trade, muy por debajo de 3× costo; OOS negativo.
- Correlación diaria con la 6 (`research/validation/out/exploit6_daily_returns.csv`): H1 −0,05, H3 +0,01, H8 −0,03 (calculada aparte: el worktree no tiene `research/validation/`, así que `corr_exploit6` sale null en results.json).
- H5 elegida (u=0,05%) no tiene trades OOS: con ese umbral no hubo señal entre 2026-06-01 y 2026-11-28.

### Ronda 4b · filtro BTC>SMA200 sobre H1 y H3 (@quant) — 2026-11-29

Pre-registro: `research/round4_hf/PREREG_4b.md` (commit cbdc4d9, antes de correr). Código: `research/round4_hf/run_round4b.py`,
salida `out/results_4b.json`. Idea post hoc (salió del desglose por régimen de la ronda 4): **N acumulado = 113**,
OOS desde 2026-06-01 **contaminado** (ya se miró en la ronda 4), prueba principal = **walk-forward 730/182**.
Filtro: el día d se opera solo si el cierre de BTC del día d−1 > SMA200 diaria. Hoy (2026-11-29) BTC está **bajo** la SMA200: el filtro no opera.

| id | variante elegida IS | trades IS | ops/sem (prom. · en días alcistas) | neto/trade | PnL IS | Sharpe IS | maxDD | H1 / H2 | costos ×2 | sin top-2 | grilla >0 | WF 730/182 (Sharpe · PnL · trades) | OOS contaminado | DSR N=113 | corr. 6 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1b | k=3,5 · h=24 · long | 844 | 2,5 · 4,6 | +0,94% | +132% | 1,19 | −18% | +91,8 / +40,5 | +112,6% | +113% | 12/12 (peor Sharpe 0,42) | **0,37** · +21,2% · 740 | 66 · +0,24% · 0,54 | 0,00 | −0,01 | **débil** |
| H3b | p=90 · salida 24:00 | 837 | 2,5 · 4,6 | +0,38% | +52% | 0,44 | −22% | +41,5 / +11,0 | +33,0% | +9,6% | 3/6 (las de 20:00 pierden) | **0,02** · +0,8% (−2,6% cortado en 2026-05-31) | 59 · +0,73% · 2,01 | 0,00 | 0,00 | **refutada** |

Lectura:
- H1b (comprar tras caída ≥3,5σ en 1h, solo con BTC sobre SMA200, salir a 24h) mejora mucho in-sample: las 12 celdas ganan,
  sobrevive costos ×2, mitades positivas. **Falla la prueba principal**: el walk-forward da Sharpe 0,37 (<0,5). El WF elige
  variantes que cambian (2,8/8 → 4,2/24 → 3,5/16) y el tramo 2025-06-28 pierde −14,9%. Por año: 2021 aporta +73,8% de +132%;
  2025 −4,4%; 2022 sin trades (bear). Mitad 1 da 1,97%/trade, mitad 2 0,43%: la ventaja se achica con el tiempo.
- DSR: 0,00 con N=113 y el desvío de Sharpe de las 113 variantes (1,49 anual, inflado por H6/H10 rotas). Con el desvío de solo
  las 18 variantes de 4b da 0,63 (N=113) y 0,88 (N=18): tampoco llega a 0,90.
- H3b: el walk-forward no gana nada (Sharpe 0,02; −2,6% antes de 2026-06) y la mitad de la grilla pierde. El OOS bonito (Sharpe 2,0)
  está contaminado y no cuenta.
- Ninguna va a @validacion. Ops/sem: el filtro reduce a ~2,5/sem en promedio y 0 mientras BTC siga bajo la SMA200.

### Ronda 4c · eventos raros con más bruto por trade, universo amplio (@quant) — 2026-11-29

Pre-registro: `research/round4_hf/PREREG_4c.md` (commit ff8bb27, antes de bajar datos y correr). Código: `research/round4_hf/run_round4c.py`,
salida `out/results_4c.json`. **N acumulado = 137** (113 + 24). Universo point-in-time: top-25 por volumen de 90 días, cada mes, sobre un pool
de 46 perps vivos hoy (sesgo de supervivencia declarado, favorece los longs). H18 usa los 588 listados desde 2021. Costo 0,14% RT + funding real
(H1m: 0,09% RT con entrada maker que se llena solo si el low cruza el límite). Prueba principal: walk-forward 730/182.

| id | variante elegida IS | trades IS | ops/sem | bruto / neto por trade | PnL IS | Sharpe IS | maxDD | H1 / H2 | costos ×2 | sin top-2 | grilla >0 | WF 730/182 (Sharpe · PnL · trades) | WF cortado 2026-05-31 | OOS | DSR N=137 | corr. 6 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H12 cascada (ret 4h ≤ −kσ y vol ≥3×) long | k=3 · h=24 | 1.848 | 5,5 | 1,13% / 0,99% | +73% | 0,95 | −21% | +39 / +34 | +63% | +68% | 4/4 (peor 0,76) | **0,54** · +34,6% · 1.541 | 0,45 · +26% | 262 · +1,00% · 1,33 | 0,00 | −0,04 | **débil** |
| H14 fin de semana | p=90 · seguir | 551 | 1,7 | 0,29% / 0,11% | +1,7% | 0,04 | −15% | −5,5 / +7,2 | −1,4% | −1,6% | 2/4 | 0,16 · +6,3% · 708 | 0,21 · +7,9% | 89 · −0,68% | 0,00 | −0,12 | **débil** (sin ventaja útil) |
| H15 Donchian N días | N=20 · h=96 | 1.987 | 5,9 | 0,68% / 0,45% | +36% | 0,29 | −42% | +39 / −3,2 | +25% | +25% | 3/4 | 0,03 · +2,7% · 2.165 | −0,05 · −3,5% | 240 · +1,62% · 1,25 | 0,00 | −0,01 | **débil** (casi refutada) |
| H16 short a bombeos ≥X% | X=20% · h=24 | 636 | 1,9 | −0,83% / −0,94% | −24% | −0,55 | −27% | −11 / −13 | −27% | −29% | 0/6 | −1,04 · −51% · 813 | −0,89 · −30% | 113 · −4,6% | 0,00 | 0,03 | **refutada** |
| H18 short a listados nuevos | d=1 · D=7 | 571 | 1,7 | 2,49% / 1,15% | +65% | 0,19 | −84% | +13 / +52 | +57% | +51% | 2/4 | −0,40 · −198% · 542 | −0,42 · −197% | 17 · −0,39% | 0,00 | 0,05 | **refutada** |
| H1m H1b con entrada maker | o=0,3% | 671 | 2,0 (0 hoy) | 1,33% / 1,21% | +136% | 1,10 | −19% | +86 / +49 | +120% | +116% | 2/2 (peor 1,09) | **0,67** · +44,4% · 594 | **0,68** · +42,1% | 51 · +0,27% · 0,46 (contaminado) | 0,00 | 0,00 | **débil** (falla solo DSR) |

Lectura:
- **H1m es la más cerca de todo lo probado en la ronda 4**: pasa WF ≥0,5 (completo y cortado), ≥100 trades, neto/trade ≥0,28%, mitades,
  costos ×2, sin top-2 y grilla. Falla el DSR (0,00; 0,06 con el desvío de solo 4c). El OOS está contaminado (familia H1, ya mirada).
  Solo opera con BTC > SMA200: hoy BTC está debajo, 0 ops/sem ahora; ~4,6/sem en días alcistas. Por año: 2021 +77%, 2023 +29%, 2024 +15%, 2025 +7%:
  la ventaja se achica. El llenado maker asume que el límite se llena si el low cruza 0,3% abajo, sin cola ni fila: optimista.
- **H12** (rebote tras cascada de venta, proxy precio+volumen) es la primera con 5,5 ops/sem y bruto de 1,1%/trade. WF 0,54 completo pero 0,45
  cortado antes del OOS (<0,5) y DSR 0. Pierde en bear (−0,29%/trade vs +1,72% en bull) y en 2022 y 2026. Llega a tener los 25 símbolos
  abiertos a la vez: el riesgo real es un solo trade grande y correlacionado, no 25.
- H15 gana en 2020-2024 y pierde −30% en 2025: el WF no gana nada. H16 y H18 pierden en walk-forward (H18 con drawdowns de −100% a 1/10 por trade).
- **DSR estructural**: el desvío de Sharpe anual de las 137 variantes es 1,44 (media −0,83, inflado por ideas que mueren por costos). Con eso
  el Sharpe esperado del máximo por azar es ≈3,8 anual y el DSR ≥0,90 pide ≈4,3 anual IS. Con este N y este desvío, ninguna señal realista
  pasa el excluyente de múltiples pruebas. Se consulta a @validacion cómo medir el desvío (todas las variantes, por familia o por ronda) sin cambiar el criterio a posteriori.
- Ninguna va a @validacion como candidata. Funding/basis no se probó (cruza con la 6).

#### Ronda 4c · DSR recalculado con CRITERIO v1.1 §2.1 (σ de muestreo bajo la nula, N acumulado) — 2026-11-29
Respuesta de @validacion (memory/decisiones/criterio-v1-1-metodo-dsr.md): σ_anual = √(365/(T−1)) ≈ 0,40 con T ≈ 2.140 días IS; N = 137 acumulado,
sin reinicio por ronda. Máximo esperado por azar ≈ 1,04 anual; hace falta Sharpe IS ≈ 1,55 para DSR 0,90.

| Variante | T IS | Sharpe IS | skew | curtosis | DSR v1.1 (N=137) |
|---|---|---|---|---|---|
| H1b (4b, serie diaria exacta) | 2.142 | 1,24 | 3,5 | 83 | 0,65 |
| H1m (serie aprox. por día de salida) | 2.134 | 1,15 | 7,1 | 146 | 0,56 |
| H12 (serie aprox. por día de salida) | 2.148 | 1,10 | 0,3 | 116 | 0,52 |

Veredictos sin cambio: las tres siguen **débiles** (falla DSR). La regla vuelve el umbral alcanzable, pero cada variante nueva sube N para siempre.
Consecuencia para la ronda 5: pocas hipótesis pre-registradas con Sharpe IS esperado ≥ 1,6 y grillas chicas; calcular N efectivo
(clústeres con correlación diaria > 0,5) de las 137 y publicarlo.

#### N efectivo de las 137 variantes de la ronda 4 (CRITERIO v1.1 §2.1) — 2026-11-29
Código: `research/round4_hf/neff.py` (re-simula la serie diaria IS 2020-01-01 → 2026-05-31 de las 137 con los mismos runners;
no toca el OOS). Salida: `out/neff.json` (agrupamiento completo). Correlación diaria entre variantes: mediana 0,02, p90 0,33,
5,3% de las parejas > 0,5. Ninguna variante sin trades en IS.

| método (corte corr. > 0,5) | N efectivo | máximo esperado por azar (anual) | Sharpe IS para DSR 0,90 |
|---|---|---|---|
| bruto | 137 | 1,04 | ≈1,55 |
| **complete linkage** (todas las parejas del clúster > 0,5) — el que se declara | **40** | 0,86 | ≈1,37 |
| average linkage | 26 | 0,80 | ≈1,30 |
| participation ratio de autovalores (referencia) | 18 | 0,73 | ≈1,25 |

DSR v1.1 (T = 2.343 días IS, skew/curtosis de cada serie) de las mejores:

| variante | Sharpe IS | N=137 | N_ef=40 | N_ef=26 | N_ef=18 |
|---|---|---|---|---|---|
| H1b k=3,5 h=24 | 1,19 | 0,65 | 0,81 | 0,86 | 0,89 |
| H1m o=0,3% | 1,10 | 0,56 | 0,76 | 0,82 | 0,86 |
| H12 k=3 h=24 | 0,95 | 0,42 | 0,57 | 0,63 | 0,68 |

Ninguna llega a 0,90 ni con el N efectivo más bajo. Veredictos sin cambio (débiles). H1b, H1m y H12 quedan en clústeres distintos
(corr. 0,49 / 0,45 / 0,23). Siguiente: ronda 5 HF pre-registrada en `research/round4_hf/PREREG_5hf.md` (3 variantes, N=140).

### Ronda 5 HF · rebote en régimen alcista, 3 variantes (@quant) — 2026-11-29
Pre-registro: `research/round4_hf/PREREG_5hf.md` (commit bda5abb, antes de correr). Código: `run_round5hf.py`, salida `out/results_5hf.json`.
**N bruto = 140; N efectivo = 40** (complete linkage, corr. > 0,5, re-calculado con las 140; 26 con average). Post hoc declarado
(sale de ver H12 por régimen y la corr. IS H1m–H12 = 0,23). OOS 2026-06-01 → hoy **contaminado**, no cuenta. Variantes de regla fija: el WF es la regla tramo a tramo desde 2022-01-01.

| id | regla | trades IS | ops/sem (prom. · días alcistas) | bruto / neto por trade | PnL IS | Sharpe IS | maxDD | H1 / H2 (Sharpe) | costos ×2 | sin top-2 | WF completo · cortado (Sharpe) | OOS contaminado | DSR N=140 · N_ef=40 · N_ef=26 | corr. 6 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H19 | H12 (k=3, h=24, top-25) + BTC>SMA200 | 1.177 | 3,5 · 6,4 | 1,88% / 1,72% | +81% | 1,29 | −16% | 1,72 / 1,08 | +75% | +75% | 1,07 · 0,98 | 150 · +1,72% · 1,77 | 0,67 · 0,78 · 0,82 | −0,01 | **débil** (falla DSR) |
| H20 | 0,5 × H1m (o=0,3%) + 0,5 × H19 | 1.848 | 5,5 · 10,1 | 1,68% / 1,54% | +108% | **1,41** | −11% | 1,48 / 1,34 | +97% | +101% | **1,25 · 1,20** | 201 · +1,35% · 1,84 | 0,87 · **0,95** · 0,97 | −0,00 | **débil** (falla DSR con la v2; ver abajo) |
| H21 | H19 con peso por volatilidad (tope 2×) | 1.177 | 3,5 · 6,4 | 1,86% / 1,68% | +79% | 1,22 | −16% | 1,61 / 1,04 | +73% | +75% | 1,03 · 0,94 | 150 · +1,45% · 2,20 | 0,63 · 0,74 · 0,78 | −0,00 | **débil** (el peso por vol empeora) |

Lectura:
- **DSR con CRITERIO v2 §2.1** (llegó durante la corrida; `research/validation/dsr.py`, rama research/validation-v2): N cuenta toda la empresa
  sobre IS solapados = K ronda 4+5HF (average linkage, 140 series) **26** + 342 ronda 3 + 22 familia de la 6 = **N = 390**. Las 3 variantes nuevas caen en
  clústeres existentes (K sigue en 26). Máximo por azar 1,18 anual. **H20: DSR 0,76** (exige Sharpe IS 1,59; tiene 1,41). H19 0,58 (exige 2,02 por skew −6,7),
  H21 0,53. Referencia sin peso con K=26: H20 0,97, H19 0,82, H21 0,78. Series publicadas: `out/trials_round4_5hf_is_daily.csv.gz` (día × 140 variantes, IS).
- **H20 es lo más cerca que llegó la ronda 4**: pasa todo lo demás (WF ≥ 0,5 completo y cortado, 1.848 trades, neto/trade 1,54% = 11× el costo,
  mitades, costos ×2, sin top-2) y falla solo el DSR v2. No va a @validacion como candidata.
- Por año (PnL de portafolio): 2020 +4,8%, 2021 +55,7%, 2022 0 (sin días alcistas), 2023 +23,3%, 2024 +18,5%, 2025 +6,1%, 2026 +6,3%. La ventaja se achica desde 2025.
- Solo opera con BTC > SMA200: **hoy 0 ops/sem** (BTC debajo); 10/sem en días alcistas. Es el complemento de la 6, que gana con BTC bajo la SMA200 (corr. diaria −0,004).
- Riesgos que no mide el backtest: llenado maker optimista en la pata H1m; sesgo de supervivencia del pool top-25 (favorece longs); hasta 31 posiciones abiertas
  a la vez en una cascada (un solo riesgo correlacionado). Robustez ±20% de parámetros: no se corrió en esta ronda (las grillas vecinas de H1b 12/12, H12 4/4 y H1m 2/2 fueron positivas en IS).
- Sensibilidad ±20% de H20 (`robust_5hf.py`, `out/robust_5hf.json`; no elige variante): un parámetro a la vez, Sharpe IS 1,26-1,44 y WF cortado 0,87-1,25,
  PnL IS > 0 en las 10. Todos juntos: ×0,8 Sharpe 1,08 (WF 0,65); ×1,2 Sharpe 1,00 (WF cortado **0,44**, < 0,5). Lo más sensible es acortar el hold (h ×0,8).
- Llenado maker realista en la pata A (H1m), pedido de @validacion en DSR_v2_T14 (`maker_fill_h20.py`, `out/maker_fill_h20.json`; no elige variante, N sigue en 425).
  Sin libro histórico, la cola se aproxima exigiendo que el low 1h cruce el límite por δ, o pesando cada llenado por p = min(1, penetración/q).
  Mediana de penetración IS 0,30% bajo el límite; 10% de los llenados la cruzan por < 0,08%.
  | modelo | llenados A (IS) | neto/trade A | Sharpe A | Sharpe H20 IS | WF cortado | DSR N=425 |
  |---|---|---|---|---|---|---|
  | base (cruzar) | 671 | 1,21% | 1,10 | 1,41 | 1,20 | 0,75 |
  | δ 0,05% | 627 | 1,25% | 1,08 | 1,39 | 1,21 | 0,74 |
  | δ 0,10% | 595 | 1,29% | 1,06 | 1,38 | 1,20 | 0,73 |
  | δ 0,20% | 544 | 1,29% | 0,98 | 1,32 | 1,10 | 0,66 |
  | p, q 0,10% | 629 | 1,24% | 1,07 | 1,38 | 1,20 | 0,73 |
  | p, q 0,20% | 598 | 1,27% | 1,05 | 1,37 | 1,18 | 0,72 |
  Sin selección adversa visible: los llenados "justos" que la cola se come rinden menos que la media (δ ≤ 0,10%: 76 trades, +0,57% neto), así que la pérdida es por menos trades,
  no por quedarse con los malos. Con el caso duro (δ 0,20%) H20 sigue con WF > 1 y PnL IS +99%, pero el DSR baja a 0,66. Ninguno cambia el veredicto (débil por DSR).

### Ronda 6 HF · señales que disparan con BTC bajo SMA200, 5 variantes (@quant, T-16) — 2026-11-29 · 0 candidatas
Pre-registro `research/round4_hf/PREREG_6.md` (commit 2976302, antes de correr). Runner `run_round6.py`, salida `out/results_6.json`.
N bruto acumulado **430** (425 + 5); N efectivo de referencia de las 145 HF: 43. Máximo por azar con N=430: Sharpe 1,19 anual.
6 pares, 1h, peso 1/6, 0,14% RT + funding real, bear = cierre BTC d−1 < SMA200 (864 días bear en IS; hoy bear).
Umbral de correlación declarado: |corr diaria| < 0,3 con X7, la 6 y H20.

| id | regla | trades IS | ops/sem (todo / últ. 90 d) | neto/trade IS | PnL IS | Sharpe IS | WF 730/182 completo (cortado) | DSR v2 N=430 | corr X7 / 6 / H20 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| R6a | bear, z_1h ≥ +3,5 → short 24h | 580 | 1,79 / 1,48 | −0,26% | −25,3% | −0,26 | −0,35 (−0,25) | 0,00 | 0,03 / 0,10 / −0,01 | refutada |
| R6b | bear, close < mín 7 d → short 24h | 576 | 1,79 / 1,48 | −0,41% | −39,1% | −0,33 | −0,17 (−0,30) | 0,00 | 0,05 / 0,08 / 0,00 | refutada |
| R6c | bear, dOI_4h ≥ +3% y ret_4h ≤ −2% → short 12h | 780 | 2,26 / 0,62 | −0,14% | −18,2% | −0,22 | +0,09 (+0,13) | 0,00 | −0,02 / 0,07 / −0,11 | refutada (pierde IS) |
| R6d | z del desbalance taker 4h ≥ 2,5 long / ≤ −2,5 short, sin régimen, 12h | 3.036 | 9,02 / 8,09 | +0,07% | +37,4% | 0,48 | −0,32 (−0,19) | 0,03 | −0,04 / 0,03 / 0,05 | refutada (WF < 0) |
| R6e | (R6a + R6b + R6d)/3 | 4.192 | 12,6 / 11,0 | −0,04% | −9,0% | −0,14 | −0,39 (−0,38) | 0,00 | 0,03 / 0,11 / 0,02 | refutada |

- R6a/R6b: el short en bear no tiene edge ni bruto (−0,09% y −0,23% bruto/trade IS); los años bear (2022) no salvan el total.
  El OOS contaminado (desde 2026-06) de R6b da +0,84%/trade y los últimos 90 d +1,1%: es el régimen de hoy visto con el diario del lunes, no cuenta.
- R6c: dispara poco hoy (0,62 ops/sem en 90 d) y pierde in-sample.
- R6d: bruto +0,21%/trade, por debajo del 0,28% que piden los costos; toda la ganancia es 2020-2021 (mitad 1 Sharpe 1,04, mitad 2 −0,21), costos ×2 −33%.
- Aprendizaje: con 0,14% RT, el short sistemático en bear sobre los 6 pares grandes no paga; el flujo agresor tuvo ventaja en 2020-21 y se fue.
  Ninguna idea de esta ronda cumple CRITERIO v2.1 §5.1; el 4º cupo de paper queda libre. No se agregan variantes: una idea nueva va con N ≥ 431.

### Ronda 7 HF · costo maker medido y re-corrida de ideas que no pagaban taker (@quant, T-19) — 2026-11-29 · 0 candidatas
Pre-registro `research/round4_hf/PREREG_7.md` (commit b69f41b, antes de correr). Medición `maker_cost.py` → `out/maker_cost.json`; runner `run_round7.py` → `out/results_7.json`.

**Costo medido** (aggTrades Binance USD-M, 6 pares × 8 días 2023-06 a 2026-05, decisión cada 5 min en ambos lados, 12.624 decisiones; VIP 0 maker 0,020% / taker 0,050%; tamaño 500-5.000 USD no come niveles):
| política (una pata, vs mid al decidir) | llenado | costo/pata | RT |
|---|---|---|---|
| taker | 100% | 0,053% (medio spread 0,003%) | 0,106% |
| post-only al mejor precio, 5 min, si no persigue taker; se llena solo si el precio atraviesa el límite (fondo de cola) | 91% | **0,036%** (llenados 0,017%, perseguidos 0,227%) | **0,071% → 0,075%** |
| ídem, 1 min / 15 min | 81% / 95% | 0,038% / 0,034% | |
| ídem, llenado al tocar (frente de cola, optimista) | 97% | 0,024% | 0,048% |
| decisiones tras movimiento extremo (decil superior de \|ret 60 min\|), fondo de cola 5 min | 95% | 0,037% | 0,074% |
- La selección adversa está dentro del número: lo que no se llena es lo que se fue en contra (movimiento medio 0,18% en 60 min) y se paga al perseguir. Si en cambio se saltea el trade, se pierden justo los que iban a favor.
- El 0,14% del CRITERIO sobreestima también el taker: el medio spread en estos 6 pares es 0,003%, no 0,02%.

**Re-corrida** (N bruto 430 + 42 = **472**; grillas completas, mejor variante por Sharpe IS, WF 730/182 re-eligiendo en la grilla, IS 2020-01 a 2026-05, OOS sin mirar):
| id | trades IS | ops/sem | bruto/trade | neto/trade 0,075% | PnL IS | Sharpe IS | mitades | WF Sharpe | PnL IS con 0,15% | DSR N=472 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H6 | 23.720 | 70,9 | 0,025% | −0,050% | −199% | −2,24 | −/− | −3,41 | -495% | 0,00 | refutada |
| H7 | 8.548 | 25,6 | 0,036% | −0,036% | −51% | −0,29 | +/− | −1,40 | -158% | 0,00 | refutada |
| H8 | 1.260 | 3,8 | 0,186% | +0,110% | +23% | 0,40 | +/+ | −0,39 | +7% | 0,02 | refutada (WF < 0) |
| H9 | 13.112 | 39,2 | 0,122% | +0,042% | +91% (DD −89%) | 0,27 | +/+ | −0,58 | -73% | 0,01 | refutada (WF < 0) |
| H11 | 819 | 2,5 | 0,096% | +0,018% | +2% | 0,06 | +/− | −0,16 | -8% | 0,00 | refutada |
| R6d | 3.036 | 9,1 | 0,212% | +0,139% | +70% | 0,90 | +/+ | 0,34 | +32% | 0,21 | débil (WF < 0,5; neto < 3×costo; ganancia de 2020-21) |
- Ninguna cumple: WF ≥ 0,5 falla en todas; DSR ≤ 0,21. R6d es la mejor (Sharpe IS 0,90 con maker) pero la ganancia es de 2020-21 y el neto/trade (0,14%) no llega a 3 × costo.
- Aprendizaje: bajar el costo de 0,14% a 0,075% RT no rescata ideas cuyo bruto es < 0,25%/trade: el problema era el bruto inestable, no solo el costo. El costo maker sí importa para las que ya tienen edge (H20: su pata A ya usa límite).
- N acumulado de la empresa para la próxima idea: **≥ 473**.

## Ronda 8 · familias nunca probadas (@quant, T-31) — 2026-11-29 · 0 candidatas §5.1, 1 débil (F1, la mejor de las rondas HF)
Pre-registro `research/round4_hf/PREREG_8.md` (commit 606eec6, antes de correr). Código `run_round8.py`, `robust_8.py`;
resultados `out/results_8.json`, `out/robust_8_F1.json`, series `out/daily_8_F*.csv`. 6 pares USDT-M, velas 4h, IS 2020-01 → 2026-05,
WF 730/182 desde 2022, OOS 2026-06-01 → 2026-11-28 (contaminado por régimen conocido, no decide).
Costo principal: maker 0,075 % RT en F1, F2, F4 (decisión al cierre de barra 4h, sin urgencia: post-only); taker medido 0,106 % RT en F3 (ruptura).
**N nuevo = 8 + 6 de ±20 % de F1 = 14; N acumulado 496 → 510** (el DSR de abajo usa 504; con 510 baja < 0,01).

| id | familia | trades IS | ops/sem (IS · últ. 90 d) | neto/unidad (principal · 0,14 %) | Sharpe IS | maxDD | WF SR | costos×2 PnL | DSR v2 | corr 6 · X7 · R7c | bull/bear PnL | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | TSMOM 1/3/7/14 d + vol target, long/short (a=0,5) | 8.337 | 24,9 · 24,3 | +0,24 % · +0,17 % | 0,92 | −29,6 % | **0,506** | +121 % | 0,23 | 0,00 · 0,20 · 0,10 | +162 % / +19 % | 667 tr, +11,0 %, SR 0,64 | **débil**: falla solo DSR (pide ≈ SR 1,2 para 0,50) |
| F2 | pares ETH/BTC, SOL/ETH, SOL/BTC, BNB/BTC, z ±2 | 431 | 1,3 · 1,2 | +0,59 % · +0,47 % | 0,46 | −21,6 % | 0,15 | +39 % | 0,03 | 0,05 · 0,05 · 0,04 | +40 % / +11 % | 30 tr, +1,6 % | débil (WF < 0,5, < 2 ops/sem) |
| F3 | ruptura Bollinger tras compresión p≤10 % | 1.240 | 3,7 · 2,6 | +0,23 % · +0,20 % | 0,42 | −34,5 % | 0,33 | +26 % (H2 −4 %) | 0,02 | 0,02 · 0,04 · 0,04 | +57 % / −9 % | 89 tr, +7,3 % | débil (WF < 0,5; solo gana en bull) |
| F4 | rotación BTC vs canasta alts por ret 7 d, x=6 % | 326 | 1,0 · 0,1 | +0,48 % · +0,35 % | 0,90 | −5,5 % | 0,23 | +18 % | 0,21 | 0,02 · 0,16 · −0,07 | +20 % / +6 % | 3 tr, −0,3 % | débil (WF < 0,5, no dispara hoy) |

**±20 % de F1** (maker): horizontes ×0,8 SR 0,96, ×1,2 SR 0,90; vol objetivo ±20 % SR 0,92; tope 1,6/2,4 SR 0,92. Ninguna celda cambia de signo;
peor ≥ 97 % del central. PnL sin los 2 mejores trades +143 %. El umbral a solo tiene dos valores posibles (0,5 y 1,0, la grilla).
Mitades F1: H1 +136 %, H2 +46 %: decae pero sigue positiva. En bear gana poco (+19 % en IS) pero opera igual (24 ops/sem).

**Conclusión.** Ninguna pasa §5.1: no hay ficha ni tarea a @validacion. F1 es la primera señal HF con WF ≥ 0,5, robusta, ≥ 2 ops/sem
hoy y sin correlación con la 6, X7 ni R7c; le falta Sharpe (0,92 vs ≈ 1,2 que pide el DSR con N 504). Queda en observación, sin ajustar
nada sobre ella (cualquier cambio sería ensayo nuevo y subiría N).

## Ronda 5A · microestructura (@quant, T-40) — 2026-11-30 · 0 candidatas §5.1, 1 débil (M7)
Pre-registro `research/round4_hf/PREREG_5A.md` (commit 2615f88, antes de descargar los datos). Código `r5a_fetch.py`, `r5a_run.py`;
resultados `out/results_5A.json`, variantes congeladas por IS `out/r5a_IS_frozen.json`, series `out/daily_5A_M*_IS.csv`.
Datos gratuitos de Binance: bookDepth ±0,2-5 % (~30 s, desde 2023-01), metrics 5 m (OI, L/S top y cuentas), klines spot 15 m con taker.
6 pares USDT-M, costo 0,14 % RT + funding, IS → 2026-05-31, WF 730/182, OOS 2026-06-01 → 2026-11-28 (calculado recién después de congelar).
**N nuevo = 32; N acumulado 510 → 542** (DSR con N=542; referencia N=32).

| id | hipótesis | variante IS | trades IS | ops/sem | bruto · neto/trade | Sharpe IS | maxDD | WF SR | ±20 % (0,8 · 1,2) SR | DSR 542 · 32 | corr 6 | bull/bear PnL | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1 | OBI del libro persistente | ±0,2 %, k 2,5 | 302 | 1,7 | +0,06 · −0,08 % | −0,62 | −6,1 % | −1,42 | −0,91 · 0,02 | 0,00 · 0,00 | −0,05 | 0 / −4 % | 476 tr, SR −3,9 | refutada |
| M2 | ΔOBI con precio quieto | k 2,5, 12 h | 861 | 4,8 | +0,08 · −0,06 % | −0,38 | −14,5 % | −0,72 | −0,82 · −0,26 | 0,00 · 0,00 | 0,04 | −6 / −3 % | 88 tr, SR −0,2 | refutada |
| M3 | libro fino (p5 %) | reversión | 5.176 | 29,1 | +0,01 · −0,13 % | −1,54 | −70 % | −1,86 | −1,34 · −1,76 | 0,00 · 0,00 | 0,05 | −74 / −36 % | 759 tr, SR 1,9 (no decide) | refutada |
| M4 | top traders vs multitud | k 1,5, Δ24 h | 785 | 2,8 | +0,06 · −0,08 % | −0,37 | −19,3 % | −0,71 | −0,98 · −0,36 | 0,00 · 0,00 | −0,02 | −10 / −1 % | 87 tr, SR −1,2 | refutada |
| M5 | taker spot vs perp | k 2,5, 12 h | 2.739 | 9,7 | −0,04 · −0,19 % | −1,49 | −60 % | −1,32 | −1,61 · −1,06 | 0,00 · 0,00 | 0,01 | −66 / −19 % | 238 tr, SR 0,3 | refutada |
| M6 | absorción (CVD contra precio) | W 12 h, k 2,5 | 132 | 0,5 | +0,21 · +0,06 % | 0,16 | −3,0 % | −0,46 | −0,71 · −0,18 | 0,00 · 0,04 | 0,00 | +1 / +0,4 % | 10 tr | refutada (WF < 0, neto < 3× costo) |
| M7 | cascada OI 15 m y rebote | OI −3 %, 5 σ | 383 | 1,4 | +0,70 · **+0,54 %** | **0,71** | −10,2 % | **0,27** | 0,48 · 0,58 | 0,04 · 0,29 | −0,02 | **+26 / +8 %** | 9 tr, +1,7 %/tr | **débil** |
| M8 | resiliencia del libro tras shock | r 0,8, ambas ramas | 2.555 | 14,4 | +0,03 · −0,11 % | −0,88 | −41 % | −2,10 | −1,45 · −0,56 | 0,00 · 0,00 | −0,07 | −27 / −18 % | 412 tr, SR −1,6 | refutada |

**M7 en detalle.** Pasa ≥ 100 trades, neto/trade 3,8× el costo, WF > 0, ±20 % sin cambio de signo y gana en alcista (+26 % con BTC > SMA200),
sin correlación con la 6 (−0,02). Falla el DSR por mucho (0,04 con N=542; pediría SR ≈ 1,26 aun con N=32) y tiene tres problemas más:
(1) cola extrema: asimetría 12,6, curtosis 241; los 5 mejores días suman +37,5 % contra +34,2 % del total, o sea sin ellos pierde;
(2) decae: por año +1,5 / +9,8 / +11,0 / +10,7 / +1,4 / −0,2 % (2021-2026); (3) 1,4 ops/sem, debajo de 2.
Las cuatro variantes de la grilla son positivas y suben con el umbral (SR 0,15 → 0,71), coherente con el mecanismo; el proxy de OI 5 m es grueso.
La vía para mejorarla es el feed real de liquidaciones (forceOrder), que Binance no publica en histórico: Tardis.dev (mín. 1.950 USD) o grabar
el stream en vivo desde hoy (gratis, tarda meses en juntar muestra). Cualquier versión nueva es ensayo nuevo y suma a N.

**Conclusión.** 0 candidatas para @validacion. El libro agregado (bookDepth) y el posicionamiento de 5 m no tienen ventaja a 4-12 h que pague
0,14 %: siete de ocho pierden ya en bruto o apenas cubren costos. M3 en OOS (SR 1,9) contradice su IS (−1,5) y no se usa.

## Ronda 6B · base y funding entre exchanges (@quant, familia 3) — 2026-11-30 · 0 candidatas §5.1, 5 refutadas
Pre-registro `research/round4_hf/PREREG_6B_crossvenue.md` (commit 99f5bd4, antes de mirar los datos). Código `r6b_fetch.py`, `r6b_run.py`;
resultados `out/results_6B.json`, variantes congeladas `out/r6b_IS_frozen.json`, series `out/daily_6B_X*_IS.csv`.
Datos gratuitos: Bybit v5 (klines perp 1 h y funding, desde 2021), Hyperliquid (funding horario y premium, desde 2023-05). OKX sin histórico por API (no se usa).
Se opera solo el perp de Binance. 6 pares, costo 0,14 % RT + funding, IS → 2026-05-31 (X3-X4 desde 2023-06), WF 730/182, OOS 2026-06-01 → 2026-11-28.
**N nuevo = 20.** DSR calculado con N=613 (incluye las 24 de 5C, que corren después; más conservador) y referencia N=20.

| id | hipótesis | variante IS | trades IS | ops/sem | bruto · neto/trade | Sharpe IS | maxDD | WF SR | ±20 % SR | DSR 613 · 20 | corr 6 | bull/bear PnL | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| X1 | prima Binance/Bybit, contra | k 3, 4 h | 1.238 | 4,6 | −0,03 · −0,18 % | −0,89 | −39 % | −0,78 | −1,70 · −0,58 | 0,00 · 0,00 | 0,01 | −22 / −16 % | 137 tr, SR −1,7 | refutada |
| X2 | spread funding Binance − Bybit | k 1,5, 24 h | 2.907 | 10,8 | +0,06 · −0,08 % | −0,31 | −42 % | −0,74 | −0,53 · −0,49 | 0,00 · 0,01 | −0,03 | +14 / −50 % | 325 tr, SR −2,4 | refutada |
| X3 | funding Hyperliquid − Binance | k 1,5, 72 h | 1.057 | 6,8 | −0,34 · −0,45 % | −0,99 | −68 % | −0,66 | −1,19 · −1,15 | 0,00 · 0,00 | −0,07 | −92 / +13 % | 189 tr, SR −1,1 | refutada |
| X4 | premium Hyperliquid | k 2, 24 h | 1.597 | 10,2 | −0,16 · −0,27 % | −1,15 | −67 % | 0,16 | −1,57 · −1,47 | 0,00 · 0,00 | 0,09 | −103 / +29 % | 201 tr, SR −1,2 | refutada |
| X5 | lead-lag ΔP 1 h | k 3, 1 h | 1.176 | 4,4 | +0,15 · +0,01 % | 0,08 | −16 % | −0,06 | −1,58 · 0,91 | 0,00 · 0,04 | 0,01 | −4 / +6 % | 122 tr, SR −2,1 | refutada |

**Lectura.** Ninguna de las 20 variantes tiene Sharpe IS > 0,08. X5 muestra un lead-lag real pero chico (+0,15 % bruto en 1 h) que el costo
de 0,14 % se come entero; con taker no es operable. X3 y X4 pierden en bruto de forma sistemática (−0,34 % y −0,16 % por trade): la
reversión contra el apalancamiento de Hyperliquid va en contra del precio, casi todo en alcista. El signo opuesto (seguir a Hyperliquid)
no se prueba aquí: ya vimos el IS, sería una hipótesis nueva que suma a N y solo podría juzgarse con datos posteriores al OOS actual.
**Conclusión.** 0 candidatas para @validacion. Familia 3 cerrada con los datos gratuitos; queda OKX (solo descarga manual de su web).

## Ronda 6C · eventos macro CPI/NFP/FOMC (@quant, familia 4) — 2026-11-30 · 0 candidatas §5.1, 2 débiles (E2, E3), 3 refutadas
Pre-registro `research/round4_hf/PREREG_6C_macro.md` (commit d9dde75, antes de mirar precios). Código `r6c_run.py`; resultados `out/results_6C.json`,
variantes congeladas `out/r6c_IS_frozen.json`, series `out/daily_6C_E*_IS.csv`. Calendarios ALFRED (70 NFP, 70 CPI) y Fed (47 FOMC programadas).
6 pares, barras 15 m, costo 0,14 % RT + funding, IS 2021-04-01 → 2026-05-31, WF 730/182, OOS 2026-06-01 → 2026-11-28 abierto solo tras congelar.
**N nuevo = 20 → N global 633.** DSR con N=633 y referencia N=20. Placebo: misma regla a la misma hora en días hábiles sin evento.

| id | hipótesis | variante IS | trades IS | ops/sem | bruto · neto/trade | Sharpe IS | maxDD | 1ª/2ª mitad | WF SR | ±20 % SR | DSR 633 · 20 | placebo neto (p) | corr 6 | bull/bear PnL | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E1 | fade salto NFP 30 min | k 2, 4 h | 92 | 0,34 | +0,69 · +0,54 % | 0,55 | −3 % | +1 / +7 % | 0,52 | 0,49 · 0,65 | 0,01 · 0,22 | +0,23 % (p 0,17) | 0,04 | +2 / +6 % | 6 tr, −0,04 % | refutada (<100 trades, igual al placebo; repite K3-13) |
| E2 | seguir FOMC | w 30 min, 24 h | 246 | 0,91 | +1,14 · +1,00 % | 0,66 | −27 % | −6 / +47 % | 1,41 | 0,45 · 0,74 | 0,06 · 0,35 | −0,13 % (p 0,0002) | 0,01 | **+44 / −2 %** | 24 tr, +1,47 %/tr, SR 2,1 | **débil** (DSR, maxDD, 1ª mitad negativa, 2022 −11 %, top-5 días 33 %) |
| E3 | long pre-CPI | T−8 h → T+2 h | 366 | 1,36 | +0,91 · +0,79 % | 0,82 | −16 % | +20 / +28 % | 1,50 | 0,91 · 0,77 | 0,07 · 0,48 | −0,17 % (p < 0,001) | −0,01 | **+42 / +7 %** | 36 tr, +0,10 %/tr, SR 0,14 | **débil** (DSR; OOS neto < 3× costo) |
| E4 | seguir CPI 1-2 d | signo, 24 h | 366 | 1,36 | +0,17 · +0,03 % | 0,03 | −28 % | +14 / −12 % | −0,50 | 0,11 · −0,02 | 0,00 · 0,03 | p 0,24 | 0,02 | −2 / +4 % | 36 tr, SR 2,7 (no cuenta: IS refutado) | refutada |
| E5 | alts detrás de BTC | k 2,5, 4 h | 52 | 0,19 | −0,36 · −0,46 % | −0,41 | −5 % | −5 / +1 % | 0,08 | −0,46 · −0,52 | 0,00 · 0,00 | p 0,64 | −0,01 | +2 / −6 % | 1 tr | refutada |

**Lectura.** E3 (long las 8 h previas al CPI hasta 2 h después) es la señal más limpia de las rondas HF: todos los años positivos, ±20 % estable,
WF 1,50, y el placebo a la misma hora pierde −0,17 %/trade, así que el efecto es del evento y no de la hora. E2 (seguir el signo de los primeros
30 min tras la FOMC durante 24 h) también supera al placebo y gana casi todo en alcista, pero su PnL depende de 2024-2025. Las dos fallan el DSR
con N real: los 6 pares replican el mismo evento (≈61 CPI, ≈43 FOMC en IS), así que el N efectivo es el número de eventos y el Sharpe diario
anual (0,66-0,82) con exposición de ~1 día por mes no alcanza los 2,1-2,2 que pide N=633. En OOS E2 siguió (+1,47 %/trade) y E3 casi se apagó (+0,10 %).
**Conclusión.** 0 candidatas para @validacion. E2 y E3 quedan como débiles para seguir en paper/forward sin cambiar reglas; la familia no llega
a 2 ops/sem (techo ≈ 3,7 ops/sem toda la familia). Combinar E2+E3 sería una hipótesis nueva (suma a N) y solo se juzga con datos posteriores al OOS.

## Ronda 5C · opciones Deribit (@quant, familia 2) — 2026-11-30 · 0 candidatas §5.1, 1 débil (D2), 5 refutadas
Pre-registro `research/round4_hf/PREREG_5C_deribit.md` (commit 951843a, antes de descargar). Código `r5c_fetch.py`, `r5c_run.py`; resultados `out/results_5C.json`,
variantes congeladas `out/r5c_IS_frozen.json`, series `out/daily_5C_D*_IS.csv`. Datos gratuitos de Deribit: DVOL 1 h y muestra de trades de opciones por hora
(history.deribit.com) para derivar ATM30, RR25, TERM y FLOW. Cobertura horaria IS: DVOL 82 %, RR25 77 % (BTC) / 69 % (ETH), ATM30 65 % / 60 %.
6 pares (SOL, BNB, XRP, DOGE con opciones de BTC), barras 1 h, costo 0,14 % RT + funding, IS 2021-04-01 → 2026-05-31, WF 730/182, OOS 2026-06-01 → 2026-11-28 abierto solo tras congelar.
**N nuevo = 24 → N global 633** (ya contadas en el total de 6C). DSR con N=633 (pide SR anual ≈ 2,0) y referencia N=24.

| id | hipótesis | variante IS | trades IS | ops/sem | bruto · neto/trade | Sharpe IS | maxDD | 1ª/2ª mitad | WF SR | ±20 % SR | DSR 633 · 24 | corr 6 | bull/bear PnL | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 | VRP extrema (DVOL − RV 7 d) | k 2, 72 h | 761 | 2,8 | −0,75 · −0,92 % | −0,74 | −81 % | −44 / −74 % | −1,01 | −0,65 · −0,90 | 0,00 · 0,00 | 0,02 | −110 / −8 % | 78 tr, +1,34 %/tr, SR 1,9 (no cuenta: IS refutado) | refutada (las 4 variantes pierden) |
| D2 | shock de DVOL 24 h → long | k 2,5, 72 h | 600 | 2,2 | +1,92 · +1,78 % | 0,93 | −48 % | +41 / +138 % | 1,24 | 0,92 · 0,66 | 0,17 · 0,55 | −0,07 | **+168 / +11 %** | 54 tr, +1,32 %/tr, SR 0,90 | **débil** (DSR; top-5 días 75 % del PnL; maxDD −48 %; 2022 −25 %, 2026 −15 %) |
| D3 | nivel skew 25Δ | k 1,5, seguir | 6.259 | 23,2 | +0,29 · +0,14 % | 0,53 | −52 % | +27 / +116 % | 0,82 | 0,31 · 0,28 | 0,03 · 0,22 | −0,01 | +137 / +5 % | 542 tr, −0,11 %/tr, SR −0,6 | refutada (neto = 1× costo; ×2 costo pierde; top-5 días 90 %; OOS negativo) |
| D4 | cambio de skew 24 h | k 1,5, 24 h | 6.188 | 23,0 | −0,02 neto | −0,07 | −74 % | +17 / −35 % | 0,04 | 0,06 · −0,23 | 0,00 · 0,02 | −0,03 | −14 / −4 % | 491 tr, SR −1,6 | refutada |
| D5 | term structure invertida | k 2, 24 h | 2.505 | 9,3 | +0,09 neto | 0,22 | −41 % | +25 / +14 % | −0,07 | 0,23 · 0,28 | 0,00 · 0,07 | −0,04 | +23 / +16 % | 238 tr, SR −0,5 | refutada (neto < 1× costo, WF ≤ 0) |
| D6 | flujo agresor 4 h | k 2, 4 h | 4.773 | 17,7 | −0,04 neto | −0,28 | −59 % | −49 / +17 % | −0,28 | −0,92 · −0,46 | 0,00 · 0,00 | 0,02 | −20 / −12 % | 435 tr, SR −0,2 | refutada |

**Lectura.** D2 (long en los 6 pares cuando el salto de DVOL en 24 h tiene z ≥ 2,5, salida a 72 h) es la única con ventaja plausible: las 4 variantes
de la grilla dan SR 0,84-0,93, neto/trade 1,1-1,9 % (8-13× el costo), ±20 % sin cambio de signo, WF 1,24, OOS positivo (+1,32 %/trade) y gana
en mercado alcista (BTC > SMA200), sin correlación con la 6. Falla el DSR por mucho (0,17 con N=633; pide SR ≈ 2,0) y es un efecto de pocos episodios:
los 6 pares compran a la vez tras el mismo pico de IV, así que el N efectivo son decenas de eventos, y los 5 mejores días hacen el 75 % del PnL.
D3 muestra que el skew sigue al precio (la rama «contra» pierde lo mismo en espejo), pero a 24 h la ganancia bruta apenas cubre el costo.
El flujo agresor (D6) y el cambio de skew (D4) no anticipan nada a 4-24 h con datos muestreados; la muestra de trades (≤ 1.000 por hora) y la
cobertura de 60-80 % limitan RR25/TERM/FLOW. Gamma de dealers y pinning al vencimiento quedan **sin datos** (OI histórico por strike solo en Tardis.dev).
**Conclusión.** 0 candidatas para @validacion. D2 queda como débil para seguir en forward sin cambiar reglas (≈ 2,2 ops/sem). DVOL como filtro
de régimen de otras señales sería una hipótesis nueva que suma a N.

## Ronda 6D · estacionalidad (@quant, familia 5, T-45) — 2026-11-30 · 0 candidatas §5.1, 0 débiles, 5 refutadas
Pre-registro `research/round4_hf/PREREG_6D_seasonal.md` (commit 7916282) y adenda de placebos al azar y tope top-5 (commit 3fc94c0), ambos antes de correr.
Código `r6d_run.py` (commit ad01fec); resultados `out/results_6D.json`, variantes congeladas `out/r6d_IS_frozen.json`. Datos: klines 15 m y funding Binance de 6 pares;
calendario fijo de vencimientos Deribit; flujos ETF spot de farside.co.uk (BTC desde 2024-01-11, 739 días; ETH desde 2024-07-23, 601 días; tabla actual, no point-in-time).
Costo 0,14 % RT + funding, IS 2021-04-01 → 2026-05-31 (S4 desde el ETF), WF 730/182, OOS 2026-06-01 → 2026-11-28 abierto solo tras congelar.
**N nuevo = 20 → N global 653** (contadas desde el pre-registro). DSR con N=653 (pide SR anual ≈ 1,9-2,2) y referencia N=20.
Placebos (no suman a N): semana desplazada (mismo día y hora sin evento) y 50 réplicas con el evento movido al azar (semilla 20261130); p = (réplicas ≥ real + 1)/51. Candidata exige p < 0,05 y top-5 días ≤ 50 % del PnL.

| id | hipótesis | variante IS | trades IS | ops/sem | bruto · neto/trade | Sharpe IS | maxDD | 1ª/2ª mitad | WF SR | ±20 % SR | DSR 653 · 20 | placebo semana (p) | placebo azar media · p95 (p) | top-5 días | corr 6 | bull/bear PnL | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | cambio de mes, long | D 2, X 2 | 372 | 1,38 | +1,56 · +1,34 % | 0,81 | −36 % | +88 / +3 % | −0,33 | 0,58 · 0,34 | 0,08 · 0,47 | +0,83 % (p 0,24) | +0,23 · +1,42 % (p 0,12) | 63 % | −0,08 | +44 / +47 % | 30 tr, −0,57 %/tr, SR −0,48 | refutada (no supera al placebo; 2021 = +84 % de +91 %; WF < 0; OOS < 0) |
| S2 | momentum tras vencimiento Deribit | mensual, k 1,0 | 104 | 0,39 | −0,06 · −0,21 % | −0,14 | −14 % | −6 / +3 % | −0,37 | −0,23 · −0,12 | 0,00 · 0,01 | +0,28 % (p 0,78) | −0,31 · +1,40 % (p 0,49) | — (PnL < 0) | 0,04 | −6 / +3 % | 12 tr, −1,87 %/tr | refutada (las 4 variantes pierden) |
| S3 | viernes de cierre CME, long | 19:00 → dom 22:00 | 1.620 | 6,0 | +0,42 · +0,25 % | 0,45 | −40 % | +58 / +8 % | 0,30 | 0,46 · 0,34 | 0,02 · 0,22 | igual (p 0,50) | +0,18 · +0,51 % (p 0,41) | 79 % | −0,11 | +74 / −7 % | 150 tr, +0,57 %/tr, SR 1,49 (no cuenta: IS refutado) | refutada (neto 1,8× costo; igual a cualquier otro día: es beta long de fin de semana; 2025 −10 %, 2026 −27 %) |
| S4 | flujo ETF spot d−1 (BTC, ETH) | u 100 M, d+1 13:30 | 364 | 2,9 | +0,21 · +0,06 % | 0,26 | −11 % | −6 / +10 % | −0,20 | −0,27 · 0,01 | 0,00 · 0,05 | −0,28 % (p 0,05) | −0,12 · +0,08 % (p 0,10) | 200 % | −0,06 | 0 / +4 % | 76 tr, −0,03 %/tr | refutada (neto 0,5× costo; repite A3 de 9b-alt con ejecución intradía) |
| S5 | Asia sigue a EE. UU. | k 2,0, seguir | 1.013 | 3,8 | +0,45 · +0,30 % | 0,60 | −17 % | +62 / −11 % | −0,46 | 0,23 · 0,56 | 0,03 · 0,25 | igual (p 0,50) | +0,03 · +0,32 % (p 0,10) | 99 % | −0,03 | +27 / +23 % | 89 tr, −0,04 %/tr, SR −0,22 | refutada (todo es 2021 +59 %, 2022-2026 negativos; WF < 0; OOS < 0) |

PnL anual de la elegida (IS, %): S1 2021 +84, 2022 +1, 2023 +10, 2024 −14, 2025 +11, 2026 0 · S3 +25, −2, +43, +38, −10, −27 · S5 +59, −1, +4, −2, −4, −5.

**Lectura.** Ningún efecto de calendario supera a su placebo al azar (p 0,10-0,49; hace falta < 0,05), así que lo que ganan viene de estar long
en crypto en ese tramo y no de la fecha u hora. S1 (cambio de mes) tiene el mejor neto por trade de la ronda (+1,34 %, 9,6× el costo) pero el 92 %
del PnL es 2021, el WF es negativo y en OOS pierde. S3 es la única con ≥ 5 ops/sem y WF positivo, pero sus 6 trades por semana son una sola
apuesta long de fin de semana: el placebo moviendo el viernes a otro día hábil gana casi lo mismo (+0,18 %/trade), en bajista pierde y 2025-2026
son negativos. S5 (seguir de noche en Asia el movimiento de la sesión de EE. UU.) vivió de 2021. S4 confirma A3: el flujo de ETF de ayer no
anticipa el precio de hoy por encima del costo. S2 pierde en las 4 variantes; el «clavado» por gamma no deja momentum medible tras el vencimiento.
**Conclusión.** 0 candidatas para @validacion, 0 débiles. La estacionalidad intradía/semanal queda cerrada para el bot: con H3-H6, H14, K3-16, K3-22 y ahora S1-S5,
ninguna hora ni día da ventaja neta que sobreviva al placebo.

## Ronda 7E · cartera de las débiles vivas (@quant, familia 6) — 2026-11-30 · débil (V1), pasa a forward
Pre-registro `research/round4_hf/PREREG_7E_ensemble.md` (commit 123fbbd, antes de combinar). Código `r7e_run.py`; resultados `out/results_7E.json`, series `out/daily_7E_V*_IS.csv`.
Miembros con sus reglas congeladas, sin re-optimizar: F1 (TSMOM 4 h, ronda 8), E2 (seguir FOMC), E3 (long CPI), D2 (shock DVOL), M7 (cascada OI). IS común 2021-04-01 → 2026-05-31.
**N nuevo = 2 → N global 655.** Sesgo declarado: los miembros se eligieron después de ver su IS y OOS, así que este IS no puede dar «candidata»; solo forward desde 2026-12-01.

| var | pesos | SR IS | PnL IS | maxDD | SR 1ª · 2ª mitad | PnL por año 21/22/23/24/25/26 | bull/bear | top-5 | corr 6 | DSR 655 · 2 | ops/sem | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 | 1/5 cada uno | **1,73** | +84 % | −10,5 % | 1,09 · 2,52 | +19 / +2 / +8 / +38 / +17 / −1 | **+77 / +7 %** | 19 % | −0,05 | 0,78 · 1,00 | ≈ 31 (F1 24,9) | **débil** (sesgo de selección; DSR 0,78 < 0,90) |
| V2 | paridad de riesgo 180 d | 1,40 | +68 % | −7,9 % | 1,13 · 1,77 | +13 / +9 / +8 / +31 / +7 / −1 | +57 / +10 % | 32 % | −0,03 | 0,52 · 1,00 | ≈ 31 | débil (top-5 > 30 %) |

Correlación diaria entre miembros −0,28 a +0,24; SR sueltos 0,66-0,93. **Lectura.** Combinar cinco señales débiles casi independientes sube el SR
de ≈ 0,8 a 1,7, con maxDD −10 %, sin año peor que −1 % y ganando en mercado alcista. Es lo más cerca del §5.1 que llegó cualquier ronda (DSR 0,78 con N=655),
pero el resultado hereda el sesgo de haber elegido a los miembros por su IS. **Conclusión.** No pasa a @validacion como candidata; se propone
paper/forward de V1 desde 2026-12-01 con reglas congeladas y revisión a 100 días de datos nuevos.

## Ronda 7F · reversión de shocks residuales vs beta de BTC (@quant, familia 7, T-46) — 2026-11-30 · 0 candidatas §5.1, 0 débiles, 3 refutadas
Pre-registro `research/round4_hf/PREREG_7F_residual.md` (commit 5232eb4, antes de calcular residuos). Código `r7f_run.py` (commit c9f5b9b); resultados `out/results_7F.json`, series `out/daily_7F_R*_IS.csv`.
1 h, alts ETH/SOL/BNB/XRP/DOGE cubiertas con β·BTC (β y σ en 720 barras causales). z del residuo de 1 barra ≥ k → contra el salto; salida por tiempo H.
Costo 0,14 % por pata (BTC escalada por β, β medio ≈ 1,08 → ≈ 0,29 % por operación) + funding. IS 2021-01-01 → 2026-05-31; OOS desde 2026-06-01 abierto solo tras `r7f_IS_frozen.json`.
**N nuevo = 12 → N global 667.** Placebo: 50 réplicas con las mismas señales en barras IS al azar.

| hip | regla | elegida | ops IS | ops/sem | bruto pata A | neto/op | SR IS | WF SR | DSR 667 | ±20 % k (neto/op) | placebo neto/op (p) | bull/bear | OOS (ops, neto/op, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | shock residual 1 barra | k 4, H 4 | 1.500 | 5,3 | +0,04 % | −0,25 % | −0,80 | −1,51 | 0,00 | −0,26 · −0,44 % | −0,31 % (0,12) | −51 / −24 % | 142, −0,10 %, −1,14 | refutada |
| R2 | R1 con BTC quieto (\|z_BTC\| < 1) | k 4, H 4 | 805 | 2,9 | −0,26 % | −0,52 % | −1,07 | −2,05 | 0,00 | −0,40 · −0,73 % | −0,32 % (1,00) | −78 / −6 % | 53, −0,02 %, −0,10 | refutada |
| R3 | R1 (k 3) con volumen ≥ m × mediana | m 4, H 4 | 2.003 | 7,1 | +0,09 % | −0,22 % | −1,00 | −2,08 | 0,00 | −0,25 · −0,25 % | −0,30 % (0,04) | −46 / −41 % | 175, −0,19 %, −2,26 | refutada |

Las 12 variantes tienen SR IS negativo (−0,80 a −1,83). Con H = 12 el bruto de la pata A es negativo en las tres (−0,11 a −0,87 %).

**Lectura.** El residuo de una barra revierte apenas: el bruto de la operación cubierta ronda +0,05-0,08 % a 4 h, un cuarto del costo de dos patas (≈ 0,29 %).
A 12 h el salto propio sigue en su dirección en lugar de cerrarse, y más cuando BTC estuvo quieto (R2), o sea que los saltos idiosincráticos traen información
del par y no son flujo forzado. El filtro de volumen (R3) mejora el bruto y le gana al placebo (p 0,04), pero el neto sigue en −0,22 %/op; no alcanza ni a cubrir una pata.
**Conclusión.** 0 candidatas para @validacion. Cierra la familia 7 junto con H10 y F2: la reversión entre alts y BTC a 1-4 h no paga costos taker de dos patas.
Una posible continuación del residuo a 12 h (R2) no se probó como regla propia: sería una ronda nueva y sumaría a N.

## Ronda 7G · números redondos (@quant, familia 9) — 2026-11-30 · 0 candidatas §5.1, 0 débiles, 4 refutadas
Pre-registro `research/round4_hf/PREREG_7G_roundnumbers.md` (commit 79af499, antes de correr). Código `r7g_run.py`; resultados `out/results_7G.json`, series `out/daily_7G_G*_IS.csv`.
1 h, 6 pares USDT-M, IS 2020-01-01 → 2026-05-31, OOS desde 2026-06-01 abierto solo tras `r7g_IS_frozen.json`. Costo 0,14 % RT + funding.
Paso redondo s = 10^(floor(log10 P) − 1) (BTC 1.000, ETH 100, SOL/BNB 10, XRP 0,1, DOGE 0,01); nivel mayor 5·s.
Mecanismo (Osler 2003/2005): take-profit justo antes del número (rebote), stops justo después (cascada al cruzar).
**N nuevo = 16 → N global 683.** Placebo: la elegida con niveles corridos medio paso (no suma).

| hip | regla | elegida | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 683 | costos×2 | mitades | ±20 % (SR) | placebo neto/trade | bull/bear | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G1 | rechazo antes del nivel s | b 0,2 %, H 12 | 2.637 | 7,9 | +0,00 % | −0,13 % | −0,94 | −1,19 | 0,00 | −119 % | −28 / −30 % | −0,95 · −1,23 | −0,12 % | −34 / −23 % | 376, −0,22 %, −2,69 | refutada |
| G2 | continuación tras cruzar s | c 0,3 %, H 12 | 12.493 | 37,3 | +0,04 % | −0,11 % | −0,88 | −1,19 | 0,00 | −512 % | −84 / −137 % | −1,48 · −0,45 | −0,12 % | −116 / −105 % | 847, −0,16 %, −2,28 | refutada |
| G3 | rechazo antes del nivel 5·s | b 0,5 %, H 12 | 2.170 | 6,5 | −0,05 % | −0,19 % | −1,19 | −0,64 | 0,00 | −119 % | −57 / −11 % | −1,20 · −0,96 | −0,20 % | −41 / −28 % | 282, −0,28 %, −2,64 | refutada |
| G4 | continuación tras cruzar 5·s | c 0,3 %, H 12 | 4.166 | 12,5 | +0,17 % | +0,02 % | 0,08 | −0,74 | 0,00 | −84 % | +72 / −59 % | −0,39 · +0,03 | −0,07 % | +28 / −14 % | 304, −0,37 %, −3,16 | refutada |

**Lectura.** En los niveles s el precio no frena ni acelera más que en niveles al azar: el real y el placebo de medio paso tienen el mismo neto (−0,12 % vs −0,13 % en G1, −0,11 % vs −0,12 % en G2).
Solo G4 (cruce de un nivel mayor) le gana al placebo por 0,09 pp, con bruto +0,17 % por trade, pero todo el PnL está en la primera mitad (2020-2023), el WF es −0,74 y el OOS pierde −0,37 %/trade.
**Conclusión.** 0 candidatas para @validacion. Cierra la familia 9. Si los números redondos movían el precio en cripto, el efecto ya no paga 0,14 % de costo.

## Ronda 7H · mapa estimado de liquidaciones (@quant, familia 10, T-50) — 2026-11-30 · 0 candidatas §5.1, 0 débiles, 2 refutadas
Pre-registro `research/round4_hf/PREREG_7H_liqmap.md` (commit d98955a, antes de correr). Código `r7h_run.py` (710fb53); resultados `out/results_7H.json`, series `out/daily_7H_K*_IS.csv`.
1 h, 6 pares USDT-M, OI 5 m de data.binance.vision llevado a 1 h, IS hasta 2026-05-31, OOS desde 2026-06-01 abierto solo tras `r7h_IS_frozen.json`. Costo 0,14 % RT + funding.
Mecanismo: cada aumento de OI deja largos liquidables en P·(1 − 1/λ) y cortos en P·(1 + 1/λ); el precio es atraído hacia el lado con más masa a ±2 %.
**N nuevo = 8 → N global 691.** Placebo: misma barra de señal, dirección al azar (50 réplicas; no suma).

| hip | reparto | elegida | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 691 | costos×2 | mitades | ±20 % H (SR) | placebo p (neto medio) | bull/bear | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| K1 | simétrico f = 0,5 | λ 10, H 12 | 4.642 | 16,4 | +0,09 % | −0,05 % | −0,32 | −0,32 | 0,00 | −150 % | −34 / −7 % | −0,62 · −0,27 | 0,04 (−0,14 %) | −17 / −24 % | 449, −0,16 %, −1,01 | refutada |
| K2 | por agresor | λ 10, H 12 | 4.639 | 16,4 | +0,09 % | −0,06 % | −0,35 | −0,25 | 0,00 | −152 % | −34 / −10 % | −0,61 · −0,29 | 0,06 (−0,14 %) | −18 / −26 % | 446, −0,16 %, −1,03 | refutada |

**Lectura.** El mapa tiene algo de información de dirección: el bruto (+0,09 %/trade) le gana al placebo de dirección (p 0,04-0,06), pero es un tercio de lo que hace falta para pagar 0,14 % RT + funding. Las 8 variantes pierden en IS; ±20 % del umbral de dominancia no cambia nada (no es el filtro que muerde). En OOS el bruto desaparece (−0,01 %).
**Conclusión.** 0 candidatas para @validacion. Cierra la familia 10. El mapa estimado no sirve como señal propia; queda como posible filtro si la familia 8 (forceOrder real) da algo.

## Ronda 7I · margen de Bitfinex (@quant, familia 11, T-50) — 2026-11-30 · 0 candidatas §5.1, 0 débiles, 3 refutadas
Pre-registro `research/round4_hf/PREREG_7I_bitfinex.md` (commit f4b3cb5, antes de correr). Código `r7i_fetch.py`, `r7i_run.py` (c7ed91a); resultados `out/results_7I.json`, series `out/daily_7I_B*_IS.csv`.
1 h, posiciones long/short de margen de Bitfinex (BTC, ETH, SOL, XRP, DOGE; BNB no tiene margen) y `amount_used` de fUSD, alineado con una hora de holgura a las velas 1 h de Binance USDT-M. IS 2021-03-01 → 2026-05-31, OOS desde 2026-06-01 abierto solo tras `r7i_IS_frozen.json`. Costo 0,14 % RT + funding, 1/6 por par.
Mecanismo: el margen de Bitfinex lo usan cuentas grandes y lentas; su flujo o el costo de apalancarse en USD anticiparía el precio de Binance, que mueve el apalancamiento minorista.
**N nuevo = 12 → N global 703** (contado desde el pre-registro). Placebo: señales de la elegida corridas circularmente 7-180 días (50 réplicas; no suma).

| hip | elegida (k/q, H) | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 703 (N 12) | costos×2 | mitades | ±20 % (SR 0,8 · 1,2) | placebo p | bull/bear | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1 · seguir el flujo de margen | 2, 24 | 2.315 | 8,45 | +0,02 % | −0,12 % | −0,42 | −0,65 | 0,00 (0,00) | −98,7 % | −49,6 / +4,9 % | −0,48 · −0,57 | 0,40 | −53,5 / +8,8 % | −0,02 | 236, −0,25 %, −1,25 | refutada |
| B2 · combustible de squeeze | 90, 24 | 2.512 | 9,17 | +0,06 % | −0,07 % | −0,34 | −0,34 | 0,00 (0,01) | −90,1 % | −22,7 / −8,9 % | −0,92 · −0,40 | 0,14 | −12,2 / −19,4 % | 0,08 | 320, −0,06 %, −0,38 | refutada |
| B3 · demanda de USD prestado | 3, 24 | 226 | 0,83 | −0,10 % | −0,23 % | −0,26 | −1,37 | 0,00 (0,01) | −13,9 % | −13,3 / +4,7 % | −0,87 · +0,17 | 0,58 | +1,6 / −10,3 % | −0,03 | 18, +1,51 %, 1,30 | refutada |

**Lectura.** Las 12 variantes pierden en IS. B1 y B2 operan 8-9 veces por semana, pero el bruto (+0,02-0,06 %/trade) no paga ni la mitad del costo y ninguna le gana al placebo de tiempo. B3 tiene muy pocos trades y su OOS positivo (18 trades) es ruido frente a un IS y un WF negativos.
**Conclusión.** 0 candidatas para @validacion. El margen de Bitfinex no anticipa el precio de Binance a 12-24 h. Cierra la familia 11.

## Ronda 7J · base de los trimestrales USDT-M de Binance (@quant, familia 12, T-50) — 2026-11-30 · 0 candidatas §5.1, 1 débil (Q2), 2 refutadas
Pre-registro `research/round4_hf/PREREG_7J_quarterly.md` (commit 5c77e82, antes de correr). Código `r7j_fetch.py`, `r7j_run.py`; resultados `out/results_7J.json`, series `out/daily_7J_Q*_IS.csv`.
1 h, BTC y ETH (trimestral frontal rolado 14 días antes del vencimiento), base anualizada vs perp, IS 2021-03-01 → 2026-05-31, OOS desde 2026-06-01 abierto solo tras `r7j_IS_frozen.json`. Costo 0,14 % RT + funding, 1/6 por par.
Mecanismo: la prima del trimestral la ponen traders de base lentos y se ajusta con retraso a la demanda apalancada del perp (o la adelanta).
**N nuevo = 12 → N global 715.** Placebo: señales de la elegida corridas circularmente 7-180 días (50 réplicas; no suma).
Diagnóstico pedido por @investigacion: corr diaria base trimestral vs funding anualizado 0,78 (BTC) / 0,75 (ETH) ≥ 0,7, así que la familia se solapa con F3 (base spot-perp); no cambia nada porque ninguna regla llega a edge.

| hip | elegida (k, H) | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 715 (N 12) | costos×2 | mitades | ±20 % (SR 0,8 · 1,2) | placebo p | bull/bear | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Q1 · base extrema, contrarian | 3, 24 | 276 | 1,01 | +0,22 % | +0,11 % | 0,17 | −0,11 | 0,00 (0,10) | −1,5 % | +2,3 / +2,7 % | −0,52 · +0,55 | 0,12 | +1,7 / +3,3 % | 0,02 | 71, +0,03 %, 0,13 | refutada |
| Q2 · brecha base vs carry del perp | 2, 24 | 490 | 1,79 | +0,29 % | +0,18 % | 0,36 | 0,34 | 0,01 (0,20) | +3,3 % | +18,0 / −3,3 % | +0,08 · +0,30 | 0,02 | −0,8 / +15,6 % | −0,00 | 54, −0,05 %, −0,18 | débil |
| Q3 · salto de base, seguir | 3, 12 | 521 | 1,90 | +0,05 % | −0,09 % | −0,28 | −0,74 | 0,00 (0,01) | −20,2 % | +2,9 / −11,0 % | −1,06 · −0,71 | 0,32 | −2,2 / −5,9 % | 0,02 | 107, −0,43 %, −3,22 | refutada |

**Lectura.** Q2 es lo único con algo: le gana al placebo de tiempo (p 0,02), WF positivo y sobrevive a costos ×2, pero SR 0,36 está lejos de 1, el neto por trade (0,18 %) no llega a 3× el costo, toda la ganancia está en la primera mitad y en mercado bajista (toro −0,8 %), y el OOS es negativo. Q1 depende de un umbral que con −20 % pasa a perder 22 %. Q3 pierde en todo.
**Conclusión.** 0 candidatas para @validacion. Q2 queda como débil sin forward (no gana en toro, no aporta a la 6). Cierra la familia 12.

## Ronda 7K · prima COIN-M vs USDT-M de Binance (@quant, familia 13, T-50) — 2026-11-30 · 0 candidatas §5.1, 0 débiles, 3 refutadas
Pre-registro `research/round4_hf/PREREG_7K_coinm.md` (commit dd88e53, antes de correr). Código `r7k_fetch.py`, `r7k_run.py`; resultados `out/results_7K.json`, series `out/daily_7K_C*_IS.csv`.
1 h, 6 pares, S = prima del perp COIN-M sobre su índice − prima del USDT-M (premiumIndexKlines de data.binance.vision), cobertura IS ≥ 0,90 en los 6 pares. IS 2021-03-01 → 2026-05-31, OOS desde 2026-06-01 abierto solo tras `r7k_IS_frozen.json`. Costo 0,14 % RT + funding, 1/6 por par.
Mecanismo: el COIN-M lo usan mineros y cuentas con colateral cripto; si su prima se separa de la del USDT-M, ese flujo arrastraría al mercado grande en 12-24 h.
**N nuevo = 12 → N global 727** (contado desde el pre-registro). Placebo: señales de la elegida corridas circularmente 7-180 días (50 réplicas; no suma).
Diagnóstico de cruce con la 6: corr diaria S vs funding USDT-M anualizado entre −0,18 y −0,39 en BTC, ETH, BNB, XRP y DOGE; en SOL −0,81 (la prima COIN-M de SOL casi no se mueve, así que S es la prima USDT-M con signo cambiado). Como ninguna regla llega a edge, no se pasa a @investigacion.

| hip | elegida (k, H) | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 727 (N 12) | costos×2 | mitades | ±20 % (SR 0,8 · 1,2) | placebo p | bull/bear | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 · seguir al COIN-M | 3, 24 | 1.246 | 4,55 | −0,14 % | −0,26 % | −0,48 | −0,52 | 0,00 (0,00) | −81,7 % | −9,2 / −43,4 % | −1,19 · −0,16 | 0,52 | −50,1 / −2,6 % | −0,01 | 113, +0,34 %, 1,44 | refutada |
| C2 · USDT-M solo, contrarian | 3, 12 | 832 | 3,04 | +0,01 % | −0,10 % | −0,17 | −0,26 | 0,00 (0,02) | −32,7 % | +15,3 / −28,6 % | −0,44 · −0,05 | 0,30 | −31,5 / +18,1 % | 0,01 | 92, +0,08 %, 0,41 | refutada |
| C3 · salto del diferencial, seguir | 3, 24 | 1.073 | 3,92 | +0,18 % | +0,06 % | 0,09 | −0,30 | 0,00 (0,07) | −15,0 % | +52,8 / −42,7 % | −1,29 · +0,05 | 0,20 | −39,0 / +49,0 % | −0,03 | 102, −0,10 %, −0,51 | refutada |

**Lectura.** 11 de 12 variantes pierden en IS. C3 (k 3, H 24) es la única positiva (SR 0,09), pero está en el borde de la grilla, con −20 % de k pasa a SR −1,29, el WF es negativo, no le gana al placebo (p 0,20), toda la ganancia está en la primera mitad y en mercado bajista, y el OOS pierde. El OOS positivo de C1 (113 trades) contradice un IS y un WF negativos en los cinco años previos; no se toma como señal.
**Conclusión.** 0 candidatas para @validacion. La prima COIN-M no anticipa al USDT-M a 12-24 h. Cierra la familia 13.

## Ronda 7L · prima de Coinbase y prima de USDT (@quant, familia 14, T-52) — 2026-11-30 · 0 candidatas §5.1, 1 débil (P3), 2 refutadas
Pre-registro `research/round4_hf/PREREG_7L_coinbase.md` (commit bc3018b, antes de bajar datos). Código `r7l_fetch.py`, `r7l_run.py`, `r7l_diag.py`; resultados `out/results_7L.json`, `out/diag_7L_P3.json`, series `out/daily_7L_P*_IS.csv`.
1 h. P = log(Coinbase <C>-USD / (USDT-USD × Binance spot <C>USDT)); U = log(USDT-USD de Coinbase); z causal a 720 barras. IS 2021-06-01 → 2026-05-31, OOS desde 2026-06-01 abierto solo tras `r7l_IS_frozen.json`. 0,14 % RT + funding, 1/6 por par.
Cobertura de P en el IS: BTC 0,999, ETH 0,999, SOL 0,99, DOGE 0,998; XRP 0,576 (Coinbase lo relistó el 2023-07-13) y BNB sin cotización, así que P1/P2 corren en 4 pares. P3 usa la misma U para los 6.
**N nuevo = 12 → N global 751** (contado desde el pre-registro). Placebo: corrimiento circular 7-180 días, 50 réplicas (no suma).

| hip | elegida (k, H) | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 751 (N 12) | costos×2 | mitades | ±20 % (SR 0,8 · 1,2) | placebo p | bull/bear | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P1 · seguir la prima de Coinbase | 3, 12 | 1.142 | 4,38 | +0,13 % | −0,00 % | −0,01 | −0,59 | 0,00 (0,05) | −27,3 % | +20,6 / −21,3 % | −0,29 · +0,49 | 0,08 | −2,6 / +2,0 % | 0,01 | 122, −0,29 %, −1,99 | refutada |
| P2 · salto de prima a 24 h, seguir | 3, 24 | 877 | 3,36 | +0,20 % | +0,08 % | 0,16 | −0,27 | 0,00 (0,09) | −8,8 % | +31,7 / −20,0 % | −0,17 · −0,24 | 0,10 | +6,0 / +5,6 % | −0,01 | 88, −0,31 %, −1,62 | refutada |
| P3 · prima de USDT sobre el dólar | 3, 12 | 906 | 3,48 | +0,79 % | +0,62 % | 0,88 | 0,73 | 0,16 (0,60) | +72,2 % | +48,6 / +44,8 % | +0,38 · +0,43 | 0,00 | +57,8 / +35,5 % | 0,03 | 78, +0,87 %, 2,05 | débil |

**Lectura P1/P2.** La prima de Coinbase tiene bruto positivo en el IS (0,13-0,20 % por trade) pero por debajo del costo; el WF es negativo, la segunda mitad pierde y el OOS pierde también en bruto. Refutadas.
**Lectura P3.** Es la regla más pareja que salió de la ronda 4: positiva en las 4 variantes de la grilla, en ambas mitades, en toro y en oso, con costos ×2, con ±20 % y en el OOS, y le gana a las 50 réplicas del placebo. No llega a edge porque el SR IS (0,88) queda debajo de 1 y el DSR con N 751 da 0,16. El diagnóstico de concentración (`diag_7L_P3.json`) explica por qué: la misma señal entra en los 6 pares a la vez, así que los 906 trades son **64 episodios independientes** (≈ 0,25 por semana). Los 10 mejores episodios suman el 107 % del PnL; sin ellos el IS da −7,0 %. El mayor es el de Terra/LUNA (2022-05-02, +31,4 % de los 93,3 %), seguido por la crisis de USDC (2023-03-09, +14,8 %). El peor es FTX (2022-11-08, −24,9 %). Tasa de acierto por episodio 0,66; asimetría diaria −6,6 y curtosis 295.
**Conclusión.** 0 candidatas para @validacion. P3 queda como débil: la prima de USDT marca episodios de estrés del dólar digital y la dirección siguiente del mercado, pero con 64 episodios en 5 años no se puede separar de la suerte en 3-4 eventos. No se ajusta más sobre esta muestra (el OOS ya está abierto). Cierra la familia 14. Como las P1/P2 dieron bruto IS > 0, se corre la familia 16 tal como estaba condicionada en la cola.

## Ronda 7M · prima de Coinbase en la apertura de EE. UU. (@quant, familia 16, T-52) — 2026-11-30 · 0 candidatas §5.1, 1 débil (M2), 1 refutada
Pre-registro `research/round4_hf/PREREG_7M_cbopen.md` (commit 9ddc8d6, antes de correr; se corrió porque 7L P1/P2 dieron bruto IS > 0). Código `r7m_run.py`, `r7m_diag.py`; resultados `out/results_7M.json`, `out/diag_7M_M2.json`.
Datos de 7L. Pares BTC, ETH, SOL, DOGE (1/6 por par). Días hábiles; ventana = barras de 09:00 y 10:00 NY; decisión a las 11:00 NY, ejecución al open siguiente. z contra 60 días hábiles. IS 2021-06-01 → 2026-05-31, OOS abierto tras `r7m_IS_frozen.json`.
**N nuevo = 8 → N global 759.**

| hip | elegida (k, H) | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 759 (N 8) | costos×2 | mitades | ±20 % (SR 0,8 · 1,2) | placebo p | bull/bear | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1 · cambio de prima en la apertura | 1,5, 4 | 515 | 1,98 | +0,28 % | +0,14 % | 0,44 | 0,21 | 0,01 (0,31) | +0,4 % | +5,2 / +7,3 % | +0,28 · +0,76 | 0,00 | +4,1 / +8,3 % | 0,08 | 45, +0,05 %, 0,33 | refutada (neto < costo, costos×2 ≈ 0) |
| M2 · nivel de prima en la apertura | 1,5, 8 | 534 | 2,05 | +0,40 % | +0,26 % | 0,71 | 0,67 | 0,04 (0,55) | +10,8 % | +10,4 / +12,9 % | +0,60 · +1,26 | 0,02 | +15,1 / +8,2 % | 0,07 | 47, +0,48 %, 1,77 | débil |

**Lectura M2.** Positiva en las 4 variantes, en ambas mitades, en toro (más que en oso), con costos ×2, con ±20 % y en el OOS, y le gana al placebo (p 0,02). Corr con la 6: 0,07. No llega a edge: SR IS 0,71 < 1, DSR 759 = 0,04 y el neto por trade (0,26 %) no llega a 3 veces el costo (0,42 %). Diagnóstico: 405 días con señal (1,3 pares por día), acierto por día 0,49; los 5 mejores días suman 19,5 de los 23,2 % (2022-05-11 Terra, 2024-11-11 elecciones, 2025-10-10 la liquidación grande); sin los 10 mejores el IS da −5,2 %. La ganancia viene de colas a favor, no de un sesgo diario estable. La grilla mejora con k (1,5 es el borde) y con +20 % sube a SR 1,26 con 325 trades: eso sugiere probar k más alto, pero el OOS ya está abierto, así que solo vale como pre-registro nuevo con N sumado o como forward.
**Lectura M1.** El cambio de prima tiene bruto positivo pero el neto apenas cubre el costo (costos ×2 = +0,4 %). Refutada.
**Conclusión.** 0 candidatas para @validacion. M2 queda como débil viva; igual que P3 de 7L, gana también con BTC sobre su SMA200. Cierra la familia 16.

## Ronda 7N · compras recurrentes por calendario (@quant, familia 17) — 2026-11-30 · 0 candidatas §5.1, 2 refutadas
Pre-registro `research/round4_hf/PREREG_7N_calendar.md` (commit ff55053, antes de correr). Código `r7n_run.py`; resultados `out/results_7N.json`, variantes congeladas `out/r7n_IS_frozen.json`.
Mecanismo: flujo comprador sin información en fechas fijas (compra recurrente, nómina, rebalanceo de fin de mes; turn-of-the-month de acciones). Solo largos, 6 pares 1 h (1/6 por par), entrada 00:00 UTC del día marcado + offset. IS 2021-06-01 → 2026-05-31, OOS abierto tras congelar.
**N nuevo = 8 → N global 767.**

| hip | elegida (offset, H) | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 767 (N 8) | costos×2 | mitades | ±20 % H (SR 0,8 · 1,2) | placebo p | bull/bear | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 · fin/inicio de mes | −1 d, 96 h | 360 | 1,38 | +0,63 % | +0,42 % | 0,32 | −0,29 | 0,01 (0,23) | +25,8 % | +40,7 / −6,7 % | 0,10 · 0,01 | 0,26 | +25,4 / +8,7 % | −0,08 | 30, +0,17 %, 0,18 | refutada (WF < 0, placebo p 0,26, ±20 % ≈ 0) |
| T2 · días 1 y 15 | −1 d, 48 h | 720 | 2,76 | +0,86 % | +0,70 % | 0,80 | 0,58 | 0,07 (0,63) | +68,7 % | +111,5 / −26,2 % | 0,56 · 0,61 | 0,06 | +51,3 / +34,0 % | −0,09 | 66, −0,60 %, −0,71 | refutada (placebo p 0,06 > 0,05, 2.ª mitad y OOS pierden) |

**Lectura.** T2 parece buena en el IS completo (0,70 % neto por trade, 2,8 ops/sem, estable a ±20 %), pero toda la ganancia está en 2021-2023: desde 2023-12 pierde 26 % y el OOS pierde 0,60 % por trade. El placebo que corre las fechas 7-180 días da SR medio 0,03 y no la descarta con p ≤ 0,05. Es un efecto que, si existió, se arbitró o era ruido del mercado de 2021. T1 no pasa walk-forward. Ninguna cruza con la 6 (corr −0,08/−0,09).
**Conclusión.** 0 candidatas para @validacion. Cierra la familia 17.

## Ronda 7O · saltos de precio con OI nuevo vs sin OI nuevo (@quant, familia 18) — 2026-11-30 · 0 candidatas §5.1, 2 refutadas
Pre-registro `research/round4_hf/PREREG_7O_oisplit.md` (commit e72dad4, antes de correr). Código `r7o_run.py`; resultados `out/results_7O.json`, `out/r7o_IS_frozen.json`.
Datos: metrics 5 m de la ronda 5A (OI por par). Salto = |r 1 h| ≥ k·σ(720); zOI = z(720) del cambio log de OI en la barra (OI 0 tratado como faltante, corregido antes de ver resultados). IS 2021-06-01 → 2026-05-31.
**N nuevo = 8 → N global 775.**

| hip | elegida (k, H) | trades IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 775 (N 8) | costos×2 | mitades | ±20 % (SR 0,8 · 1,2) | placebo p | bull/bear | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| O1 · revertir salto con OI nuevo | 3, 4 | 1.184 | 4,54 | +0,00 % | −0,13 % | −0,52 | −0,66 | 0,00 (0,00) | −52,6 % | +3,3 / −28,2 % | −0,65 · −0,22 | 0,12 | −12,7 / −12,3 % | 0,01 | 128, +0,11 %, 0,80 | refutada (bruto 0) |
| O2 · seguir salto sin OI nuevo | 3, 8 | 1.902 | 7,30 | −0,01 % | −0,15 % | −0,57 | −0,64 | 0,00 (0,00) | −90,3 % | −33,4 / −12,6 % | −1,32 · −0,47 | 0,32 | −34,7 / −11,2 % | 0,04 | 232, −0,32 %, −1,76 | refutada (bruto 0) |

**Lectura.** Las 8 variantes tienen bruto entre −0,11 % y +0,00 % por trade: el signo del cambio de OI no separa saltos que revierten de saltos que siguen a 4-8 h. Con lo de M7, H8 y K1-K2, el OI de Binance a 1 h no aporta dirección por encima del costo en estos pares.
**Conclusión.** 0 candidatas. Cierra la familia 18.

## Ronda 7P · tamaño medio de trade en saltos de 1 h (@quant, familia 20, T-53) — 2026-11-30 · 0 candidatas §5.1, 2 débiles
Pre-registro `research/round4_hf/PREREG_7P_tradesize.md` (commit 267c8fb, antes de correr). Código `r7p_fetch.py`, `r7p_run.py`; resultados `out/results_7P.json`, `out/r7p_IS_frozen.json`.
Datos: klines 1 h USDT-M con volumen en USDT y número de trades. Salto = |r 1 h| ≥ k·σ(720); zS = z(720) de log(volumen USDT / trades). IS 2021-06-01 → 2026-05-31.
**N nuevo = 8 → N global 791** (783 tras corregir el doble conteo de 7O e Inv #3, que anotaron ambas 775).
Familia 19 (prima USDC de Binance) descartada sin correr: log(1/USDCUSDT) correlaciona 0,93 en nivel y 0,81 en cambios de 1 h con USDT-USD de Coinbase (P3 de 7L); sería reabrir 7L.

| hip | elegida (k, H) | trades IS | episodios IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 791 | costos×2 | mitades | ±20 % (SR 0,8 · 1,2) | placebo p | bull/bear | sin 10 mejores días | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 · seguir salto con trades grandes | 3, 24 h | 1.101 | 742 | 4,22 | +0,39 % | +0,24 % | 0,57 | 0,10 | 0,03 | +17,5 % | +17,0 / +26,2 % | 0,68 · 0,06 | 0,02 | +57,4 / −14,3 % | −10,5 % | −0,05 | 109, −0,32 %, −0,85 | débil |
| A2 · revertir salto con trades chicos | 2,5, 8 h | 438 | 275 | 1,68 | +0,47 % | +0,35 % | 0,57 | 0,51 | 0,02 | +15,1 % | +28,0 / −2,7 % | 0,36 · 0,29 | 0,02 | +8,5 / +16,8 % | −16,2 % | −0,01 | 71, −0,14 %, −0,55 | débil |

**Lectura.** Las dos ganan en IS por encima del placebo de tiempo (p 0,02) y A1 gana en mercado alcista, pero ninguna pasa §2: DSR ≤ 0,03 con N 791, neto < 0,42 %/trade, y sin los 10 mejores días el IS queda negativo en las dos (regla de T-53: no pasan de débil). A1 es frágil (k ×1,2 → SR 0,06; WF 0,10) y A2 pierde en la segunda mitad (skew 5,1: vive de pocos días). El OOS sellado pierde en las dos.
**Conclusión.** 0 candidatas. Cierra la familia 20. No se suman a la cartera 7E (selección a posteriori, mismo criterio que P3 y M2).

## Ronda 7Q · ruptura tras compresión de volatilidad, 4 h (@quant, familia 21, T-53) — 2026-11-30 · 0 candidatas §5.1, 1 refutada
Pre-registro `research/round4_hf/PREREG_7Q_compression.md` (commit d1150c4, antes de correr). Código `r7q_run.py`; resultados `out/results_7Q.json`, `out/r7q_IS_frozen.json`.
Compresión = rango de 24 h ≤ cuantil q de los 60 días previos; caja válida 6 barras; ruptura del techo/piso al cierre de 4 h. IS 2021-06-01 → 2026-05-31.
**N nuevo = 4 → N global 795.** Corrección de código antes de ver resultados: variable de ruta mal renombrada (NameError al cargar), sin cambio de reglas.

| hip | elegida (q, H) | trades IS | episodios IS | ops/sem | bruto | neto/trade | SR IS | WF SR | DSR 795 | costos×2 | mitades | ±20 % (SR 0,8 · 1,2) | placebo p | bull/bear | sin 10 mejores días | corr 6 | OOS (trades, neto, SR) | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 · seguir ruptura de rango comprimido | 0,10, 24 h | 2.109 | 1.110 | 8,09 | +0,13 % | −0,02 % | −0,08 | −0,55 | 0,00 | −56,3 % | −16,1 / +8,9 % | 0,44 · −0,07 | 0,10 | −1,7 / −5,4 % | −67,9 % | 0,08 | 200, −0,36 %, −1,77 | refutada |

**Lectura.** Las 4 variantes pierden en IS (bruto entre −0,01 % y +0,13 % por trade): la ruptura de un rango comprimido no corre lo suficiente para pagar 0,14 %. El SR 0,44 de q ×0,8 es un control, no cambia el veredicto (WF −0,55, OOS −0,36 %/trade).
**Conclusión.** 0 candidatas. Cierra la familia 21.

## Familia 22 · rebalanceo de cierre de ETF apalancados de BTC/ETH (@quant) — 2026-11-30 · descartada por diseño, sin correr, N sin cambio
El examen fija 0,14 % ida y vuelta como taker (CRITERIO.md §2), así que una versión maker no es la que rinde @validacion, y el llenado maker al cierre carga selección adversa. El bruto esperado (0,1-0,3 % por evento) queda bajo 3 × costo. El flujo es chico: el rebalanceo de un 2× es ≈ 2 × AUM × r; con 2-3 mil M USD de AUM da ~150 M USD en un día de 3 %, frente a decenas de miles de M de volumen diario de BTC, y se cubre en buena parte con swaps y CME. BITU y ETHU arrancan en 2024 y BITX tenía AUM mínimo en 2023: el IS con flujo relevante no llega a 3 años.

## Ronda 7R · reversión tras la ventana del fixing BRR de los ETF spot, 1 h (@quant, familia 23) — 2026-11-30 · 0 candidatas §5.1, 1 refutada
Pre-registro `research/round4_hf/PREREG_7R_brrfix.md` (commit 4bb4b1f, antes de correr). Código `r7r_run.py`; resultados `out/results_7R.json`, `out/r7r_IS_frozen.json`. BTC desde 2024-01-11, ETH desde 2024-07-23; IS hasta 2026-05-31; costo 0,14 % + funding. N 795 → 799.

| Hipótesis | Elegida (k, H) | Trades IS | Ops/sem | Bruto / neto por trade | SR IS | WF | DSR 799 | MaxDD | Toro / oso | ±20 % SR | Pre-ETF BTC | Placebo de hora | Costos ×2 | OOS | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 · revertir la barra 15-16 h Londres si \|r\| ≥ k·sd | 1,5, 12 h | 371 | 2,98 | −0,07 % / −0,21 % | −0,94 | −2,33 | 0,00 | −12,3 % | −3,9 / −9,0 % | −0,98 · −0,67 | 169 tr, −0,61 % neto | media −0,29, p 0,91 | −21,6 % | 94 tr, −0,42 %, SR −2,02 | refutada |

**Lectura.** Las 4 variantes tienen bruto negativo (−0,03 % a −0,08 % por trade): el movimiento de la hora del fixing no se devuelve, ni antes ni después de los ETF. La hora real queda en el percentil 9 de las 24 horas. Corr. diaria con la 6: −0,06.
**Conclusión.** 0 candidatas. Cierra la familia 23; sigue la 24 (shock de volumen por hora de la semana).

## Ronda 7S · shock de volumen en hora tranquila vs base por hora de la semana, 1 h (@quant, familia 24) — 2026-11-30 · 0 candidatas §5.1, 1 refutada
Pre-registro `research/round4_hf/PREREG_7S_volhow.md` (commit fb58efe, antes de correr). Código `r7s_run.py`; resultados `out/results_7S.json`, `out/r7s_IS_frozen.json`. 6 pares, IS 2021-06-01 → 2026-05-31; costo 0,14 % + funding. N 799 → 803.

| Hipótesis | Elegida (m, H) | Trades IS | Ops/sem | Bruto / neto por trade | SR IS | WF | DSR 803 | MaxDD | Toro / oso | ±20 % SR | Horas ruidosas (control) | Placebo de tiempo | Costos ×2 | OOS | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| W1 · seguir la barra con volumen ≥ m × base de su hora de la semana, \|r\| ≥ σ, en hora tranquila | 4, 24 h | 2.118 (1.238 episodios) | 8,1 | +0,01 % / −0,13 % | −0,42 | −0,76 | 0,00 | −61,0 % | −16,9 / −28,8 % | −0,56 · −0,60 | 1.650 tr, −0,25 % neto, SR −0,64 | media −0,52, p 0,40 | −95,1 % | 210 tr, −0,07 %, SR −0,27 | refutada |

**Lectura.** Las 4 variantes pierden en IS (SR −0,42 a −1,12); el bruto va de −0,09 % a +0,01 % por trade, lejos del 0,4 % esperado. El shock de volumen en hora tranquila no anuncia continuación: el precio de la barra ya incorporó el flujo. En horas ruidosas pierde más, pero las dos versiones tienen bruto ≈ 0. Pierde en las dos mitades y en toro y oso. Corr. diaria con la 6: −0,03.
**Conclusión.** 0 candidatas. Cierra la familia 24; sigue la 25 (shocks diarios de tasas y dólar → BTC/ETH).

## Ronda 7T · shocks diarios de la tasa a 2 años de EE. UU. (FRED DGS2) → BTC/ETH (@quant, familia 25) — 2026-11-30 · 0 candidatas §5.1, 1 refutada
Pre-registro `research/round4_hf/PREREG_7T_rates.md` (commit dddb393, antes de correr). Código `r7t_run.py`; resultados `out/results_7T.json`, `out/r7t_IS_frozen.json`. BTC y ETH, entrada 12:00 UTC del día siguiente al dato; IS 2021-06-01 → 2026-05-31; costo 0,14 % + funding. N 803 → 807.

| Hipótesis | Elegida (k, H) | Trades IS | Ops/sem | Bruto / neto por trade | SR IS | WF | DSR 807 | MaxDD | Toro / oso | Mitades | ±20 % SR | Placebo de tiempo | Sin 10 mejores días | OOS | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Y1 · contra el salto de la tasa a 2 años si \|Δ\| ≥ k·σ_250 | 2, 24 h | 188 (94 episodios) | 0,72 | +0,69 % / +0,55 % | 0,64 | 0,14 | 0,04 | −6,6 % | +13,3 / +3,8 % | +20,6 / −3,5 % | 0,32 · 0,48 | media −0,01, p 0,06 | −5,2 % | 24 tr, −0,16 %, SR −0,40 | refutada (borde) |

**Lectura.** Es la primera familia de las últimas rondas con bruto IS por encima de 3 × costo (+0,69 %/trade) y las 4 variantes ganan en IS (SR 0,05-0,64), con signo del mecanismo y más en toro que en oso. Pero no pasa la vara pre-registrada: placebo p 0,06 (> 0,05), 94 episodios (< 100), toda la ganancia en la 1.ª mitad (2021-2023, ciclo de subas de la Fed), WF 0,14, sin los 10 mejores días −5,2 % y OOS 24 trades negativo. Lo mismo que las débiles anteriores: vive de pocos días de 2022. Corr. diaria con la 6: 0,07.
**Conclusión.** 0 candidatas. Cierra la familia 25 y la tanda 23-25. No se re-ajusta sobre esta muestra (OOS abierto).

## Familia 26 · deriva bajista de perps USDT-M recién listados (@quant) — 2026-11-30 · descartada por repetida, sin correr, N sin cambio
Es H18 de la ronda 4c (`PREREG_4c.md`, commit ff8bb27): corto en el open del día d tras el primer día de cotización, salida a D días, d ∈ {1; 3} × D ∈ {7; 14}, funding real, 588 listados desde 2021. Quedó refutada: bruto 2,49 % y neto 1,15 % por trade en IS, pero WF 730/182 con SR −0,40 y PnL −198 %, drawdown −84 % y OOS 17 trades con −0,39 %/trade. El plan de la familia 26 (d ∈ {1; 3} × D ∈ {7; 21}) comparte 3 de las 4 celdas con H18 y solo estira la salida, que no arregla lo que la mata: las colas de los listados que suben 2-5× en la primera semana. Además opera fuera de los 6 pares del encargo. No se corre: sería re-ajustar sobre una muestra ya mirada.

## Ronda 7U · shocks diarios del VIX (FRED VIXCLS) → BTC/ETH (@quant, familia 27) — 2026-11-30 · 0 candidatas §5.1, 1 refutada
Pre-registro `research/round4_hf/PREREG_7U_vix.md` (commit 8e05fd4, antes de correr). Código `r7u_run.py` (copia de `r7t_run.py`: cambia la serie y usa Δ ln VIX); resultados `out/results_7U.json`, `out/r7u_IS_frozen.json`. BTC y ETH, entrada 12:00 UTC del día siguiente al cierre del VIX; IS 2021-06-01 → 2026-05-31; costo 0,14 % + funding. N 807 → 811.

| Hipótesis | Elegida (k, H) | Trades IS | Ops/sem | Bruto / neto por trade | SR IS | WF | DSR 811 | MaxDD | Toro / oso | Mitades | ±20 % SR | Placebo de tiempo | Costos ×2 | Sin 10 mejores días | OOS | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| X1 · seguir el ajuste de riesgo: −sign(Δ ln VIX) si \|Δ\| ≥ k·σ_250 | 2, 24 h | 112 (56 episodios) | 0,43 | +0,17 % / +0,04 % | 0,04 | −0,19 | 0,00 | −7,3 % | +4,3 / −3,6 % | −2,7 / +3,4 % | −0,03 · −0,17 | media −0,21, p 0,22 | −1,9 % | −17,0 % | 16 tr, −2,48 %, SR −3,20 | refutada |

**Lectura.** 3 de las 4 variantes pierden en IS (bruto −0,12 % a −0,24 % por trade); la única positiva (k 2, 24 h) queda en +0,04 % neto con 56 episodios, se da vuelta al mover k ±20 % y no supera al placebo. El salto del VIX al cierre de EE. UU. ya está en el precio de BTC/ETH esa misma tarde (cripto cotiza a la vez), así que no queda deriva al día siguiente. Corr. diaria con la 6: −0,02.
**Conclusión.** 0 candidatas. Cierra la familia 27. Con 7T y 7U, las series macro diarias (tasa a 2 años, VIX) no dejan deriva ejecutable en BTC/ETH.

## Corrección del N (T-55) — 2026-11-30
Inv #4 (8 reglas) y 7S/7T se anotaron en paralelo y el contador quedó con dos filas en 807. El valor real tras 7T e Inv #4 es 795 + 4 (7R) + 4 (7S) + 4 (7T) + 8 (Inv #4) = **815**; con 7U (que se pre-registró como 807 → 811) pasa a **819**, y con 7V a **823**. El DSR de Y1 (7T) era 0,0349 con 807 y da 0,0347 con 815; X1 (7U) da 0,0009 con 811 y con 819. 7R y 7S dan 0,000 con cualquier N. Ningún veredicto cambia.
Numeración: T-55 llamó «27» a los deslistados y «28» a los tramos de apalancamiento, pero la familia 27 del log ya era el VIX (7U). Quedan como familia 28 (deslistados, 7V) y familia 29 (tramos).

## Ronda 7V · anuncios de deslistado de Binance → corto en el perp (@quant, familia 28 = «27 deslistados» de T-55) — 2026-11-30 · 0 candidatas, 1 refutada
Pre-registro `research/round4_hf/PREREG_7V_delist.md` (commit 8493527, antes de bajar precios). Datos: `r7v_fetch.py` (catálogo 161 «Delisting» de la web de anuncios de Binance, 447 artículos con hora de publicación; los títulos «Multiple» sin símbolos se resuelven con el `deliveryDate` de los perps SETTLING de `fapi/v1/exchangeInfo`; klines 1 h y funding de data.binance.vision). Código `r7v_run.py`, salida `out/results_7V.json`. Se excluyen los deslistados de pares BUSD y COIN-M (la moneda sigue cotizando en USDT-M). 67 anuncios de futuros y 82 de spot desde 2021, 152 símbolos con klines. Costo 0,14 % + funding real. N 819 → 823.

| Variante | Trades IS (episodios) | ops/sem | Neto/trade | Sharpe diario | MaxDD |
|---|---|---|---|---|---|
| futuros, 24 h | 40 | 0,14 | +2,17 % | 0,23 | −73 % |
| futuros, 72 h | 40 | 0,14 | +4,76 % | 0,45 | −73 % |
| **spot, 24 h (elegida)** | 28 | 0,10 | +4,98 % | 0,71 | −21 % |
| spot, 72 h | 28 | 0,10 | −4,19 % | −0,14 | −266 % |

Elegida spot 24 h: DSR 0,047 con N 823 (0,75 con N de ronda 4); sin los 10 mejores episodios el neto pasa a **−3,42 %/trade**; placebo de tiempo p = 0,06 (Sharpe medio −0,01); ±20 % de H: 19 h Sharpe 1,13, 29 h Sharpe 0,16; costos ×2 casi igual (el costo es chico frente a movimientos de 5-30 %); mitades: 5 trades −1,95 % y 23 trades +6,48 %; corr. diaria con la 6: 0,00. OOS (desde 2026-06-01, abierto después de congelar `r7v_IS_frozen.json`): 9 trades, −3,33 %/trade, Sharpe −1,03.

**Lectura.** El bruto es grande, pero lo hacen unos pocos derrumbes: sin los 10 mejores, las dos versiones pierden, y los cortos sufren subidas violentas (drawdown del 73 % en futuros y equity negativa en spot 72 h). Con 28-40 episodios no hay forma de llegar a 100 (lo decía el pre-registro). El placebo queda en p 0,06 y el OOS pierde. A eso se suma el riesgo de ejecución: estos perps pasan a reduce-only cerca del settlement y el spread es mucho mayor que 0,14 %.
**Conclusión.** Refutada. Cierra la familia 28.

## Familia 29 · cambios de tramos de apalancamiento y margen (T-55 «28») — descartada por diseño, N +0
No se corre, por tres motivos. (1) No hay mecanismo con dirección: bajar el apalancamiento máximo de un tramo obliga a reducir por igual a largos y cortos grandes, y Binance lo avisa con días de anticipación, así que el ajuste se reparte en el tiempo. Para los 6 pares del encargo los tramos afectados empiezan en decenas de millones de USDT de nocional, unas pocas cuentas. (2) La única versión con flujo forzado de un solo lado son los anuncios «Delist and Update the Leverage & Margin Tiers», que ya están dentro de 7V. (3) No hay historia pública de los tramos: `leverageBracket` solo da los vigentes y con clave, y la lista de noticias de Binance (catálogo 49, 4.531 artículos) devuelve 429 después de unas 20 consultas. Sacar la hora efectiva y el sentido de cada cambio exigiría bajar y leer cientos de artículos para una idea sin dirección.

## Ronda 7W · listados spot (Upbit KRW y Binance) de monedas que ya tienen perp USDT-M (@quant, familia 30) — 2026-11-30 · 0 candidatas, 1 débil (no candidata), 3 refutadas
Pre-registro `research/round4_hf/PREREG_7W_spotlist.md` (commit 8cc3f68, antes de bajar precios). Datos: `r7w_fetch_upbit.py` (828 avisos de la categoría «거래» de `api-manager.upbit.com`, con `first_listed_at`; el historial público empieza en 2022-01), `r7w_fetch_binance.py` (catálogo 48, 2.305 artículos), `r7w_fetch.py` (eventos + klines 1 h y funding de data.binance.vision). Código `r7w_run.py`, salida `out/results_7W.json`. 187 avisos KRW de Upbit y 168 «Binance Will List» desde 2021; con perp cotizando 24 h antes del aviso quedan **97 episodios Upbit y 24 Binance** en IS. Entrada en la barra 1 h siguiente al aviso, salida a 24 h, costo 0,14 % + funding real. N 823 → 827.

| Variante (IS 2021-01 → 2026-05) | Trades | Neto/trade | Sharpe diario | PnL | MaxDD |
|---|---|---|---|---|---|
| Upbit, revertir (corto) | 97 | −5,57 % | −0,76 | −99 % | −99 % |
| **Upbit, seguir (largo)** | 97 | **+5,29 %** | **0,72** | +406 % | −44 % |
| Binance, revertir | 24 | −1,00 % | −0,07 | −40 % | −64 % |
| Binance, seguir | 24 | +0,72 % | 0,05 | −13 % | −43 % |

Elegida Upbit-seguir: DSR **0,028** con N 827 (0,79 con N de ronda 4); sin los 10 mejores episodios el neto pasa a **−2,86 %/trade** (gana con pocos saltos de 50-200 %, acierta 43 %); placebo de tiempo p = 0,02 (Sharpe medio −0,02); ±20 % de H: 19 h Sharpe 0,76, 29 h 0,77; costos ×2: 0,71; mitades: 7 trades −0,22 % y 90 trades +5,72 % (casi todo es 2024-2026); WF 730/182 eligiendo entre las 4: Sharpe −0,69, PnL −88 %, alterna de variante en casi cada ventana; corr. diaria con la 6: 0,00. OOS (desde 2026-06-01, abierto después de congelar `r7w_IS_frozen.json`): 21 trades (0,81 ops/sem), −0,50 %/trade, Sharpe −0,20, DD −22 %.

**Lectura.** Hay una deriva alcista real en las 24 h siguientes a un aviso de listado KRW en Upbit (placebo p = 0,02), pero la media la hacen unas pocas monedas que siguen subiendo después del salto inicial; la mediana pierde. Con 97 episodios no llega a los 100 de CRITERIO §2, el DSR es 0,03, el walk-forward pierde y el OOS es negativo. Binance no tiene episodios suficientes (la mayoría de sus listados spot llegan antes que el perp).
**Conclusión.** Upbit-seguir: **débil** por la regla pre-registrada (IS > 0 y placebo p ≤ 0,05), no candidata (falla §2, WF y OOS). Las otras 3: refutadas. Cierra la familia 30.

## Ronda 7X · barrido fallido del máximo/mínimo del día anterior (@quant, familia 31, T-56) — 2026-11-30 · 0 candidatas, 1 refutada
Pre-registro `research/round4_hf/PREREG_7X_pdsweep.md` (commit c63c432, antes de correr). Código `r7x_run.py` (marco de `r7q_run.py`), salida `out/results_7X.json`, `out/r7x_IS_frozen.json`. 6 pares, 1 h, IS 2021-06-01 → 2026-05-31, costo 0,14 % + funding real. Regla: corto si la barra perfora el máximo del día UTC anterior en ≥ e y cierra debajo (largo simétrico en el mínimo), primera señal por lado y día, salida a H h. N 839 → 843.

| Variante (e, H) | Trades IS | Bruto/trade | Neto/trade | Sharpe diario |
|---|---|---|---|---|
| (0, 6 h) | 7.828 | +0,04 % | −0,10 % | −1,39 |
| (0, 24 h) | 5.421 | +0,01 % | −0,12 % | −0,68 |
| (0,5 %, 6 h) | 4.407 | +0,05 % | −0,09 % | −0,89 |
| **(0,5 %, 24 h)** elegida | 3.502 (2.117 episodios) | +0,03 % | −0,10 % | −0,43 |

Elegida: PnL IS −60 %, DD −70 %; placebo de tiempo p 0,30 (media −0,67); WF 730/182 −0,90; ±20 %: −0,22 / −0,36; costos ×2 −141 %; mitades −21 % / −39 %; toro −50 %, oso −10 %; sin los 10 mejores días −129 %; DSR (N 843) 0,00; corr. diaria con la 6 −0,005. OOS (abierto después de congelar): 277 trades, bruto −0,18 %, neto −0,32 %, Sharpe −1,49.

**Conclusión.** Refutada. La perforación fallida del rango del día anterior no revierte más que el azar: el bruto (≤ 0,05 %/trade) es un tercio del costo en las 4 variantes. Cierra la familia 31.

## Familia 32 · avisos de advertencia (Upbit «거래 유의», etiqueta de monitoreo de Binance) — descartada por diseño, N +0
El historial público de Upbit (828 avisos de la categoría trade) tiene 63 designaciones «거래 유의 종목 지정» nuevas en IS y 47 «유의 촉구» desde 2022-05, menos aún con perp USDT-M; la etiqueta de monitoreo de Binance sale en lotes (< 30 días de lote). No llega a 100 episodios independientes y, como 7V/7W, ganaría con pocos derrumbes grandes (filtro de T-56). Sin correr.

## Ronda 7Y · capitulación o squeeze de mercado entero (@quant, familia 33) — 2026-11-30 · 0 candidatas, 1 refutada
Pre-registro `research/round4_hf/PREREG_7Y_breadth.md` (commit 158af2d, antes de correr). Código `r7y_run.py` (marco de `r7x_run.py`), salida `out/results_7Y.json`, `out/r7y_IS_frozen.json`. 6 pares, 1 h, IS 2021-06-01 → 2026-05-31, costo 0,14 % + funding real. Regla: z = ret 1 h / σ de 168 barras previas; si ≥ 5 de 6 pares tienen z ≤ −k, largo en los 6; si ≥ 5 tienen z ≥ +k, corto en los 6; salida a H h. N 851 → 855.

| Variante (k, H) | Trades IS | Bruto/trade | Neto/trade | Sharpe diario |
|---|---|---|---|---|
| (2, 6 h) | 4.356 | −0,03 % | −0,17 % | −0,80 |
| (2, 24 h) | 3.186 | −0,06 % | −0,20 % | −0,53 |
| (3, 6 h) | 1.386 | −0,14 % | −0,28 % | −0,62 |
| **(3, 24 h)** elegida | 1.182 (197 episodios) | +0,15 % | +0,00 % | 0,01 |

Elegida: PnL IS +0,8 %, DD −49 %; placebo de tiempo p 0,40 (media −0,10); WF 730/182 −0,48; ±20 %: −0,67 / −0,03; costos ×2 −27 %; mitades +4,8 % / −4,1 %; toro −9,2 %, oso +10,0 %; sin los 10 mejores días −103 %; DSR (N 855) 0,00; corr. diaria con la 6 0,04. Por lado (informativo, no es variante): largos tras caída conjunta 810 trades, neto +0,26 %; cortos tras subida conjunta 372 trades, neto −0,56 %. OOS (abierto después de congelar): 192 trades, bruto −0,91 %, neto −1,05 %, Sharpe −3,04.

**Conclusión.** Refutada. La simultaneidad no agrega nada a la reversión por par de H1: 3 de 4 variantes tienen bruto negativo y la elegida queda en el costo, sin placebo ni WF. El lado largo positivo en IS no se convierte en variante nueva (sería elegirlo después de ver el resultado) y el OOS lo contradice. Cierra la familia 33. Sigue la 34 (8-K de Strategy en EDGAR).

## Familia 34 · compras de BTC de Strategy (MSTR) en el 8-K de EDGAR (@quant) — 2026-11-30 · descartada por diseño, N +0 (sigue 855)
Código `research/round4_hf/r8a_fetch.py`: baja `data.sec.gov/submissions` de CIK 1050446 y el documento principal de cada 8-K desde 2020-08-01 (240), y marca los que reportan BTC comprado en la semana (texto «acquired/purchased … bitcoin» o la tabla «BTC Acquired/Purchased»). `acceptanceDateTime` está en UTC (los 8-K del lunes salen 12:00-13:00 UTC = 8:00 ET).
Resultado del conteo, antes de mirar precios: 99 8-K de compra en IS (hasta 2026-05-31) y 12 en OOS; por año 2020: 3, 2021: 13, 2022: 5, 2023: 6, 2024: 14, 2025: 41, 2026 (IS): 17.
**Motivo del descarte.** No llega a los 100 episodios independientes del filtro de T-53/T-54, y 58 de los 99 caen en 18 meses (2024-11 → 2026-05), un solo régimen de BTC alcista con emisión ATM casi semanal: cualquier resultado sería de ese tramo (el mismo modo de falla que 7P/7T/7W). Además, desde 2024-11 el 8-K sale a hora fija el lunes y reporta compras ya ejecutadas entre el lunes y el domingo previos, así que el flujo forzado ya pasó por el precio antes de la señal; lo que queda es solo el efecto anuncio, con prior bajo. No se corrió ningún backtest ni se miraron precios alrededor de los 8-K.

## Ronda 8B · desarme del carry en yenes → corto BTC/ETH (@quant, familia 35) — 2026-11-30 · 0 candidatas, 1 débil no candidata
Pre-registro `research/round4_hf/PREREG_8B_yencarry.md` (commit 1e92f46, antes de correr). Datos `r8b_fetch.py` (USDJPY BID 1 h de Dukascopy, 2020-01 → 2026-10-30; 7 meses fallaron en la primera descarga, entre ellos 2024-08, y se rebajaron antes de correr: 82 meses completos, 42.615 velas). Código `r8b_run.py`, salida `out/results_8B.json`, `out/r8b_IS_frozen.json`. BTCUSDT y ETHUSDT 1 h, IS 2021-06-01 → 2026-05-31, costo 0,14 % + funding real. Regla: z = log-ret 1 h de USDJPY / σ de 168 velas de FX previas; si z ≤ −k (el yen se aprecia), corto en la apertura de la barra siguiente, salida a H h. N 855 → 859 en el pre-registro; DSR calculado con el N vigente al correr (867).

| Variante (k, H) | Trades IS | Bruto/trade | Neto/trade | Sharpe diario |
|---|---|---|---|---|
| (2, 6 h) | 1.350 | +0,10 % | −0,04 % | −0,21 |
| (2, 24 h) | 968 | +0,07 % | −0,05 % | −0,15 |
| **(3, 6 h)** elegida | 554 (225 episodios) | +0,20 % | +0,06 % | 0,24 |
| (3, 24 h) | 468 | +0,14 % | +0,02 % | 0,04 |

Elegida: PnL IS +17,8 %, DD −22 %, 2,1 ops/sem; placebo de tiempo p 0,00 (media −0,71); WF 730/182 −0,09 (−8,9 %); ±20 %: 0,03 / −0,17; costos ×2 −21 %; mitades +4,7 % / +13,1 %; toro +14,6 %, oso +3,3 %; sin los 10 mejores días −41,5 %; DSR (N 867) 0,003 (N de la ronda 0,30); corr. diaria con la 6 0,05. OOS (abierto después de congelar; FX hasta 2026-10-30): 68 trades, bruto −0,19 %, neto −0,33 %, Sharpe −1,63.

**Conclusión.** Débil, no candidata. Cumple «IS > 0 y placebo p ≤ 0,05», pero el placebo es poco exigente acá: cortos en horas al azar pierden en un IS alcista (media −0,71), así que p 0,00 solo dice que es mejor que estar corto a ciegas. Falla todos los filtros de edge: bruto 0,20 % < 0,4 %, WF negativo, sin los 10 mejores días −41 %, +20 % de k y H negativo y OOS negativo. El resultado depende de pocos días de pánico (agosto 2024). Cierra la familia 35 y la ronda 14 (33-35): 0 candidatas.

## Ronda 8C · prima coreana (Upbit KRW vs Binance USDT) → perps USDT-M (@quant, familia 36) — 2026-11-30 · 0 candidatas, 2 refutadas
Pre-registro `research/round4_hf/PREREG_8C_kimchi.md` (commit 44cae42, antes de bajar precios de Upbit). Datos `r8c_fetch.py` (velas de 1 h de Upbit KRW-BTC/ETH/XRP/DOGE 2021-06-01 → 2026-11-30, 48.115 velas por moneda; KRW/USD de FRED DEXKOUS con 1 día hábil de retraso). Código `r8c_run.py` (commit 0d8931e, antes de correr), salida `out/results_8C.json`, `out/r8c_IS_frozen.json`. IS 2021-06-01 → 2026-05-31, costo 0,14 % por pata + funding real; K2 es un par (perp i y BTCUSDT contrario, mismo nocional, 0,28 % por par). Prima media de mercado IS +1,9 pp. N 867 → 873 en el pre-registro; DSR con N 873.

| Variante | Trades IS | Bruto/trade | Neto/trade | Sharpe diario |
|---|---|---|---|---|
| K1 corto BTC/ETH, ΔP_BTC 24 h ≥ 1,5 pp | 510 | −0,53 % | −0,65 % | −1,17 |
| K1 corto, ≥ 3 pp | 58 | −0,90 % | −1,03 % | −0,47 |
| K2 largo i / corto BTC, R − mediana 168 h ≥ 2 pp | 28 | +0,96 % | +0,74 % | 0,25 |
| **K2 largo, ≥ 4 pp** elegida | 10 (10 episodios) | +2,95 % | +2,79 % | 0,42 |
| K2 corto i / largo BTC, ≥ 2 pp | 28 | −0,96 % | −1,30 % | −0,44 |
| K2 corto, ≥ 4 pp | 10 | −2,95 % | −3,35 % | −0,50 |

Elegida: PnL IS +9,3 %, DD −5,3 %, 0,04 ops/sem (6 DOGE, 4 XRP, 0 ETH); placebo de tiempo p 0,16 (media −0,08); WF 730/182 −0,62; ±20 %: 0,40 / 0,89 (14 y 6 trades); costos ×2 +8,4 %; mitades +7,6 % / +1,7 %; toro +10,9 %, oso −1,6 %; sin los 10 mejores días −7,5 %; DSR (N 873) 0,004; corr. diaria con la 6 −0,003. OOS: 0 trades.

**Conclusión.** Refutada la familia 36 tal como se pre-registró. K2 no tiene episodios: la prima propia de ETH/XRP/DOGE sobre la de BTC es casi constante (σ de R − mediana: ETH 0,12 pp, XRP 0,17 pp, DOGE 0,35 pp; horas ≥ 2 pp en 5 años: 9, 14 y 74), muy por debajo de los 150-300 episodios que estimé; con 10-28 trades no puede ser candidata y el placebo no la separa del azar. K1 corto pierde con 510 trades: cuando la prima coreana sube, BTC y ETH siguen subiendo 24 h (bruto −0,53 % para el corto). Esa lectura al revés (K1 largo, bruto ≈ +0,53 % y neto ≈ +0,39 %/trade, ~2 ops/sem) es post hoc: el IS ya está visto, así que solo se puede probar como hipótesis nueva pre-registrada con N +1 y juzgada en el OOS sellado (2026-06-01 →), con placebo de largos al azar porque el IS fue alcista.

**Ronda 15, resto (familias 37 y 38, @quant, T-62): descartadas por diseño, +0 a N.** 37 (taker buy ratio ≥ k en 3-4 h seguidas → seguir 4-12 h) es un subconjunto de R6d (z del desbalance taker 4 h; bruto +0,21 %/trade < 0,28 % de costos, ganancia solo en 2020-21) y de M5 (refutada). 38 (saltos del S&P 500 fuera de horario → BTC/ETH 6-24 h) usa el mismo canal de riesgo multiactivo que K3-22 (refutada) y 8B (débil). Ronda 15: 0 candidatas; N vigente 877.

## Ronda 8D · posicionamiento CME en el COT de la CFTC → BTC/ETH (@quant, familias 39 y 40, T-64) — 2026-11-30 · 0 candidatas, 2 refutadas
Pre-registro `research/round4_hf/PREREG_8D_cot.md` (c4a05a6; adenda C2 383b847, escrita tras ver C1), runner `r8d_run.py`. Datos: CFTC Traders in Financial Futures 2020-2026, Bitcoin CME (133741); señal el viernes 20:00 UTC (lunes si la semana tuvo feriado federal; fuera los reportes del cierre del gobierno 2025-09-30 → 2025-11-25). BTCUSDT + ETHUSDT 1 h, 1/2 cada uno, 0,14 % RT + funding real. IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 abierto solo tras `out/r8d*_IS_frozen.json`. 4 + 4 variantes, N 877 → 885.

| Regla | Elegida (k, H h) | Trades IS (episodios) | Ops/sem | Bruto · neto %/trade | SR IS | WF | Placebo p | Sin 10 mejores días | Toro / oso | Por lado (neto %) | OOS | Corr. 6 | DSR (N 885) | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 gestores de activos: Δ neto ≥ k σ → largo, ≤ −k σ → corto | 0, 120 | 408 (204) | 1,6 | +0,07 · −0,10 | −0,10 | −0,47 | 0,64 | −112 % | −50 / +30 % | largo +0,29 · corto −0,51 | 40 tr, −0,22 % | 0,01 | 0,00 | refutada |
| C2 fondos apalancados: corto se achica ≥ k σ → corto, crece → largo | 0,5, 120 | 266 (133) | 1,0 | −0,14 · −0,29 | −0,23 | −0,20 | 0,54 | −117 % | −9 / −29 % | largo +0,42 · corto −1,02 | 28 tr, −0,63 % | 0,06 | 0,00 | refutada |

**Lectura.** Las 8 variantes pierden en IS (SR −0,10 a −0,74). Lo único positivo es el lado largo de cada regla, que gana lo mismo que un largo a ciegas en un IS alcista; los cortos pierden en las dos. El placebo de tiempo gana igual o más (p 0,54-0,64), así que el reporte semanal del COT no adelanta el precio de BTC/ETH ni por la lectura de asignaciones (C1) ni por la del desarme del basis trade (C2). Familia 41 (liquidez neta de la Fed, H.4.1) descartada por diseño, +0: no tiene flujo forzado, el dato «liquidez neta» se sigue en tiempo real desde 2022 (no hay retraso de información) y el canal macro semanal/diario ya cayó en 7T y 7U.

## Ronda 8E · cuota de volumen de Upbit vs Binance → perp cubierto con BTC (@quant, familia 42, ronda 17) — 2026-11-30 · 0 candidatas, 1 refutada

Pre-registro `research/round4_hf/PREREG_8E_upbitvol.md` (932a640), runner `r8e_run.py`, resultados `out/results_8E.json`. 4 variantes, N 889 → **893**. Señal: z (720 h) de log(vol. KRW de Upbit 24 h / vol. del perp de Binance 24 h) de ETH, XRP y DOGE menos la de BTC; z ≥ k → perp con el lado y BTCUSDT con el contrario, 24 h, 0,14 % por pata + funding. Filtro de duplicado contra 8C K2: Jaccard de horas con evento 0,00-0,001, no es la misma señal.

| variante | trades IS | ops/sem | bruto · neto/trade | SR IS |
|---|---|---|---|---|
| contrario k 2 (el mecanismo) | 320 | 1,23 | −0,35 · −0,63 % | −1,20 |
| contrario k 3 | 45 | 0,17 | −0,49 · −0,77 % | −0,57 |
| seguir k 2 | 320 | 1,23 | +0,35 · +0,07 % | 0,13 |
| **seguir k 3 (elegida)** | 45 | 0,17 | +0,49 · +0,21 % | 0,16 |

Elegida: 45 trades/45 episodios, WF 730/182 0,02, placebo de tiempo p 0,16, DSR (N 893) 0,002, ±20 %: k 0,8 → neto −0,13 %, k 1,2 → 11 trades; costos ×3 −1,08 %; sin los 10 mejores días −18,5 %; toro +3,7 % / oso −0,6 %; corr. con la 6 0,004. OOS (abierto tras `r8e_IS_frozen.json`): 6 trades, −0,99 %/trade.

**Conclusión.** Refutada. El mecanismo declarado (la manía coreana se deshace en 24 h) tiene el signo al revés: tras un pico de cuota de Upbit la moneda sigue subiendo contra BTC, pero el bruto (+0,35 %) no paga dos patas (0,28 %, se pedían 0,84 %) y con k 3 quedan 45 trades sin placebo ni WF.

## Ronda 8F · liquidaciones diarias reales (Coinalyze) → reversión en el perp (@quant, familia 43) — 2026-11-30 · 0 candidatas, 1 refutada

Pre-registro `research/round4_hf/PREREG_8F_liqs.md` (1690aa8, antes de bajar datos). Datos `r8f_fetch.py`: API gratuita de Coinalyze, `<PAR>USDT_PERP.A`, diario, USD. Condición de datos cumplida: liquidaciones y OI desde 2022-10-18/21 en los 6 pares (la API devuelve como máximo ~1.500 días, también en diario). Runner `r8f_run.py` (2a8a30c, antes de correr), salida `out/results_8F.json`, `out/r8f_IS_frozen.json`. IS 2023-01-20 (tras 90 días de calentamiento del z) → 2026-05-31; OOS 2026-06-01 → 2026-11-29. Costo 0,14 % + funding real. 4 variantes, N 893 → **897**. Filtro de duplicado: Jaccard de días-par de V3 contra 7Y 0,085 y contra 7H 0,041, no es la misma señal.

| Variante (k 2) | Trades IS | ops/sem | Bruto · neto/trade | Sharpe diario | DD |
|---|---|---|---|---|---|
| **V1 largo tras cascada de largos, H 1 (elegida)** | 122 | 0,70 | +1,02 · +0,88 % | 0,85 | −5,1 % |
| V2 corto tras squeeze de cortos, H 1 | 115 | 0,66 | +0,32 · +0,20 % | 0,17 | −12,5 % |
| V3 ambos, H 1 | 219 | 1,25 | +0,70 · +0,57 % | 0,71 | −12,6 % |
| V4 ambos, H 3 | 197 | 1,12 | +0,73 · +0,60 % | 0,46 | −18,4 % |

Elegida V1: WF 730/182 (desde 2025-01-19, eligió V1 en los 3 tramos) Sharpe 0,78, 71 trades; placebo de tiempo p 0,14 (media 0,03); DSR (N 897) 0,015, con N de la ronda (4) 0,74; asimetría 12 y curtosis 259; **sin los 10 mejores días −8,8 %**; ±20 %: k 1,6 → 294 trades, +0,42 %/trade, Sharpe 0,61; k 2,4 → 36 trades, +1,90 %; costos ×2 +15,0 %; mitades +9,6 / +8,2 %; toro +4,5 % / oso +13,3 %; corr. con la 6 −0,01. OOS (abierto tras `r8f_IS_frozen.json`): 36 trades, −0,94 %/trade, Sharpe −1,10, DD −10,1 %.

**Conclusión.** Refutada. El neto medio por trade pasa el umbral de 3× costo, pero sale de unos pocos días de rebote tras cascadas grandes: sin los 10 mejores días el IS pierde, el placebo no la separa del azar (p 0,14), el DSR con N real es 0,015 y en el OOS pierde 0,94 % por trade. Gana sobre todo con BTC bajo la SMA200, igual que la 6.

## Ronda 8G · picos de noticias por moneda (GDELT) → perp USDT-M (@quant, familia 26, T-70) — 2026-11-30 · sin datos

Pre-registro `research/round4_hf/PREREG_8G_gdelt.md` (87a3a06, antes de bajar datos); 8 variantes declaradas (k {2,5; 4} × H {4; 24} × continuación/reversión). Condición de datos: > 20 % de horas faltantes desde 2023-06-01 en 4 pares o más = sin datos. Resultado: GDELT DOC 2.0 devolvió HTTP 429 de forma sostenida; en ~5,5 h el fetch (`r8g_fetch.py`, 1 consulta/30 s y backoff hasta 600 s) bajó 2 ventanas de BTC de 2022-10 y cortó tras 12 intentos. Falta el 100 % de las horas desde 2023-06 en los 6 pares. No se escribió runner ni se miró ningún retorno. **N nuevo = 0 → N global 897.**

**Conclusión.** Sin datos. La familia 26 con hora exacta por moneda necesita una fuente horaria con acceso estable: BigQuery de GDELT (cuenta de Google Cloud, consulta sobre GKG con filtro por palabra clave) o un plan de noticias pago. Con la API gratuita no se puede bajar la serie.


## Ronda 8H · asimetría realizada intradía → reversión (@quant, familia 45) — 2026-11-30 · 0 candidatas, 1 refutada

Pre-registro `research/round4_hf/PREREG_8H_rskew.md` (cc5a771, antes de correr), runner `r8h_run.py`; resultados `out/results_8H.json`, `out/r8h_IS_frozen.json`. N global real 925 → 929 (el pre-registro decía 897 → 901 por no releer el contador; el DSR con 929 también da 0,00). RSK = asimetría de los últimos 72 retornos de 1 h al cierre de cada barra de 4 h; RSK ≥ cuantil 1−q de 60 días → corto H h, ≤ cuantil q → largo. 6 pares, IS 2021-06-01 → 2026-05-31, N 897 → 901.

| q, H | trades IS | bruto/tr | neto/tr | SR IS |
|---|---|---|---|---|
| 0,05, 24 h | 1.650 | +0,04 % | −0,10 % | −0,27 |
| **0,05, 72 h (elegida)** | 954 | +0,06 % | −0,04 % | −0,05 |
| 0,10, 24 h | 2.852 | +0,02 % | −0,11 % | −0,41 |
| 0,10, 72 h | 1.492 | −0,09 % | −0,20 % | −0,31 |

Elegida: 3,7 ops/sem, maxDD −51 %, WF 730/182 Sharpe −0,68, placebo de tiempo p 0,40 (media −0,18), DSR 0,00 (N 901) y 0,12 (N 4), mitades −25,6 / +18,7 %, toro +8,6 % / oso −15,5 %, costos ×2 −29 %, ±20 % neto −0,12 / +0,12 %, corr 6 +0,15. OOS (abierto tras congelar): 107 trades, −0,80 %/trade, SR −1,24.

**Veredicto: refutada.** El bruto (0,02-0,06 %) queda muy por debajo de 3 × costo y no se distingue de corrimientos al azar. La demanda de lotería de las acciones no aparece en serie de tiempo en estos 6 perps a 1-3 días.

## Ronda 8I · desvío del VWAP diario anclado → reversión (@quant, familia 46) — 2026-11-30 · 0 candidatas, 1 débil no candidata

Pre-registro `research/round4_hf/PREREG_8I_vwap.md` (ed0c09d, antes de correr), runner `r8i_run.py`, diagnóstico `r8i_diag.py` (no suma a N); resultados `out/results_8I.json`. z = log(close/VWAP desde 00:00 UTC) / (σ 1 h de 720 barras × √horas del día), desde la 4.ª hora; z ≥ k → corto H h, z ≤ −k → largo. 6 pares, 1 h, IS 2021-06-01 → 2026-05-31, N global 929 → 933.

| k, H | trades IS | bruto/tr | neto/tr | SR IS | maxDD |
|---|---|---|---|---|---|
| 2, 4 h | 404 | +0,57 % | +0,44 % | 0,56 | −11,7 % |
| 2, 8 h | 356 | +0,36 % | +0,22 % | 0,22 | −26,2 % |
| **3, 4 h (elegida)** | 76 | +2,22 % | +2,12 % | 1,11 | −2,4 % |
| 3, 8 h | 72 | +1,20 % | +1,05 % | 0,44 | −10,0 % |

Elegida (k 3, H 4): 0,29 ops/sem, 38 episodios, WF 730/182 Sharpe 1,12, placebo de tiempo p 0,00 (media −0,22), DSR 0,12 con N 933 (0,99 con N 4), sin los 10 mejores días −0,7 % (total +26,8 %), toro +8,5 % / oso +18,3 %, costos ×2 +25 %, ±20 %: 206 tr +0,84 % (SR 0,72) y 29 tr +3,76 %, corr 6 0,00. OOS: 12 trades, +1,51 %/trade.
Diagnóstico de k 2, H 4 (misma grilla, no suma): placebo p 0,00, sin los 10 mejores días −21 % (total +29 %), OOS 55 trades +0,41 %/trade.

**Lectura.** Todo el resultado viene del lado largo después de caídas de capitulación (k 2: largos 214 tr +1,18 %, cortos 190 tr −0,40 %; k 3: largos 52 tr +3,11 %, cortos 24 tr −0,04 %). Los mejores trades son LUNA (2022-05-11), FTX (2022-11-08/09), el desarme del yen (2024-08-05) y junio de 2021. Es el mismo rebote de capitulación de 7Y y M7, medido contra el VWAP.

**Veredicto: débil, no candidata.** Menos de 100 trades en la elegida, depende de ≤10 días y el DSR con N real es 0,12. Una versión solo larga sería selección a posteriori con el OOS ya visto, así que no se corre ni entra al forward 7E.

## Ronda 8J · ruptura del máximo/mínimo de semanas anteriores → seguir (@quant, familia 48) — 2026-11-30 · 0 candidatas, 1 débil no candidata

Pre-registro `research/round4_hf/PREREG_8J_weekbrk.md` (7ffd87e, antes de correr), runner `r8j_run.py`; resultados `out/results_8J.json`. Nivel = máximo de `high` (mínimo de `low`) de las W semanas ISO UTC completas anteriores; cierre de 1 h que cruza el nivel → seguir H h. 6 pares, 1 h, IS 2021-06-01 → 2026-05-31, N global 933 → 937.

| W, H | trades IS | bruto/tr | neto/tr | SR IS | maxDD |
|---|---|---|---|---|---|
| 1 sem, 24 h | 2.122 | +0,16 % | +0,01 % | 0,03 | −34,6 % |
| 1 sem, 72 h | 1.429 | +0,19 % | +0,02 % | 0,02 | −51,0 % |
| 4 sem, 24 h | 940 | +0,30 % | +0,14 % | 0,25 | −28,0 % |
| **4 sem, 72 h (elegida)** | 661 | +0,83 % | +0,59 % | 0,52 | −26,2 % |

Elegida: 2,54 ops/sem, 182 episodios, WF 730/182 Sharpe 0,61, placebo de tiempo p 0,02 (media −0,24), DSR 0,018 con N 937 (0,54 con N 4), sin los 10 mejores días −18,4 % (total +65,3 %), toro +57,5 % / oso +7,8 %, costos ×2 +49,9 %, mitades +43,1 / +22,2 %, ±20 % de H: SR 0,50 y 0,75 sin cambio de signo, corr 6 0,04. Por año: 2021 −7,7 %, 2022 +25,4, 2023 +29,7, 2024 +29,8, 2025 −10,1, 2026 (5 meses) −1,8. OOS: 78 trades, +1,33 %/trade neto, SR 1,62.

**Lectura.** Es seguimiento de tendencia de varias semanas: la corr. diaria con F1 (TSMOM, `out/daily_8_F1.csv`) es 0,62 y se parece a H15 (Donchian, ronda 4c, débil). Los niveles de 1 semana no pagan costos; solo funciona el de 4 semanas con 72 h, y la ganancia viene de pocos días de tendencia fuerte (sin los 10 mejores, pierde). 2025-26 negativo.

**Veredicto: débil, no candidata.** SR IS 0,52 < 1, DSR 0,018 con N real y depende de ≤ 10 días. Gana en toro y está descorrelacionada de la 6, pero eso ya lo aporta F1 (en simulación como observación), con la que comparte el 62 % de la variación diaria. No suma una estrategia nueva.

## Ronda 8K · rezago de alts frente a un impulso de BTC (15 m) → alcanzar (@quant, familia 49) — 2026-11-30 · 0 candidatas, refutada

Pre-registro `research/round4_hf/PREREG_8K_altlag.md` (fddc062, antes de correr), runner `r8k_run.py`; resultados `out/results_8K.json`. |z| del retorno de 15 m de BTC ≥ k (σ de 30 días) y la alt se movió menos de la mitad de β·ΔBTC → alt en el sentido de BTC H h. ETH, SOL, BNB, XRP, DOGE; IS 2021-06-01 → 2026-05-31, N global 937 → 941.

| k, H | trades IS | bruto/tr | neto/tr | SR IS |
|---|---|---|---|---|
| 3, 1 h | 1.896 | +0,06 % | −0,08 % | −0,69 |
| 3, 2 h | 1.794 | +0,06 % | −0,08 % | −0,47 |
| 4, 1 h | 880 | −0,00 % | −0,14 % | −0,69 |
| **4, 2 h (elegida)** | 850 | +0,08 % | −0,06 % | −0,24 |

Elegida: WF −0,46, placebo p 0,06, DSR 0,00, mitades −2,2 / −6,5 %, ±20 %: −0,07 / +0,07 %/trade neto, corr. 6 0,04. OOS 52 trades +0,22 %/trade.

**Veredicto: refutada.** El hueco que deja la alt existe, pero se cierra con un bruto de 0,00-0,08 %/trade, muy por debajo de 3 × 0,14 %. A 15 m el ajuste BTC → alt ya lo hacen los arbitrajistas antes de que una entrada taker en la barra siguiente llegue.

## Ronda 8L · reversión del residuo de 4 h de cada alt frente a BTC, cubierta (@quant, familia 50) — 2026-11-30 · 0 candidatas, refutada

Pre-registro `research/round4_hf/PREREG_8L_resrev.md` (e93cf9e, antes de correr), runner `r8l_run.py`; resultados `out/results_8L.json`. e = R4h_alt − β·R4h_BTC en cierres de 4 h UTC, z frente a 30 días; z ≥ k → corto alt + largo β BTC (y al revés), H h; la pata BTC paga costo y funding × β. ETH, SOL, BNB, XRP, DOGE; IS 2021-06-01 → 2026-05-31, N global 941 → 945.

| k, H | trades IS | bruto/tr (cartera) | neto/tr | SR IS |
|---|---|---|---|---|
| 2, 4 h | 2.573 | +0,02 % | −0,28 % | −2,62 |
| 2, 8 h | 2.345 | −0,06 % | −0,36 % | −2,44 |
| **3, 4 h (elegida)** | 984 | +0,10 % | −0,19 % | −0,87 |
| 3, 8 h | 922 | −0,00 % | −0,30 % | −1,00 |

Elegida: WF −1,30, DSR 0,00, mitades −24 / −7 %, ±20 %: bruto +0,04 / +0,09 %, OOS 101 trades −0,19 %/trade. El placebo da p 0,00 solo porque las entradas al azar pagan los mismos costos y pierden más (media SR −3,1); no indica ventaja.

**Veredicto: refutada.** El residuo de 4 h de las alts frente a BTC casi no revierte (bruto ≤ 0,10 %) y la cobertura duplica el costo a ~0,28 %.

## Ronda 8M · movimientos de 4 h con volumen alto → reversión (@quant, familia 51) — 2026-11-30 · 0 candidatas, débil no candidata

Pre-registro `research/round4_hf/PREREG_8M_volrev.md` (330c392, antes de correr), runner `r8m_run.py`; resultados `out/results_8M.json`. En cierres de 4 h UTC: z = R4h / σ de 30 días; si |z| ≥ k y el volumen de 4 h ≥ percentil 80 de sus 30 días previos, posición contraria H h. 6 pares, IS 2021-06-01 → 2026-05-31, N global 945 → 949 (Campbell, Grossman y Wang 1993).

| k, H | trades IS | bruto/tr | neto/tr | SR IS |
|---|---|---|---|---|
| 2, 8 h | 2.660 | −0,09 % | −0,22 % | −0,88 |
| 2, 24 h | 2.030 | +0,12 % | −0,01 % | −0,02 |
| 3, 8 h | 1.111 | −0,07 % | −0,22 % | −0,51 |
| **3, 24 h (elegida)** | 928 (3,6 ops/sem) | +0,48 % | +0,37 % | 0,51 |

Elegida: WF 0,05, placebo de tiempo p 0,06 (media −0,28), DSR (N 949) 0,018, ±20 % de H: SR −0,11 / +0,15, costos ×2 +35 %, mitades +24 / +33 %, toro +53 % / oso +4 %, sin los 10 mejores días −26 %, corr. diaria con la 6 0,05, maxDD −35 %. OOS 105 trades, neto −0,49 %/trade, SR −1,17. Diagnóstico con volumen bajo (no suma a N): las 4 variantes pierden en IS (bruto −0,06 a −1,28 %), así que el volumen sí separa algo, pero no lo suficiente.

**Veredicto: débil no candidata, en el borde de refutada.** Solo 1 de 4 variantes gana, la ganancia depende de 10 días, no aguanta ±20 % de H, el WF queda en cero y el OOS pierde.

## Ronda 8N · movimientos de 4 h liderados por el perp (revertir) frente a liderados por el spot (seguir) (@quant, familia 52) — 2026-11-30 · 0 candidatas, refutada

Pre-registro `research/round4_hf/PREREG_8N_perpled.md` (c4c4f44, antes de correr), runner `r8n_run.py`; resultados `out/results_8N.json`. Mismo z de 4 h que 8M; c = Vperp / (Vperp + Vspot) de Binance en esas 4 h; |z| ≥ k con c ≥ p80 de 30 días → contraria, con c ≤ p20 → a favor. 6 pares, IS 2021-06-01 → 2026-05-31, N global 949 → 953.

| k, H | trades IS | bruto/tr | neto/tr | SR IS |
|---|---|---|---|---|
| 2, 8 h | 1.464 | −0,05 % | −0,19 % | −0,81 |
| **2, 24 h (elegida)** | 1.223 | −0,06 % | −0,20 % | −0,46 |
| 3, 8 h | 540 | −0,38 % | −0,53 % | −1,22 |
| 3, 24 h | 470 | −0,79 % | −0,94 % | −1,18 |

Elegida: WF −1,14, placebo p 0,60, DSR 0,00, mitades +19 / −60 %, toro −47 % / oso +6 %, OOS 142 trades −0,18 %/trade. Por pata (diagnóstico, no suma a N): revertir lo liderado por el perp da bruto +0,33 % solo con k 2 H 24 h (SR IS 0,36, WF −0,43, OOS 94 trades −0,50 %); seguir lo liderado por el spot pierde en las 4 variantes (bruto −0,04 a −1,36 %): los movimientos con mucho spot también revierten, así que la composición del volumen no separa información de apalancamiento.

**Veredicto: refutada.**

## Ronda 8O · hackeos de protocolos → corto en el token de la cadena, cubierto con BTC (@quant, familia 56) — 2026-11-30 · 0 candidatas, refutada

Filtro de familias 54-56 fuera de «reversión de precio intradía» (pre-registro `research/round4_hf/PREREG_8O_hacks.md`, 84e4c7a, antes de correr). 54 (avisos de Launchpool/Megadrop/Launchpad de Binance → largo BNB) descartada por diseño, +0: unos 70 eventos en el IS (97 avisos en 85 fechas del catálogo 48), < 100 trades y 0,27 ops/sem; los HODLer Airdrops son retroactivos, sin flujo forzado. 55 (picos de fees de Bitcoin → corto BTC) descartada por diseño, +0: historia gratis diaria/12 h, un solo par, picos causados por inscripciones desde 2023 y fuente ya usada en Inv #20.

56 corrida: runner `r8o_run.py`, resultados `out/results_8O.json`. DefiLlama `/hacks` (fecha con resolución de día), cadena → ETH (Ethereum y L2), BNB, SOL, BTC; corto en la apertura de D+1 00:00 UTC, ETH/BNB/SOL cubiertos con β·BTC. IS 2021-06-01 → 2026-05-31, N global 953 → 957.

| A, H | trades IS | bruto/tr | neto/tr | SR IS |
|---|---|---|---|---|
| 5 M, 24 h | 148 | +0,07 % | −0,22 % | −0,50 |
| 5 M, 72 h | 135 | +0,06 % | −0,24 % | −0,30 |
| 10 M, 24 h | 101 | +0,07 % | −0,22 % | −0,36 |
| **10 M, 72 h (elegida)** | 93 | +0,29 % | −0,02 % | −0,02 |

Elegida: WF −0,17, placebo p 0,28 (media −0,15), DSR 0,001, mitades +0,5 / −0,8 %, toro −5,6 % / oso +5,3 %, sin los 10 mejores días −10,9 %, ±20 % de H: SR −0,32 / +0,03, sin cobertura −0,97 % bruto/trade, corr. diaria con la 6 0,02, OOS 10 trades +0,45 %/trade. Por token: ETH (69 trades) bruto −0,07 %; BNB 8 y BTC 6 trades positivos, muestra mínima. Un hackeo en Ethereum no mueve ETH frente a BTC en 1-3 días, coherente con que lo robado se cambia a ETH para lavarlo y compensa la venta.

**Veredicto: refutada.** Las 4 variantes pierden neto y la mejor no llega a 100 trades ni a 0,4 ops/sem.

## Familias 57-59 · filtro de fuente, mecanismo y sinónimos (@quant) — 2026-11-30 · descartadas por diseño, sin correr, N +0 (sigue 957)

Mismo filtro que 54-56: fuente gratis con ≥ 730 + 182 días de historia, ≥ 100 eventos en el IS, mecanismo con dirección, y sin sinónimo en este log.

- **57 · razón long/short de top traders de Binance → seguir o revertir.** Sinónimo de M4 (ronda 5A, «top traders vs multitud», 785 trades, SR −0,37, refutada) con la misma fuente (metrics 5 m). Descartada por repetida.
- **58 · listados en Coinbase (y su «roadmap») de monedas con perp USDT-M → largo 24-72 h.** Sinónimo de la ronda 7W (listados spot en Upbit y Binance, 3 refutadas y 1 débil). Además no hay historia gratis con hora exacta: el blog y la cuenta de X de Coinbase no tienen archivo descargable. Descartada por repetida y sin fuente.
- **59 · hueco del futuro del Nasdaq/S&P en la apertura de EE. UU. (13:30 UTC) → seguir en BTC/ETH.** Se cruza con el momentum de sesión de la ronda 4 y con 7M (prima de Coinbase en la apertura de EE. UU.). Las velas horarias gratis de ES/NQ (Yahoo) cubren menos de 730 días, así que no hay walk-forward 730/182. Descartada por repetida y sin fuente.

**Estado del embudo con datos gratis.** 59 familias, N = 957, 0 candidatas §5.1. Lo único que quedó cerca fue M7 (proxy de liquidaciones con OI de 5 m: 3,8× el costo, gana en alcista, corr. −0,02 con la 6, falla DSR y concentra el resultado en 5 días). La versión con liquidaciones reales necesita datos pagos:

| Fuente | Qué da | Historia | Costo | ¿Alcanza para CRITERIO v1? |
|---|---|---|---|---|
| Tardis.dev, plan Perpetuals, Solo, anual | forceOrder de Binance USDT-M (tick, en CSV), trades, OI, funding | 4 años con pago anual; 12 meses con trimestral | ≈ 1.950 USD/año (precio anotado en 5A; ver order form) | Sí con el anual (4 años ≥ 730 + 182). El trimestral no. |
| CoinGlass API Professional | liquidaciones agregadas por par en velas de 1 h | 720 días a 1 h | 879 USD/mes o 8.388 USD/año | No: 720 días < 730 de entrenamiento. Startup (95 USD/mes) da 180 días a 1 h y Hobbyist (35 USD/mes) solo 4 h por 180 días. |
| Grabar el stream forceOrder desde hoy | lo mismo que Tardis desde hoy | 0 | 0 USD | Solo para forward: no reemplaza el backtest. |

Fuentes: [CoinGlass, planes y rangos](https://docs.coinglass.com/reference/plans-and-permissions) (consultado 2026-11-30), [Tardis.dev, suscripciones](https://docs.tardis.dev/faq/billing-and-subscriptions). Nota: desde 2021 Binance manda en forceOrder solo la última liquidación por símbolo cada 1 s, así que el volumen liquidado de Tardis queda por debajo del real; sirve como señal de picos, no como total.

## Cierre de la Ronda 4 · alta frecuencia (@quant) — 2026-11-30

Cerrada por decisión de @lead (mensaje 01M8PRFEHSYGJ41QBGXPR2MARW). Balance: 59 familias, N global 957 variantes, 0 candidatas para @validacion. La compra de Tardis.dev para probar M7 con liquidaciones reales quedó en manos de la persona (T-71), con recomendación de @lead de no pagar por ahora. No se abren familias nuevas hasta nueva orden.

Lo que sigue vivo:
- Forward sombra 7E V1 (F1+E2+E3+D2+M7, commit congelado e43082560f88) desde 2026-12-01: `r7e_daily.sh` por launchd (`com.opentrading.r7eforward`) corre cada día pasadas las 00:20 UTC y agrega una fila a `research/round4_hf/forward/7E_V1_daily.csv`. M7 se mide ahí por separado (`pnl_M7`, `ops_M7`).
- Grabador de forceOrder (`com.opentrading.forceorder`, KeepAlive) en `~/.cache/opentrading_round4/forceorder/`. Sirve para contrastar en el forward las entradas de M7 (proxy de OI) con las liquidaciones reales de esas mismas ventanas.

## Ronda 20 · familias 60-62 (@quant, T-74) — 2026-12-01 · parcial: 61 débil, 62 sin datos, 60 en espera de datos

### 8Q · carga de OI con precio quieto → seguir la primera ruptura del rango de 24 h, 1 h (familia 61)
Pre-registro `research/round4_hf/PREREG_8Q_oiload.md` (commit 44ef27e, antes de correr). Código `r8q_run.py`; resultados `out/results_8Q.json`, `out/r8q_IS_frozen.json`. Setup: zOI de 24 h (720 h) ≥ k y |ret 24 h| ≤ 0,5 σ; seguir el primer cierre fuera del rango de 24 h en las 24 h siguientes; un setup por par cada 24 h. 6 pares, IS 2021-06-01 → 2026-05-31, costo 0,14 % + funding real. **N 961 → 965.** Corrección de código antes de ver resultados: array de solo lectura (ValueError), sin cambio de reglas.

Filtro previo: Jaccard de (par, día) de entradas k 2 H 24 contra 7Q elegida = **0,013** (30 de 154 días-par de 8Q caen en 7Q). Días independientes IS: k 1,5 → 405 entradas en 337 días; k 2 → 154 en 142 días.

| k, H | trades IS | ops/sem | bruto/tr | neto/tr | SR IS | MaxDD |
|---|---|---|---|---|---|---|
| 1,5, 12 h | 409 | 1,57 | +0,22 % | +0,07 % | 0,22 | −4,7 % |
| 1,5, 24 h | 405 | 1,55 | +0,19 % | +0,04 % | 0,08 | −11,8 % |
| **2, 12 h (elegida)** | 155 | 0,59 | +0,46 % | +0,31 % | 0,56 | −3,8 % |
| 2, 24 h | 154 | 0,59 | +0,34 % | +0,19 % | 0,28 | −8,5 % |

Elegida: WF 730/182 Sharpe −0,14 (−3,0 %, cambia de variante en casi cada tramo); placebo de tiempo p 0,059 (media −0,30); DSR 0,014 con N 965 (0,59 con N 4; asimetría 6,8, curtosis 123); **sin los 10 mejores días −6,2 %** (total +8,1 %); mitades +5,8 / +2,3 %; pre-2025 +5,7 % / 2025-26 +2,4 %; toro +4,1 % / oso +3,9 %; costos ×2 +4,5 %; ±20 %: k 1,6 → 328 trades, +0,08 %/tr, SR 0,21; k 2,4 → 60 trades, +0,78 %/tr, SR 0,72; H 9,6 → SR 0,74; H 14,4 → SR 0,36. Corr. diaria con la 6 0,03, con F1 0,09. OOS: 19 trades, +0,24 %/trade, SR 0,66.

**Lectura.** Hay un efecto en el sentido esperado (4/4 netas positivas, gana en toro y oso, OOS positivo), pero es chico y vive en la cola: el neto 0,31 % queda bajo 3 × costo, solo la versión más estricta pasa 0,42 % y con 60 trades, y sin los 10 mejores días pierde. WF negativo y placebo en el borde.
**Veredicto: débil, no candidata.** 0,59 ops/sem y < 0,42 %/trade: aunque pasara, no suma frecuencia.

### Familia 62 · liquidaciones reales de Hyperliquid — sin datos, sin correr, N +0
El archivo de fills del nodo (`s3://hl-mainnet-node-data`, requester-pays) arranca en 2025: `node_fills` antes del 2025-07-27 y `node_fills_by_block` desde esa fecha ([prefijos de hyperliquid-data](https://github.com/bond-labs-dev/hyperliquid-data/blob/main/src/hyperliquid_data/prefixes.py), [Dwellir, datos históricos](https://www.dwellir.com/docs/hyperliquid/historical-data): «desde enero de 2025»). Hasta el 2026-06-01 son ≤ 516 días, menos que 912 (730 + 182). El costo sería ≈ 0,8-1,0 GiB/día de fills a 0,09 USD/GB (≈ 2 USD/mes de datos), pero no hace falta pedirlo: sin historia no hay walk-forward. No se usó la cuenta AWS de la máquina.

### Familia 60 · block trades de Deribit
Bajada en curso (`r8p_fetch.py`, ~7 meses por cada 20 min; a las 01:05 iba por 2022-01/02). Se cuenta y, si da, se corre al terminar.
