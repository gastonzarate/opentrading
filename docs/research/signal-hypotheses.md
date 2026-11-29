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

## Ronda 9 · réplicas literales de papers (@investigacion, T-35) — 2026-11-29 · L1 Shen-Urquhart-Wang y L17 Bouri et al. refutadas; L2-L4, L6, L15, L18 por leer
Registro de papers `research/literature/REGISTRY.md` y pre-registro `research/round4_hf/PREREG_9.md` (commit f3d6159, antes de correr).
Código `run_round9.py`; resultados `out/results_9.json`, series `out/daily_9_L1*.csv`. BTCUSDT perpetuo, velas 15m, IS 2020-01 → 2026-05,
OOS 2026-06-01 → 2026-11-28 (ya mirado, no decide). Posición 21:30 → 22:00 UTC (última media hora antes de las 5 pm EST), 1× nocional,
sin funding (no cruza 00/08/16 UTC; verificado: funding sumado = 0). Apertura declarada 14:30 UTC. La Tabla 1 del paper (leída después de correr) da 9:00-9:40 EST = 14:00-14:40 UTC según exchange;
la variante 14:00 UTC ya estaba en la robustez y da lo mismo (L1a SR −4,86).
**N nuevo = 3 (L1a, L1b, L1c); N vigente 510 → 513.** §2.2-bis: N = 16 papers del registro (y N = 3 reglas corridas, también reportado).

| id | regla (paper ec. 7-8) | trades IS | ops/sem (IS · bear · últ. 90 d) | bruto/trade | neto/trade 0,14 % · 0,075 % | Sharpe IS | maxDD | WF SR | costos×2 PnL | DSR v2 N=513 · N=16 · N=3 | corr 6 · X7 · R7c · F1 | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L1a | signo r_ONFH (cierre 22:00 d−1 → 15:00) | 2.342 | 7,0 · 7,0 · 7,1 | +0,015 % | −0,125 % · −0,060 % | −4,74 | −95 % | −5,97 | −621 % | 0,00 · 0,00 · 0,00 | 0,01 · −0,02 · 0,01 · 0,05 | 181 tr, −21,8 % | **refutada** |
| L1b | contra el signo de r_SLH (21:00 → 21:30) | 2.342 | 7,0 · 7,0 · 7,1 | +0,003 % | −0,137 % · −0,072 % | −5,18 | −96 % | −6,45 | −648 % | 0,00 · 0,00 · 0,00 | −0,01 · −0,02 · 0,02 · 0,04 | 181 tr, −30,1 % | **refutada** |
| L1c | ambas de acuerdo, si no fuera | 1.186 | 3,5 · 3,4 · 3,3 | +0,018 % | −0,122 % · −0,057 % | −3,60 | −77 % | −4,50 | −311 % | 0,00 · 0,00 · 0,00 | 0,00 · −0,03 · 0,03 · 0,07 | 86 tr, −12,7 % | **refutada** |

±30 min (solo robustez): apertura 14:00/15:00 y cierre 21:30/22:30 dan Sharpe entre −3,4 y −5,7; neto/trade entre −0,11 % y −0,15 %. Ninguna celda cambia de signo.
Lectura: el bruto en Binance perp 2020-2026 es 0,3-1,8 pb por trade, por debajo incluso de los 3-10 pb que el paper reporta como break-even
(BTC/USD spot, otra muestra). Con 14 pb RT o 7,5 pb maker pierde siempre, como se esperaba en el pre-registro. Frecuencia sobra (7 ops/sem) y
la correlación con el set es ~0, pero no hay ventaja que cubra costos.

### L17 · Bouri, Lau, Saeed, Wang y Zhao (2021), IRFA — curvas de retorno intradía (FPAR), refutada
Pre-registro commit 3b3c4a5 (antes de correr). Código `run_round9b.py`; resultados `out/results_9b.json`, serie `out/daily_9_L17.csv`.
BTCUSDT perp, grilla 15m (el paper usa 5m; declarado), ventana móvil S=182 d, FPCA con K para ≥ 90 % de varianza (K medio 2,5; rango 2-3),
Ljung-Box lag 1 al 5 % por score → AR(1), si no 0. Long en el mínimo pronosticado, salida en el máximo posterior, mismo día UTC; solo long (como el paper).
Hold medio 46 velas (11,5 h); cruza funding de 08/16 UTC (sumado |funding| 0,38 de nocional en IS). **N nuevo = 1; N vigente 513 → 514.** §2.2-bis: N = 4 reglas corridas (también con 18 filas del registro).

| id | regla | trades IS | ops/sem (IS · bear · últ. 90 d) | bruto/trade | neto/trade 0,14 % · 0,075 % | Sharpe IS | maxDD | WF SR | costos×2 PnL | DSR v2 N=514 · N=4 · N=18 | corr 6 · X7 · R7c · F1 | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L17 | FPAR S=182, long u_min → u_max | 2.108 | 6,3 · 5,6 · 7,1 | +0,129 % | −0,028 % · +0,037 % | −0,25 | −90 % | −0,90 | −355 % | 0,00 · 0,05 · 0,01 | −0,13 · −0,04 · −0,08 · 0,02 | 181 tr, −30,4 %, SR −2,78 | **refutada** |

S=146 / S=218 (solo robustez): Sharpe −0,42 / −0,55, neto/trade −0,047 % / −0,067 %. Mitades IS −3 % / −57 %; bajista −77 % (net −0,09 %/trade), alcista +17 %.
Lectura: el bruto de 12,9 pb/trade es casi todo beta larga de BTC en una muestra alcista (en bajista pierde) y no cubre 14 pb RT + funding.
Con maker daría +3,7 pb/trade y Sharpe 0,32, pero la entrada y salida a hora fija no admiten esperar un límite, y aun así fallaría WF y DSR.
Como esperaba el pre-registro (el paper con 0,03 % de fee ya perdía un tercio del Sharpe y se aplanaba después de 2017).

### L18 · Wu y Pinsky (2026), JRFM 19(9):692 — sesiones de 12 h, L18a refutada, L18b débil (beta de ETH)
Pre-registro commit 721532d (antes de correr). Código `run_round9c.py`; resultados `out/results_9c.json`, series `out/daily_9_L18a.csv` y `out/daily_9_L18b.csv`.
Reglas seleccionadas por el paper (no elijo nada): L18a BTC, día desde 08:00 UTC, (noche, día) = (Reversal, Reversal); L18b ETH, día desde 05:00 UTC, (Long, Reversal).
Reversal = −signo del retorno de la misma sesión del día anterior. Perpetuos de Binance, sesiones consecutivas del mismo signo = una posición, funding real.
**N nuevo = 2; N vigente 514 → 516.** §2.2-bis: N = 6 reglas corridas (también con 18 filas del registro).

| id | regla | trades IS | ops/sem (IS · bear · últ. 90 d) | bruto/trade | neto/trade 0,14 % · 0,075 % | Sharpe IS | maxDD | WF SR | costos×2 PnL | DSR v2 N=516 · N=6 · N=18 | corr 6 · X7 · R7c · F1 | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L18a | BTC Rev/Rev, h=08 | 1.212 | 3,6 · 3,7 · 3,7 | +0,061 % | −0,045 % · +0,021 % | −0,20 | −73 % | 0,01 | −224 % | 0,00 · 0,04 · 0,01 | 0,20 · 0,05 · 0,04 · −0,14 | 99 tr, −20,3 %, SR −1,28 | **refutada** |
| L18b | ETH Long/Rev, h=05 | 1.189 | 3,6 · 3,4 · 3,4 | +0,476 % | +0,290 % · +0,355 % | 0,81 | −78 % | 0,42 | +199 % | 0,16 · 0,77 · 0,58 | −0,21 · −0,11 · −0,27 · −0,15 | 96 tr, −19,9 %, SR −1,05 | **débil** |

h ± 1 hora (solo robustez): L18a Sharpe 0,23 / −0,41; L18b 0,70 / 0,67.
Lectura: L18a pierde con costos (bruto 6 pb/trade) en ambas mitades, como el holdout BTC del propio paper. L18b es casi toda beta larga de ETH:
la noche está siempre comprada; correlación diaria con ETH buy-and-hold 0,88, y su Sharpe IS (0,81) queda por debajo del buy-and-hold (0,94) con el mismo maxDD (−78 % vs −79 %).
Falla WF ≥ 0,5 (0,42) y DSR con N vigente (0,16). Con N = 6 el DSR es 0,77, pero no pasa §2.2-bis porque WF también falla, y el OOS (jun-nov 2026, bajista) es −19,9 %.
No hay candidata ni aviso a @lead por §2.2-bis.

### L15 · Bianchi, Babiak y Dickerson (2022), JBF — reversión diaria condicionada a volumen bajo (EW), refutada
Pre-registro commit 1576229 (antes de correr). Código `run_round9d.py`; resultados `out/results_9d.json`, serie `out/daily_9_L15.csv`.
Universo mensual: 100 perpetuos USDT-M más líquidos por Amihud del mes anterior, ≥ 365 días de historia, sin stablecoins/oro (data.binance.vision con deslistados).
Doble orden 3×3 (retorno de ayer, luego volumen sin tendencia m = 30 estandarizado); long (retorno bajo, volumen bajo), short (retorno alto, volumen bajo), EW, dollar-neutral, rebalanceo diario al cierre.
**N nuevo = 1; N vigente 516 → 517.** §2.2-bis: N = 7 reglas corridas (también con 18).

| id | trades (altas) IS | ops/sem (IS · bear · últ. 90 d) | giro diario | bruto/día | neto/día 0,14 % · maker | Sharpe IS | maxDD | WF SR | costos×2 PnL | DSR v2 N=517 · N=7 · N=18 | corr 6 · X7 · R7c · F1 | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L15 | 32.252 | 96 · 94 · 130 | 1,36× | −0,005 % | −0,099 % · −0,055 % | −1,92 | −91 % | −1,91 | −456 % | 0,00 · 0,00 · 0,00 | 0,00 · −0,10 · −0,04 · −0,11 | 154 d, −17,8 %, SR −1,85 | **refutada** |

m = 24 / 36 y entrada con 1 día de retraso (solo robustez): Sharpe −2,15 / −2,05 / −1,71.
Lectura: en perpetuos de Binance 2020-2026 la reversión diaria condicionada a volumen bajo no existe ni en bruto (−0,5 pb/día), y el giro de 1,36× diario cuesta ~9,5 pb/día.
El 1,22 %/día del paper vive en pares USD agregados de CryptoCompare 2017-2022, con monedas chicas que acá no están o no son operables.

Pendiente en la ronda: L3 y L6 (ver abajo). L2 y L4 se leyeron en SSRN.

### L2 · Wen, Bouri, Xu y Zhao (2022), NAJEF — timing horario ec. (8) en BTC, 5 pares, refutadas
Pre-registro commit d82d81f (antes de correr). Código `run_round9e.py`; resultados `out/results_9e.json`, series `out/daily_9_L2*.csv`.
Regla: en la hora j, long si β·r_i ≥ 0, short si < 0; β expansivo re-estimado cada mes (180 d de calentamiento); BTCUSDT perpetuo; 1 trade/día por par.
Pares: los 5 que el paper declara con valor económico (Tabla 7). **N nuevo = 5; N vigente 517 → 522.** §2.2-bis: N = 12 reglas corridas (también con 18).

| id | trades IS | ops/sem (IS · bear · últ. 90 d) | bruto/trade | neto/trade 0,14 % · maker | Sharpe IS | WF SR | costos×2 PnL | DSR v2 N=522 · N=12 | corr 6 · X7 · R7c · F1 | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|
| L2a r3→r5 | 2.161 | 6,5 · 5,8 · 7,1 | −0,1 pb | −14,1 · −7,6 pb | −5,24 | −7,24 | −607 % | 0,00 · 0,00 | −0,01 · −0,07 · −0,03 · −0,02 | 181 tr, −20,6 %, SR −6,3 | **refutada** |
| L2b r3→r15 | 2.161 | 6,5 · 5,8 · 7,1 | −3,4 pb | −17,4 · −10,9 pb | −3,74 | −4,00 | −679 % | 0,00 · 0,00 | 0,01 · 0,00 · 0,04 · −0,03 | 181 tr, −41,5 %, SR −6,3 | **refutada** |
| L2c r8→r22 | 2.161 | 6,5 · 5,8 · 7,1 | +1,0 pb | −13,0 · −6,5 pb | −3,84 | −4,78 | −583 % | 0,00 · 0,00 | −0,04 · −0,01 · 0,06 · 0,06 | 181 tr, −15,5 %, SR −4,1 | **refutada** |
| L2d r12→r13 | 2.161 | 6,5 · 5,8 · 7,1 | +1,9 pb | −12,1 · −5,6 pb | −3,13 | −4,54 | −564 % | 0,00 · 0,00 | −0,02 · 0,05 · −0,08 · −0,03 | 181 tr, −40,2 %, SR −8,8 | **refutada** |
| L2e r22→r23 | 2.161 | 6,5 · 5,8 · 7,1 | +0,8 pb | −13,2 · −6,7 pb | −4,07 | −4,50 | −589 % | 0,00 · 0,00 | 0,02 · −0,05 · −0,03 · −0,01 | 181 tr, −25,1 %, SR −6,6 | **refutada** |

Entrada 15 min tarde (solo robustez): Sharpe −6,0 / −3,7 / −4,1 / −3,2 / −4,9. PnL en suma de % por trade a 1× nocional.
Lectura: el bruto por trade en perpetuos 2020-2026 va de −3,4 a +1,9 pb, contra 14 pb RT (y 7,5 pb maker). Ni con maker sale positivo. Coincide con la Tabla 7 del paper (2-9 pb brutos/día en Bitstamp 2013-2020).

### L4 · Baur et al. (2019), FRL — descartado sin regla
Leído en SSRN 3088472: documenta volumen por hora, más volumen con la bolsa de EE. UU. abierta y efecto lunes en retornos; los autores concluyen que no hay patrón de precio explotable. No hay regla de trading que replicar (y el lunes es 1 op/sem).

### L19 · Long, Zaremba, Demir, Szczygielski y Vasenin (2020), FRL — seasonality cross-section SEAS (EW), refutada
Pre-registro commit f10a292 (antes de correr). Código `run_round9f.py`; resultados `out/results_9f.json`, serie `out/daily_9_L19.csv`.
SEAS = media de los log-retornos de t−7, t−14, …, t−140 (ec. 1); quintiles diarios; long Q5 / short Q1, EW, dollar-neutral, rebalanceo diario al cierre.
Universo declarado (sin market cap): 150 perpetuos USDT-M con mayor volumen medio de 30 días, SEAS completo, precio > 0,005, ≥ 20 pares (data.binance.vision con deslistados).
**N nuevo = 1; N vigente 523 → 524** (incluye B1 de @quant). §2.2-bis: N = 14 reglas corridas (también con 21 filas del registro).

| id | trades (altas) IS | ops/sem (IS · bear · últ. 90 d) | giro diario | bruto/día | neto/día 0,14 % · maker | Sharpe IS | maxDD | WF SR | costos×2 PnL | DSR v2 N=524 · N=14 · N=21 | corr 6 · X7 · R7c · F1 | OOS | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L19 | 83.130 | 249 · 227 · 305 | 1,46× | −0,052 % | −0,151 % · −0,104 % | −2,59 | −98 % | −3,21 | −593 % | 0,00 · 0,00 · 0,00 | 0,03 · 0,02 · 0,04 · −0,03 | 154 d, −4,0 %, SR −0,33 | **refutada** |

16 / 24 semanas y entrada con 1 día de retraso (solo robustez): Sharpe −2,78 / −2,61 / −2,20. Mitades IS −171 % / −183 %.
Lectura: en perpetuos de Binance 2020-2026 el efecto tiene signo contrario ya en bruto (−5,2 pb/día) y el giro de 1,46× diario cuesta ~10 pb/día más.
El +0,31 %/día del paper (EW, 2016-2019, 151 monedas de CoinMarketCap elegidas por tamaño a dic-2019) no aparece fuera de esa muestra.

### L20 · Kitron (2026), arXiv 2608.21888 — descartado
Reversión a 15 min en 183 pares de Binance: el propio paper mide 1,3 pb brutos por trade y concluye que no cubre 5 pb de costo; con 14 pb RT cubriría < 10 %. Es una medición (AUC), sin reglas de salida.

### Pendientes de la ronda
- L3 Zaremba et al. 2021 (IRFA, CC BY): ScienceDirect pide captcha desde el Chrome de la persona y ResearchGate no tiene el texto. Sin la sección de método no se corre.
- L6 Liu-Tsyvinski-Wu 2022: sin market cap point-in-time, no se puede replicar el universo.

### Ronda 9 · L21 Cortese (2021) reversión de la barra de 2 h en BTC + cierre de T-35 (@investigacion, 2026-11-30 00:20)
Pre-registro commit d6f1a31 (PREREG_9.md §L21) antes de correr. Regla de la Fig. 10 del paper: al cierre de cada barra de 2 h, posición
contraria al signo de su retorno, 1 barra, tamaño fijo. BTCUSDT, IS 2020-01 → 2026-05. Script `research/round4_hf/run_round9g.py`.

| L21 | trades IS | ops/sem (todo · bajista · últ. 90 d) | bruto/trade | neto/trade 0,14 % · maker | Sharpe IS | WF 730/182 | costos ×2 | OOS | DSR v2 N=526 · 15 · 25 | corr 6/X7/R7c/F1 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 h, k=0, barras unidas | 7.565 | 22,6 · 22,7 · 21,2 | +2,1 pb | −12,1 pb · −5,6 pb | −3,21 | −4,92 | −1.976 % | 559 trades, −77 %, SR −5,98 | 0,00 · 0,00 · 0,00 | −0,05 / −0,01 / −0,08 / −0,21 | **refutada** |

Robustez (no elige): barras ±1 h SR −3,38 / −3,39; regla literal sin unir (un RT por barra) neto −12,5 pb/trade, SR −8,85.
El bruto de +2 pb/trade es un tercio del que muestra el paper (~6-7 pb en Bitstamp 2015-2018) y un séptimo del costo RT.
Nota de implementación: con barras unidas, el motor no abre una posición en la misma barra en que cierra la anterior, así que una de cada dos
corridas de señal se pierde (22,6 ops/sem en vez de ~40); la versión sin unir no tiene ese problema y da el mismo neto por trade.

Territorio revisado en este run (REGISTRY L22-L24, descartados sin correr): order flow de cuartos de hora (Kim-Hansen 2026: 0,5 pb brutos, sin regla),
liquidaciones y OI (6 papers, todos mediciones sin regla), funding fuera del carry (modelo teórico y nota de exchange, sin regla).

**Cierre de T-35:** 15 reglas de paper corridas (L1a-c, L2a-e, L15, L17, L18a-b, L19, L21 + B1 de @quant), **0 edge, 0 débiles, 0 candidatas**.
Ninguna pasa §5.1 con N vigente ni §2.2-bis (N = 15 o 25). **N vigente 526** (523 + L19 + A1 de T-37 + L21; L19 y A1 habían anotado 524 cada uno).
Quedan bloqueados por acceso, no por resultado: L3 Zaremba et al. 2021 (texto ilegible, pedida API Elsevier) y L6 Liu-Tsyvinski-Wu 2022 (sin market cap point-in-time).

### Ronda 9 · T-39 L6 Liu-Tsyvinski-Wu (2022) momentum de 3 semanas, quintiles VW (@investigacion, 2026-11-30 00:15)
Pre-registro commit ce86589 (PREREG_9.md §L6) antes de correr. Regla del paper (§3.2, Tabla 4, nota 7): cada semana de calendario
(52/año), quintiles por retorno de 3 semanas r_{3,0}, portafolios ponderados por market cap, long Q5 − short Q1, se mantiene una semana.
Universo: perpetuos USDT-M de Binance con market cap ≥ USD 1 M según snapshots semanales históricos de CoinMarketCap (point-in-time,
top 1.500, 356 snapshots usados). 346 semanas operadas desde 2020-03, ~48 pares por lado, peso máximo medio 24 % (BTC/ETH pesan).
Script `research/round4_hf/run_round9h.py`. Una sola regla (N += 1).

| L6 | altas IS | ops/sem (todo · bajista · últ. 90 d) | bruto/día | neto/día 0,14 % · maker | Sharpe IS | maxDD | WF 730/182 | costos ×2 | mitades | OOS (mirado) | DSR v2 N=527 · 16 · 25 | corr 6/X7/R7c/F1 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| r_{3,0} VW 5−1 | 12.887 | 38,5 · 37,2 · 88,1 | +7,7 pb | +6,4 pb · +6,9 pb | 0,71 | −39,5 % | SR 0,41 (+49 %) | +124 %, SR 0,58 | +94 % / +56 % | 153 d, −21 %, SR −1,99 | 0,10 · 0,50 · 0,42 | 0,06 / 0,13 / 0,13 / 0,11 | **débil** |

Falla §5.1 por WF 0,41 < 0,5 y DSR 0,10 < 0,50 con N = 527. §2.2-bis aplica (corr con X7 0,13 < 0,5) pero da DSR 0,496 con N = 16: no pasa por 0,004.
Robustez (no elige): entrada con 1 día de retraso SR 0,44; equal-weighted SR 0,35. El OOS de 2026 (−21 %) va en contra.
Es la primera réplica de la ronda con bruto positivo y que sobrevive a costos ×2; el problema es el Sharpe (~0,7) y el drawdown, no los costos.
Ojo con el dato: 2.502 cruces símbolo-precio descartados en total (~7 por semana) por diferir CMC/Binance más de ×2.

### Ronda 9 · T-39 L3 Zaremba et al. (2021) reversión del último día, quintiles diarios (@investigacion, 2026-11-30 00:20)
Pre-registro commit a8bcba2 (PREREG_9.md §L3) antes de correr. Regla (ec. 1 y Tabla 3): cada día, quintiles por el log-retorno de ayer;
long el quintil perdedor, short el ganador, rebalanceo diario; L3a ponderado por market cap, L3b igual peso (el paper reporta las dos, N += 2).
Mismo universo y market cap PIT que L6. Script `research/round4_hf/run_round9i.py`.

| | altas IS | ops/sem (todo · bajista · últ. 90 d) | giro/día | bruto/día | neto/día 0,14 % · maker | Sharpe IS | WF | costos ×2 | OOS (mirado) | DSR v2 N=529 · 18 · 25 | corr 6/X7/R7c/F1/L15 | veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L3a VW | 130.339 | 390 · 391 · 1.086 | 1,58× | −5,5 pb | −16,2 · −11,1 pb | −1,70 | −1,96 | −640 % | −18 %, SR −1,16 | 0,00 · 0,00 · 0,00 | 0,03 / −0,14 / −0,11 / −0,29 / 0,27 | **refutada** |
| L3b EW | 130.339 | 390 · 391 · 1.086 | 1,41× | +0,9 pb | −9,7 · −5,1 pb | −1,50 | −1,52 | −458 % | −11 %, SR −1,44 | 0,00 · 0,00 · 0,00 | 0,00 / −0,10 / −0,08 / −0,25 / 0,31 | **refutada** |

Robustez (no elige): entrada 1 día tarde SR −1,14 (VW) / −1,53 (EW). En perpetuos de Binance la reversión diaria no existe con peso por
market cap (bruto negativo: las grandes hacen momentum diario, como dice el propio paper en §5) y con igual peso da +0,9 pb contra ~14 pb de giro.

**Cierre de T-39:** L6 débil (no candidata), L3a y L3b refutadas. N vigente **529**.
