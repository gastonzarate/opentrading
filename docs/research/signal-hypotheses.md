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

## 4j. Ronda 3 — 100 hacks nuevos (ideación, 2026-10-27)

Equipo de 5 sesiones Kiro (K1-K4 ideación por familia, K5 revisión/convergencia),
coordinado por el TL. Brief, fichas y convergencia en `docs/research/round3/`:
`BRIEF.md`, `k1-derivados.md`, `k2-timing-metadata.md`,
`k3-calendario-crossasset.md`, `k4-defi-lag.md` y `convergence.md`.
Misma línea roja que §4g: solo datos públicos.

| Familia | Fichas | Archivo |
|---|---|---|
| K1 Derivados / posicionamiento | 25 | `round3/k1-derivados.md` |
| K2 Timing / metadata pública | 25 | `round3/k2-timing-metadata.md` |
| K3 Calendario y cross-asset | 25 | `round3/k3-calendario-crossasset.md` |
| K4 Mecanismos DeFi con lag | 25 | `round3/k4-defi-lag.md` |

**Convergencia (K5):** 0 violaciones de línea roja; 7 descartes por redundancia
dura con lo ya refutado (K3-11, K3-03, K3-24, K1-20, K1-03, K2-10, K2-09);
5 fichas fusionadas en otras → **88 ideas distintas**. De ellas, 6 son
research-only (sub-minuto) y ~21 no tienen historia pública gratis.

**Top-10 para backtest (score K5 re-calibrado):**

| # | id | Hipótesis | K5 | Datos |
|---|---|---|---|---|
| 1 | K3-07 | CFTC COT Leveraged-Funds Net Position | 3.8 | CFTC TFF (gratis) |
| 2 | K1-01 | Pendiente de la curva de funding (perp vs trimestral) | 3.7 | Binance/Bybit (gratis) |
| 3 | K1-02 | Dispersión de funding entre venues | 3.6 | multi-venue (gratis) |
| 4 | K4-01 | Proximidad a cascada de liquidaciones en lending (HF) | 3.6 | Aave subgraph |
| 5 | K1-21 | Residual idiosincrático de beta-funding vs BTC | 3.5 | funding (gratis) |
| 6 | K3-12 | FOMC Pre-Announcement Drift | 3.5 | calendario FOMC + klines |
| 7 | K4-08 | Overhang de la cola de redención de LST | 3.5 | Lido RPC/subgraph |
| 8 | K1-11 | Flujo de OI por tipo de margen (coin-M vs USDT) | 3.4 | Bybit/Binance OI |
| 9 | K3-15 | Fed Net-Liquidity Weekly Delta | 3.4 | FRED (gratis) |
| 10 | K1-15 | Concentración (HHI) del OI por wallet en Hyperliquid | 3.3 | Hyperliquid API |

**Estado:** solo ideación — ninguna está backtesteada. Decisión (2026-10-27):
**las 100 se prueban end-to-end** (no solo el top-10) con un harness común y la
batería completa (IC no-solapado + permutación + OOS + control por vol + P&L neto
de costos). Las que no tengan historia pública se buscan en fuentes alternativas o
vendors; si aun así no hay datos, quedan DATA-GATED con la evidencia del intento.
Los veredictos están en §4k.

## 4k. Ronda 3 — veredictos end-to-end de las 100 (2026-10-28)

Las 100 fichas de §4j se backtestearon con el harness común de
`research/round3/harness` y la batería del protocolo
(`docs/research/round3/BACKTEST-PROTOCOL.md`). El equipo fueron 5 testers, H
(harness) y R (revisor). R re-corrió de forma independiente cada ✅/🟡 y una
muestra del 10 % de las ❌. La re-corrida final usa el corte fijo
`OT_DATA_END=2026-10-28T00:00Z` y es reproducible bit a bit. La tabla completa,
con métrica, p, Sharpe y revisión de cada ficha, está en
**`research/round3/SUMMARY.md`**, y el registro de auditoría en
`research/round3/review/REVIEW-LOG.md`.

| ✅ EDGE | 🟡 DÉBIL-REAL | ❌ REFUTADA | 🔬 RESEARCH-ONLY | ⛔ DATA-GATED | ⏳ PENDIENTE |
|---|---|---|---|---|---|
| 0 | 7 | 85 | 2 | 3 | 3 |

**Conclusión:** ninguna ficha llega a ✅. La ronda deja features, no
estrategias nuevas.

- **K1-07**, la pendiente de la term-structure de IV (7d/30d), es la señal más
  fuerte: IC 0.32 a 3D, sobrevive al control HAR + DVOL en las 3 fases y OOS.
  Predice magnitud, no dirección, así que sirve como **feature de vol para el
  sizing** de #6.
- **K4-17** (régimen de base fee de L1, Sharpe 0.60) sirve como filtro de
  régimen. **K2-25** y **K3-24** sirven como features de timing alrededor del
  settlement de funding.
- **K3-13** (fade post CPI/NFP) es reversión genérica de las 08:30 ET, no un
  efecto del dato.
- **Familia "token recién listado/deslistado cae"** (K2-08, K2-01, K2-11, K2-02
  y la réplica de T3): la dirección es robusta, pero la ejecución se come el
  efecto. Pesan el funding en contra del short (−3.8 %/trade en K2-08), los
  squeezes de cola (peor trade −98.7 % a 1x) y que el 77 % de los tokens no
  tiene perp el día 0.
- **Lecciones de método:** suerte de la fase 0 (`phase_ok`), look-ahead en los
  loaders (GMX +1 h, crt.sh antedatado), placebo contemporáneo y no el mismo
  token maduro, control HAR para señales de magnitud y fallas silenciosas de
  los loaders. Las 13 lecciones están en `SUMMARY.md` §7.

**Pendientes (⏳):**
- **K2-11** (debut del perp, ✅ provisional de T5). Falta el P&L sobre el perp
  con funding y slippage, y la re-corrida independiente de R con los 5
  criterios del TL. Si falla el placebo emparejado, el OOS o el P&L, queda 🟡.
- **K1-08 y K3-01**: cuota de Tardis agotada (HTTP 429). Van en un segundo pase
  en un PR aparte, junto con las re-pruebas de K1-04/K1-05.

**Recursos:** BigQuery 240.18 GB de 1 TB, sin compras de datos. Los secretos
van solo por variable de entorno.

## 4t. Familia Investigación 13 · Listados spot USD en Coinbase de monedas con perp USDT-M → perp 1 h (seguir / revertir) — 2026-11-30

Pre-registro: `research/inv13_coinbase/PREREG_INV13_coinbase.md` (commit 235b6c1), escrito tras contar sólo fechas
(`research/inv9_releases/count_coinbase.py`, 144 episodios IS, 3 OOS). Hora del evento: primera vela de 1 h de <BASE>-USD
en Coinbase Exchange (t0); entrada a la apertura de t0 + 1 h en el perp de Binance, salida a H horas. 0,14 % RT por pata +
funding real. 4 variantes (dirección × H 4/24 h), N 877 → 881, DSR con N 881. Placebo local: 200 réplicas con horas al azar
del mismo token en ±45 días, fuera de ±72 h. Corte por fecha pedido por @lead: tiene que ganar antes de 2025 y en 2025-2026.
140 episodios con datos (LOOM y otros 3 sin velas). Resultados: `research/inv13_coinbase/results_INV13.json`.

| Variante | Trades IS | Bruto | Neto | Mediana neta | Placebo p (media) | Sin top-10 | ×2 costos | Cubierta β·BTC | Pre-2025 / 2025-26 | OOS (n 3) | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Seguir H 4 (mejor SR) | 140 | +0,26 % | +0,15 % | −0,18 % | 0,14 (−0,17 %) | −0,96 % | +0,01 % | +0,03 % | +0,38 % / −0,08 % | −1,88 % | 🟡 débil |
| Seguir H 24 | 140 | +0,35 % | +0,45 % | −1,69 % | 0,22 (−0,17 %) | −3,28 % | +0,31 % | −0,01 % | +1,85 % / −0,95 % | −5,67 % | ❌ refutada |
| Revertir H 4 | 140 | −0,26 % | −0,43 % | −0,10 % | 0,825 | −1,20 % | −0,57 % | −0,66 % | −0,66 % / −0,20 % | +1,60 % | ❌ refutada |
| Revertir H 24 | 140 | −0,35 % | −0,73 % | +1,41 % | 0,81 | −2,72 % | −0,87 % | −0,62 % | −2,13 % / +0,67 % | +5,39 % | ❌ refutada |

- Ninguna llega al filtro de bruto ≥ 0,4 %/trade. El «seguir» positivo depende de pocos saltos grandes (mediana negativa,
  sin los 10 mejores −1 a −3 %) y sólo del tramo anterior a 2025; en 2025-2026 (71 episodios, mayoría memecoins) pierde.
  Cubierto con β·BTC queda en 0. DSR 0,05 (N 881).
- Frecuencia: 140 episodios en 6,4 años ≈ 0,4/semana; aunque pasara, no movería el objetivo de 5 ops/semana.
- 0 candidatas. Familia 13 cerrada. Familia 14 (rebalanceos de índices) descartada por diseño (estimación < 100 episodios).

## 4s. Familia Inv #9 (familia Investigación 10) · Releases de nodo en GitHub → largo en el perp cubierto con β·BTC (mayores y menores) — 2026-11-30

Pre-registro: `research/inv9_releases/PREREG_INV9_releases.md` (commit e4c1326), escrito tras contar sólo fechas y clases
(`fetch_releases.py`, `out_count.json`: 1.072 días con release mayor y 1.950 con menor en IS, perp vivo). Datos: GitHub
Releases (`published_at`, sin drafts ni prereleases) de los 47 repos de Inv #8; cierres diarios y funding de los perps.
Regla: entrada al cierre del día UTC de la release, largo 1 en el perp y corto β·BTC (β 90 d, [0, 3]), salida a H días, sin
solapamiento por token. «Mayor» = versión x.y.0; «menor» = parche. 0,14 % RT por pata + funding real de las dos patas. 4
variantes (N 873 → 877), DSR con N 877. Resultados: `research/inv9_releases/out/results_INV9.json`.

| Variante | Trades IS | Bruto/trade | Neto/trade | SR IS | Placebo p (media placebo) | Sin top-10 | ×2 costos | Mitades IS (suma diaria) | ops/sem | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| Mayor H 10 (elegida por SR IS) | 878 | +0,06 % | −0,20 % | 0,10 | 0,265 (−0,50 %) | −1,04 % | −0,51 % | +78 % / −32 % | 2,7 | ❌ refutada |
| Mayor H 3 | 1.021 | +0,10 % | −0,19 % | −0,31 | 0,26 (−0,34 %) | −0,58 % | −0,50 % | +14 % / −122 % | 3,1 | ❌ refutada |
| Menor H 3 | 1.735 | +0,21 % | −0,08 % | −0,38 | 0,105 (−0,31 %) | −0,36 % | −0,39 % | −75 % / −90 % | 5,2 | ❌ refutada |
| Menor H 10 | 1.350 | −0,33 % | −0,57 % | −0,25 | 0,665 (−0,41 %) | −1,18 % | −0,88 % | +27 % / −126 % | 4,1 | ❌ refutada |

- Las 4 pierden neto en IS y ninguna llega al filtro de bruto ≥ 0,4 %/trade. WF 730/182 −1,17 (−266 % sumado); DSR 0,0001.
- El placebo (mismos tokens, días al azar) pierde −0,3 a −0,5 %/trade: un alt largo cubierto con β·BTC pierde en general en
  2020-2026. Las releases quedan algo por encima de esa base (p 0,10-0,27), pero sin significancia y con neto negativo.
- OOS sellado (sólo mayor H 10): 79 trades, neto +1,19 %/trade (bruto +1,38 %). Con IS negativo, WF negativo y la 2.ª mitad
  del IS en −32 % no cambia el veredicto; se anota como dato.
- 0 candidatas. Familia 10 cerrada. Cola de Investigación vacía: propuestas 12-14 en busqueda-continua.md (12 descartada por
  diseño: 81 cambios de intervalo de funding en IS; sigue la 13, listados en Coinbase).

## 4r. Familia Inv #8 · Actividad de desarrollo en GitHub (aterrizajes y autores en la rama por default) → sección cruzada semanal larga/corta (D1-D2) — 2026-11-30

Pre-registro: `research/inv8_github/PREREG_INV8_github.md` (commit e1e01bd, con los 48 repos fijados en `repos.json` antes de
bajar actividad ni precios; ICX salió en el runner a51c778 porque su repo no existe, quedan 47). Datos: API pública de GitHub
(commits first-parent de la rama por default, retraso de seguridad de 7 días), cierres diarios y funding de los perps USDT-M.
Unidad: rebalanceo semanal (H 1) o cada 4 semanas (H 4), tercio de mayor aceleración largo y tercio de menor corto, neutral en
dólares; 25,5 tokens elegibles de media en IS desde 2020-02. 0,14 % RT por pata sobre el giro + funding real. IS hasta
2026-05-31; OOS 2026-06-01 → 2026-10-31 mirado una vez con la variante de mejor Sharpe IS (D2 H 1). 4 variantes (N 863 → 867),
DSR con N 867. Resultados: `research/inv8_github/out/results_INV8.json`.

| | Elegida (mejor IS) | IS (rebalanceos, neto/reb., SR, PnL, maxDD) | WF 730/182 | OOS (reb., neto/reb., SR) | ×2 costos | ±20 % ventana 21/31 sem (SR) | Sin top-10 | Mitades IS (PnL) | Placebo p | DSR v2 | ops/sem | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D2 autores únicos | H 1 sem | 330, −0,002 % (bruto +0,036 %), −0,005, −0,6 %, −40 % | −0,73, −41 % | 22, +0,04 %, +0,16 | −11,0 % | −0,32 / +0,11 | −88,7 % | +12,3 % / −12,9 % | 0,245 | 0,028 | 1,0 reb. | ❌ refutada |
| D2 H 4 | — | 83, −0,38 %, −0,30, −31,5 %, −45 % | | | −37,5 % | −0,11 / −0,19 | −96,4 % | +1,4 % / −33,0 % | 0,715 | 0,004 | 0,25 | ❌ refutada |
| D1 aterrizajes H 1 | — | 330, −0,18 %, −0,53, −59,2 %, −56 % | | | −69,1 % | −0,74 / −0,47 | −131 % | −48,2 % / −11,0 % | 0,695 | 0,002 | 1,0 | ❌ refutada |
| D1 H 4 | — | 83, −0,55 %, −0,45, −45,7 %, −53 % | | | −51,5 % | −0,72 / −0,36 | −110 % | −24,8 % / −20,9 % | 0,785 | 0,001 | 0,25 | ❌ refutada |

- Ninguna variante gana en IS. La mejor (D2 H 1) tiene bruto +0,036 % por rebalanceo, un décimo del filtro T-53 (≥ 0,4 %),
  y el placebo de permutar la señal entre tokens la iguala (p 0,245). Sin las 10 mejores semanas pierde −89 %.
- D1 (aterrizajes) da el signo contrario al esperado de forma estable en las dos mitades: los repos que aceleran merges
  rinden peor. No se invierte la señal: sería una variante nueva sin mecanismo pre-registrado y con el placebo en p 0,70.
- WF 730/182 −0,73 (−41 %); beta frente a BTC ≈ 0 (la cartera es neutral, el resultado no es mercado).
- El runner calculó el OOS de las 4 variantes en el JSON; la decisión usa solo el de D2 H 1 (+0,04 %/reb., SR 0,16), que
  no cambia el veredicto.
- 0 candidatas. Familia 8 cerrada.
- Familias 9 (hackeos, DefiLlama: 79 episodios con perp en IS) y 11 (Launchpool/Megadrop: 72 programas en IS; los
  HODLer Airdrops son retroactivos) descartadas por diseño sin correr: < 100 episodios, N +0. Sigue la 10.

---

## 4q. Familia Inv #7 · Propuestas de gobernanza aprobadas en Snapshot (fee switch, recompras, quema, emisión) → largo en el perp (G1-G2) — 2026-11-30

Pre-registro: `research/inv7_governance/PREREG_INV7_governance.md` (commit 4ef3b4b, escrito antes de bajar precios).
Datos: API GraphQL pública de Snapshot (13.637 propuestas cerradas de 56 espacios fijos), klines 1 h y funding de
data.binance.vision. Filtro fijado con conteos, sin retornos: título con palabra de flujo de caja u oferta, sin palabra de
rutina (weekly/monthly/gauge/epoch), ≥ 100 votos, opción ganadora «sí». 101 episodios (token, día de cierre), 90 con perp en
t0; 86 en IS desde 2020-09, de los que 59 tienen klines en la hora de entrada. Entrada en la primera barra 1 h tras el cierre
de la votación. 0,14 % RT por pata + funding real. IS hasta 2026-05-31, OOS desde 2026-06-01. 4 variantes (N 859 → 863),
DSR con N 863. Resultados: `research/inv7_governance/out/results_INV7.json`.

| | Elegida (mejor IS) | IS (trades, neto/trade, SR, PnL, maxDD) | WF 730/182 | OOS (trades, neto/trade, SR) | ×2 costos | ±20 % H (SR) | Sin top-10 | Mitades IS (SR) | Placebo p | DSR v2 | ops/sem | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G1 largo sin cubrir | H 168 h | 59, −0,18 %, −0,04, −18,1 %, −55 % | −0,68, −37 % | 4, −1,65 %, −1,44 | SR −0,07 | −0,33 / +0,13 | −4,55 %/trade | +0,69 / −0,99 | 0,50 | 0,004 | 0,20 | ❌ refutada |
| G1 H 72 h | — | 59, −0,69 %, −0,32, −21,3 % | | | | | | | | | | ❌ |
| G2 cubierto β·BTC | H 72 / 168 h | 59, −0,95 % / −1,05 %, SR −0,96 / −0,54 | | | | | | | | | | ❌ refutada |

- Las 4 variantes pierden en IS; la mejor tiene bruto −0,04 %/trade y el placebo de tiempo da lo mismo (p 0,50).
- La primera mitad gana (2021: +23 %/trade, pocas monedas en la burbuja DeFi) y la segunda pierde; WF −0,68.
- Cubrir con BTC empeora: el efecto que hay es beta de mercado, no del token.
- Frecuencia 0,2 ops/semana, y menos desde 2025 (13 propuestas en alcance en 2025, 9 en 2026). Aunque ganara, no sirve para
  la meta de 5 ops/semana.
- Tally quedó fuera (pide key); en los tokens con perp las votaciones on-chain llegan después de un temperature check de
  Snapshot que ya está en la muestra.
- 0 candidatas.

---

## 4p. Familia Inv #6 · Recortes del ratio de colateral Cross Margin / Portfolio Margin de Binance → corto en el perp (C1-C2) — 2026-11-30

Pre-registro: `research/inv6_margin/PREREG_INV6_collateral.md` (commit cc33f79, escrito antes de bajar precios). Datos: CMS de
anuncios de Binance (catálogo 49, 4.531 artículos; 195 con «collateral» en el título, cuerpos bajados con `fetch_bodies.py`),
klines 1 h y funding USDT-M de data.binance.vision. Cobertura del parseo: 93 avisos de Cross/Portfolio Margin desde 2022
(los 11 de 2020-21 de Cross Collateral de futuros no cuentan): 70 con recorte, 15 que solo suben ratios, 8 sin parsear
(6 de Cross Margin en formato «Asset No.» 2025-07 → 2026-01, 2 con tabla mixta de ratio y apalancamiento) = 91 % parseado.
El primer aviso con tabla legible es de 2024-05-31, así que el IS es de 2 años (WF 365/91, no 730/182). 69 avisos con perp,
54 en IS. Costo 0,14 % RT por pata + funding real. IS hasta 2026-05-31, OOS desde 2026-06-01. 8 variantes (N 843 → 851 al
pre-registrar); DSR con el N vigente al correr, 863. Resultados: `research/inv6_margin/out/results_INV6.json`.

| | Elegida (mejor IS) | IS (avisos, neto/aviso, SR, PnL, maxDD) | WF 365/91 | OOS (avisos, neto/aviso, SR, PnL) | ×2 costos | ±20 % H (SR) | Sin top-10 | Mitades IS (SR) | Placebo p | DSR v2 | ops/sem | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 corto sin cubrir | t0 publicación, H 24 h | 54, +1,33 %, 1,21, +40,3 %, −5,3 % | 1,49, +29,6 % | 15, −2,92 %, −0,76, −28,2 % (maxDD −40 %) | SR 1,09 | 1,15 / 0,98 | −0,48 %/aviso | 0,84 / 1,49 | 0,045 | 0,004 | 0,52 | 🟡 débil, no candidata |
| C1 resto | pub 72 h; hora efectiva 24/72 h | SR 0,61; −0,10; −0,33 | | | | | | | | | | |
| C2 corto cubierto β·BTC | pub 72 h (mejor) | 54, +0,14 %, 0,30, +3,4 % | | | | | | | | | | ❌ refutada |

- C1 pub 24 h pasa el placebo de tiempo (p 0,045) y el WF corto, pero con 54 avisos en IS no llega a los 100 que pide
  CRITERIO §2, sin los 10 mejores avisos pierde (−0,48 %/aviso) y el DSR con N 863 es 0,004.
- Cubierto contra BTC (C2) el efecto casi desaparece (+0,06 a +0,14 %/aviso en publicación, negativo en hora efectiva): lo que
  gana C1 es sobre todo caída de mercado en los días de aviso, no venta forzada del token.
- Medido desde la hora efectiva del recorte, las 4 variantes pierden: si hay flujo forzado, se adelanta a la publicación.
- OOS 15 avisos: gana 13 de 15 pero pierde −2,9 %/aviso por uno o dos squeezes grandes (maxDD −40 %); un corto sin tope en
  tokens chicos tiene esa cola.
- La mitad «tasas de interés de margen» de la familia quedó sin datos (0 avisos en el CMS), +0 al N.
- 0 candidatas.

## Investigación familias 15-17 (T-65, 2026-11-30): deslistados spot, bajas de margen, flujos de ETF

N sin cambio: 0 variantes corridas (N vigente 893 tras la ronda 8E de @quant, releído en contador-intentos.md y n-vigente-dsr.md antes de escribir).

| Familia | Fuente del conteo | Episodios IS | Veredicto |
|---|---|---|---|
| 15 Deslistado spot de Binance con perp vivo (flujo forzado anuncio → fecha) | CMS Binance catálogo 161 (447 avisos desde 2022-02), cruzado con perps vivos de allperps_daily.pkl | 59 tokens en 25 días de anuncio (OOS 14) | descartada por diseño (< 100) |
| 16 Bajas de token prestable / pares de margen (recompra forzada de préstamos) | 148 avisos de margen del catálogo 161 con cuerpo | token prestable ≤ 101 token-días en 39 días; pares aislados 331 token-días en 46 días, flujo chico | descartada por diseño (< 100 independientes) |
| 17 Flujos netos diarios de ETF spot de BTC (Farside) → BTC/ETH 1-3 d | farside_btc.csv de la ronda 9b-alt (739 días, 2024-01-11 → 2026-11-27), `research/inv9_releases/count_etf17.py`; σ60 = desvío de los 60 días previos, episodios a > 5 días entre sí | \|flujo/σ60\| ≥ 1,5: 85 días, 45 episodios (2024: 16, 2025: 20, 2026: 9); ≥ 2: 52 días, 30 episodios | descartada por diseño (< 100); además repite A3 de la ronda 9b-alt (refutada) |

- Corrección a «no probado antes» de la familia 17: F1 de la ronda 9b quedó DATA-GATED, pero el mismo dato sí se corrió en A3 (ronda 9b-alt, T-37, PR #40: umbral ±US$100 M, 24 h, 267 trades, neto ≈ 0 al operar todos los días, OOS −8,7 %, refutada) y en S4 (6D). La versión normalizada por σ60 es el mismo mecanismo con otro umbral, y aun así no llega a 100 episodios. Los deslistados de perps quedan en la familia 27 de @quant.
- Las tres familias (15-17) cerradas sin correr: ninguna llega a 100 episodios independientes en IS.
- 0 candidatas.

## 4u. Investigación familias 18-20 (T-66, 2026-11-30): stablecoins por cadena (corrida), demanda de préstamo en Aave, fees de gas por cadena

Antes de listar se contaron y se reemplazaron, sin correr (+0): niveles de margen/apalancamiento USDT-M (= familia 29 de @quant;
los cambios que endurecen el tramo y afectan posiciones abiertas son 131 (día, símbolo) pero 59 días de anuncio en IS y 7 en OOS,
`research/inv18_tiers/parse_direction.py`), perps nuevos en Bybit de tokens con perp previo en Binance (19 episodios IS,
`research/inv20_bybit/count_bybit.py`) y altas de margen de Binance separadas del listado (87 token-días en 53 días,
`research/inv19_margin/count_margin_adds.py`). Propuesta final, contada con fuente:

| Familia | Fuente | Episodios IS | Estado |
|---|---|---|---|
| 18 Stablecoins circulantes por cadena → token nativo, sección cruzada semanal | DefiLlama stablecoincharts/{cadena}, 29 cadenas | 653 cadena-día con |z| ≥ 2 del flujo 7 d; 226 semanas con ≥ 8 cadenas | corrida (S1) |
| 19 Demanda de préstamo on-chain por token (APY de depósito = tasa × utilización) | DefiLlama yields /chart/{pool}, Aave v3 / Venus, 35 tokens con perp | 375 token-día con z ≥ 2 del Δ7d (desde 2022-08) | en cola |
| 20 Fees de gas por cadena → token nativo | DefiLlama summary/fees/{cadena}, 32 cadenas | 819 cadena-día con |z| ≥ 2; 282 semanas con ≥ 8 cadenas | en cola |

No probado antes (buscado por fuente en este archivo, busqueda-continua.md y trials_round3_manifest.csv): 4d usó la oferta total
de stablecoins contra BTC, L4 la tesorería de Tether, 5B stablecoins hacia exchanges, Inv #5 F1 el TVL por cadena y F2 los fees por
protocolo (no por cadena); K1-24 y K4-20 usaron tasas de préstamo de ETH y de stablecoins contra funding, no la demanda por token.

### S1 · Stablecoins por cadena (PREREG_INV18_stbl.md commit 9ffc575, N 893 → 897, DSR con N 897)

Largo el grupo de mayor log(stable_t / stable_{t−L}), corto el de menor, rebalanceo los domingos, dato con 2 días de retraso,
0,14 % RT por pata + funding real. IS 2022-09-11 → 2026-05-31 (desde que hay ≥ 8 cadenas), OOS 2026-06-01 → 2026-10-31.
Resultados: `research/inv18_stbl/out/results.json` (runner `run_inv18_stbl.py`, adaptado de Inv #5).

| Variante | Rebal. IS | Neto/rebal. | SR IS | Placebo p | Sin top-10 | Pre-2025 / 2025-26 | Larga cubierta β·BTC | OOS (22) | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| L 7 quintil | 194 | −0,07 % | −0,15 | 0,45 | −83 % | −46 % / +32 % | −30 % | −5,3 % | 0,09 | ❌ refutada |
| L 7 tercil | 194 | −0,02 % | −0,05 | 0,39 | −51 % | −21 % / +17 % | −28 % | −2,3 % | 0,13 | ❌ refutada |
| L 28 quintil (mejor) | 194 | +0,10 % | 0,20 | 0,135 | −57 % | −13 % / +33 % | −8 % | −13,3 % | 0,20 | ❌ refutada |
| L 28 tercil | 194 | +0,01 % | 0,01 | 0,32 | −54 % | −31 % / +31 % | −27 % | −8,8 % | 0,12 | ❌ refutada |

- Walk-forward 730/182: SR −0,00 (−0,13 %). Costos ×2 en la mejor: +9,8 % en IS. L ±20 %: SR 0,06 / 0,63.
- Correlación de rangos con F1 (TVL − precio): 0,08-0,13, así que no es la misma señal; pierde igual.
- Las cuatro ganan en 2025-26 (+17 a +33 %) y pierden antes de 2025; el OOS vuelve a perder. Leído como régimen, no como edge.
- 1 rebalanceo por semana con 7-11 patas: aunque pasara, sumaría ~1 op/semana.
- 0 candidatas. Familias 19 y 20 quedan en la cola de Investigación con su conteo.

### B1-B2 · Demanda de préstamo on-chain por token (familia 19, PREREG_INV19_aave.md commit 17aefdf, N 897 → 901, DSR con N 901)

z del Δ7d del apyBase de depósito (tasa de préstamo × utilización) del pool más grande por token en Aave v2/v3, Compound v3,
Spark, Radiant, Venus (DefiLlama yields), frente a [t−97, t−7]; token-días con apyReward > 0 excluidos; dato con 2 días de retraso.
29 tokens con perp y eventos. B1: corto el tercil de mayor z, largo el de menor, domingos. B2: z ≥ 2 (≥ 7 d entre episodios) →
corto el perp cubierto con β·BTC (2 patas, 0,28 % de costo por trade). 0,14 % RT por pata + funding real.
IS desde 2022-10 (B2) / 2023-01 (B1) → 2026-05-31, OOS 2026-06-01 → 2026-10-31. Resultados: `research/inv19_aave/out/results.json`.

| Variante | Trades IS | Neto/trade | SR IS | Placebo p | Sin top-10 | Pre-2025 / 2025-26 (neto/trade) | OOS | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|
| B1 sección cruzada H 7 | 145 rebal. | −0,02 % | −0,06 | 0,37 | −62 % | +0,08 / −0,12 % | 22 rebal., −8,0 % | 0,01 | ❌ refutada |
| B1 sección cruzada H 14 | 73 rebal. | +0,43 % | 0,56 | 0,115 | −43 % | +0,71 / +0,15 % | 11 rebal., +2,0 % | 0,19 | ❌ refutada (placebo > 0,1) |
| B2 umbral H 7 | 244 | +0,54 % | 0,28 | 0,22 | −0,25 %/trade | −1,73 / +2,11 % | 24 tr, +0,03 % | 0,08 | ❌ refutada |
| B2 umbral H 14 (mejor) | 244 | +2,10 % | 0,61 | 0,03 | +1,04 %/trade | −0,63 / +3,99 % | 24 tr, −3,53 % | 0,15 | ⚠️ débil, no candidata |

- B2 H 14 pasa placebo (p 0,03 contra cortos cubiertos en fechas al azar del mismo token, media del placebo +0,36 %/trade), sin top-10
  (+1,04 %/trade), costos ×2 (+1,77 %/trade) y ventana ±20 % (+1,95 / +2,23 %/trade). Falla SR IS (0,61 < 1), el corte pre-2025
  (100 trades, −0,63 %/trade: toda la ganancia es 2025-26, cuando los alts cayeron frente a BTC), la primera mitad (+4,8 % vs +46,4 %),
  el OOS (24 trades, −3,53 %/trade, acierto 38 %) y DSR 0,15. Leído como régimen 2025-26 más una parte de señal que no se sostiene fuera de muestra.
- B1 H 14: la pata corta sola cubierta con β·BTC gana +36 % en IS (SR 0,46), en la dirección declarada, pero el placebo no la separa del azar.
- Walk-forward 730/182 entre las 4: SR 0,26 (+10,1 %), elige B2 H 14 desde 2025-07.
- Frecuencia: B2 ~1,3 ops/semana (1,96 en 2025-26). 0 candidatas. Familia 20 (fees de gas por cadena) sigue en la cola.

### G1 · Fees de gas por cadena (familia 20, PREREG_INV20_chainfees.md commit fb53f10, N 901 → 905, DSR con N 905)

Señal: log(Σ fees L d / Σ fees L d previos) − log(Σ volumen del perp L d / Σ previos) (residuo frente al volumen del perp, para no
premiar fees que suben con el precio). Largo el grupo de mayor señal, corto el de menor, domingos, dato con 2 días de retraso,
30 tokens (DefiLlama summary/fees, 34 cadenas). IS 2021-03-28 → 2026-05-31. Resultados: `research/inv20_chainfees/out/results.json`.

| Variante | Rebal. IS | Neto/rebal. | SR IS | Placebo p | Sin top-10 | Pre-2025 / 2025-26 | Larga cubierta β·BTC | OOS (22) | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| L 7 quintil | 264 | −0,42 % | −0,68 | 0,86 | −230 % | −79 % / −32 % | +37 % | +18,4 % | 0,00 | ❌ refutada |
| L 7 tercil | 264 | −0,44 % | −0,92 | 0,92 | −207 % | −87 % / −28 % | −7 % | +7,6 % | 0,00 | ❌ refutada |
| L 28 quintil | 256 | −0,28 % | −0,45 | 0,78 | −175 % | −58 % / −14 % | −13 % | +0,3 % | 0,00 | ❌ refutada |
| L 28 tercil | 256 | −0,14 % | −0,29 | 0,57 | −116 % | −29 % / −6 % | +32 % | +6,4 % | 0,00 | ❌ refutada |

- Las 4 pierden en bruto en IS (−26 a −91 %) y en ambos cortes; walk-forward 730/182 SR −0,10. Correlación de rangos con F1 0,11-0,15 y con S1 0,01.
- El signo invertido (corto las cadenas cuyo uso crece más que el trading del perp) sería una idea post hoc; el OOS va en contra
  (las 4 ganan en OOS en la dirección pre-registrada), así que no se propone.
- Ronda 18-20 de Investigación cerrada: 18 refutada, 19 débil (B2 H 14, no candidata), 20 refutada; 0 candidatas, N 905.

### D1-D2 · Ajuste de dificultad de BTC (familia Investigación 21, PREREG_INV21_difficulty.md commit fbef815, N 905 → 909, DSR con N 909)

Evento: cada ajuste de dificultad (mempool.space, 170 en IS 2020-01-01 → 2026-05-31, 11 en OOS). Entrada al cierre del día UTC del
ajuste en BTCUSDT, salida H días después; 0,14 % RT + funding real. D1: corto tras suba, largo tras bajada (todos). D2: solo terciles
extremos del cambio (umbrales del IS). Resultados: `research/inv21_difficulty/out/results.json`.

| Variante | Trades IS | Neto/trade | Bruto/trade | SR IS | Placebo p | Sin top-10 | Pre-2025 / 2025-26 | Control ETH | BTC − β·ETH | OOS | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 H 3 | 170 | −0,12 % | −0,03 % | −0,12 | 0,43 | −1,00 % | +0,12 % / −0,98 % | +0,47 % | −0,60 % | 10 tr +0,04 % | 0,02 | ❌ refutada |
| D1 H 7 | 170 | −0,06 % | −0,01 % | −0,10 | 0,20 | −1,36 % | +0,04 % / −0,39 % | +0,18 % | −0,28 % | 10 tr −1,03 % | 0,02 | ❌ refutada |
| D2 H 3 | 114 | +0,56 % | +0,69 % | 0,37 | 0,07 | −0,70 % | +0,97 % / −1,00 % | +1,31 % | −0,44 % | 7 tr −0,57 % | 0,13 | 🟡 débil, no candidata |
| D2 H 7 | 114 | +0,27 % | +0,39 % | 0,12 | 0,29 | −1,35 % | +0,52 % / −0,69 % | +0,55 % | −0,15 % | 7 tr −2,03 % | 0,04 | ❌ refutada |

- Walk-forward 730/182 entre las 4: SR −0,66 (−71,7 %), elige D2 H 3 casi siempre.
- D2 H 3 no pierde en IS y tiene placebo p 0,07, pero toda la ganancia está en 10 trades y antes de 2025; la misma regla sobre ETH
  gana más (+1,31 %/trade) y BTC cubierto con β·ETH pierde (−0,44 %). Eso apunta a un efecto de mercado en fechas de ajuste, no a
  venta de mineros específica de BTC. OOS negativo. 0 candidatas. ~0,3-0,5 ops/semana aunque funcionara.

### LS1 · Flujo neto a liquid staking por token (familia Investigación 22b, reemplazo de la 22; PREREG_INV22_lst.md commit bedb95a, N 909 → 913, DSR con N 913)

Señal: crecimiento en unidades del token del TVL de liquid staking por cadena (DefiLlama `/protocol/{slug}`, 303 protocolos «Liquid
Staking» vivos y muertos, sumados por cadena → token nativo; 29 tokens con LST ≥ 5 M USD y perp USDT-M; 215 semanas IS con ≥ 8 tokens).
Sección cruzada semanal: largo el grupo de mayor entrada neta, corto el de mayor salida, 0,5 por lado, dato t usable en t+2; 0,14 % RT
+ funding real. IS con trades desde 2022-12-18. Resultados: `research/inv22_lst/out/results.json` (commit 53f7c3b).

| Variante | Trades IS | Neto/trade | SR IS | Placebo p | Sin top-10 | Pre-2025 / 2025-26 | Larga cubierta β·BTC | L ±20 % (SR) | OOS | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|
| L 7 quintil | 180 | −0,34 % | −0,73 | 0,82 | −122 % | −45 % / −15 % | −87 % | −0,37 / −0,99 | 22 tr +0,85 % | 0,00 | ❌ refutada |
| L 7 tercil | 180 | −0,15 % | −0,44 | 0,66 | −86 % | −11 % / −17 % | −71 % | −0,26 / −1,03 | 22 tr +0,27 % | 0,00 | ❌ refutada |
| L 28 quintil | 180 | +0,11 % | 0,23 | 0,215 | −53 % | +12 % / +7 % | −72 % | −0,10 / −0,47 | 22 tr +0,66 % | 0,00 | ❌ refutada |
| L 28 tercil | 180 | +0,19 % | 0,57 | 0,08 | −15 % | +19 % / +15 % | −43 % | −0,17 / +0,36 | 22 tr +0,95 % | 0,01 | 🟡 débil, no candidata |

- Walk-forward 730/182 entre las 4: SR 0,97 (+30 %), elige L 28 tercil en los 3 primeros tramos; un solo IS de ~3,5 años con trades.
- L 28 tercil: positiva en los dos cortes y OOS positivo, pero SR 0,57 < 1, placebo p 0,08 > 0,05, sin las 10 mejores semanas pierde,
  L 22 da SR −0,17 (frágil al parámetro) y la pata larga sola cubierta con BTC pierde −43 %: lo que gana es la diferencia larga-corta,
  no la compra de los tokens con entradas. DSR 0,01. No candidata. Corr. de rangos con F1 0,26 y con S1 0,08 (no es repetida).
- ~1 op/semana (rebalanceo semanal, 4-12 patas). 0 candidatas.

### CX1 · Flujo neto a wallets de exchanges por token (familia Investigación 23, reemplazo de la 23; PREREG_INV23_cexres.md commit d1451e1, N 913 → 917, DSR con N 917)

Señal: −log(U_t / U_{t−L}), U = saldo en unidades del token sumado en las wallets publicadas de 9 exchanges (DefiLlama `/protocol/{cex}`
campo `tokens`: binance-cex, okx, bybit, bitfinex, bitget, kucoin, gate, htx, crypto-com; saltos de 1 día > 40 % anulados como cambio
de etiquetado; stablecoins fuera; 465 perps USDT-M). Sección cruzada semanal: largo el grupo con más salidas netas, corto el de más
entradas, 0,5 por lado, dato t usable en t+2; 0,14 % RT + funding real. IS con trades desde 2023-03-12. Resultados:
`research/inv23_cexres/out/results.json`.

| Variante | Trades IS | Neto/trade | SR IS | Placebo p | Sin top-10 | Pre-2025 / 2025-26 | Larga cubierta β·BTC | L ±20 % (SR) | OOS | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|
| L 7 quintil | 168 | −0,16 % | −0,63 | 0,62 | −63 % | −13 % / −13 % | −89 % | −0,65 / −0,54 | 22 tr −5,4 % | 0,00 | ❌ refutada |
| L 7 tercil | 168 | −0,17 % | −0,89 | 0,755 | −60 % | −28 % / −1 % | −75 % | −0,70 / −0,65 | 22 tr −3,6 % | 0,00 | ❌ refutada |
| L 28 quintil | 168 | +0,17 % | 0,64 | 0,02 | −22 % | +4 % / +25 % | −58 % | −0,27 / −0,04 | 22 tr +6,2 % | 0,00 | 🟡 débil, no candidata |
| L 28 tercil | 168 | +0,13 % | 0,62 | 0,04 | −20 % | −3 % / +24 % | −56 % | +0,39 / +0,39 | 22 tr +1,2 % | 0,00 | 🟡 débil, no candidata |

- Walk-forward 730/182 entre las 4: SR 1,60 (+32 %), elige L 28 quintil y luego L 28 tercil; un solo IS de ~3,2 años con trades.
- L 28 pasa el placebo (p 0,02 y 0,04), gana con costos ×2 (+21 % y +14 %) y el OOS es positivo, pero SR IS 0,62-0,64 < 1, sin las
  10 mejores semanas pierde, casi toda la ganancia es de 2025-26 (pre-2025 +4 % / −3 %), el quintil se cae con L ±20 % y la pata
  larga sola cubierta con BTC pierde: lo que gana es la diferencia larga-corta en el último régimen. DSR 0,0001. No candidatas.
- Corr. de rangos con F1 −0,01 y con LS1 −0,02 (no es repetida). ~1 op/semana (rebalanceo semanal, 42-70 patas). 0 candidatas.
- Abierto para la siguiente ronda (no se probó, cuenta como variante nueva si se corre): L 28 con OOS acumulado más largo; el
  régimen 2025-26 coincide con el aumento de wallets etiquetadas en DefiLlama (más tokens y patas), así que puede ser cobertura.

### MR1-MR2 · Tasa de préstamo de margen cruzado de Binance por token (familia Investigación 24; PREREG_INV24_marginrate.md commit bc51abf, N 917 → 921, DSR con N 921)

Señal: z del cambio de 7 días del log de la tasa diaria de margen VIP 0 (endpoint público `history-interest-rate`, media hora a hora
de la tasa vigente) frente a su ventana [t−97, t−7]. 137 tokens con perp USDT-M (sin BTC ni stablecoins), dato t usable en t+2;
0,14 % RT por pata + funding real. IS desde 2021-03; OOS 2026-06-01 → 2026-10-31 sellado. Resultados: `research/inv24_marginrate/out/results.json`.
Repetición: corr. de rangos semanal con B2 (Inv #19) en 27 tokens comunes y 176 semanas = −0,002 → no es repetida, se juzga.

| Variante | Trades IS | Neto/trade | SR IS | Placebo p | Sin top-10 | Pre-2023 / 2023-24 / 2025-26 | Corta sola β·BTC | Ventana ±20 % | Costos ×2 | OOS | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MR1 tercil H 7 | 261 sem. | +0,22 % | 0,49 | 0,085 | −51 % | +50 / +24 / −18 % | +37 % (SR 0,25) | 0,15 / 0,91 | +36 % | 22 sem. −11,0 % | 0,006 | ❌ sin edge (no llega a débil) |
| MR1 tercil H 14 | 134 | +0,55 % | 0,65 | 0,055 | −37 % | +67 / +11 / −4 % | +25 % (SR 0,17) | 0,41 / 0,80 | +64 % | 11 −4,1 % | 0,024 | ❌ sin edge (no llega a débil) |
| MR2 z ≥ 2 H 7 | 1.950 | −0,50 % | −0,29 | 0,99 | −0,71 %/tr | −0,14 / −0,10 / −0,92 %/tr | — | −0,60 / −0,42 | −0,84 %/tr | 280 tr −1,37 %/tr | 0,00 | ❌ refutada |
| MR2 z ≥ 2 H 14 | 1.946 | −0,21 % | −0,06 | 0,965 | −0,49 %/tr | +0,14 / +0,27 / −0,69 %/tr | — | −0,04 / −0,27 | −0,55 %/tr | 269 tr −2,78 %/tr | 0,00 | ❌ refutada |

- Walk-forward 730/182 entre las 4: SR −0,39 (−13 %), alterna entre MR1 H 7 y H 14.
- MR1 gana en IS (+57 % y +74 %, maxDD −42 % y −28 %), pero toda la ganancia es de 2021-22 (tasas por tramos fijos) y 2023-24;
  2025-26 y el OOS pierden, sin las 10 mejores semanas pierde y el placebo no llega a 0,05. Pasa 1 de 8 criterios del §2 (neto ≥ 0).
  No cumple la regla formal de refutada (no pierde en IS, placebo ≤ 0,1), por eso queda como «sin edge», no débil.
- MR2: la dirección declarada (corto tras la suba de tasa) pierde neto en IS y OOS; la mediana del trade es positiva (+0,76 % / +2,41 %)
  y la media negativa: pocos tokens que siguen subiendo con la tasa alta (squeeze) se comen al resto. Dispara 7 ops/semana, pero sin
  ventaja. La suba de tasa marca demanda de corto ya pagada, no venta por delante.
- 0 candidatas. Abierto (variante nueva si se corre): MR2 con tope de pérdida o excluyendo tokens con OI subiendo (squeeze), solo con
  nuevo pre-registro.

## 4v. Investigación familias 29-30 (T-73, 2026-12-01): prima coreana propia por alt, listados KRW de Bithumb

### KP1 · Prima coreana propia por alt (familia Investigación 29; PREREG_INV29_kpremium.md commit a4ef610, runner a4b5a7b, N 921 → 925, DSR con N 925)

Señal: prima_i = (KRW_i/USDT_i)/(KRW_BTC/USDT_BTC) − 1 con cierres diarios UTC de Upbit y del perp; desvío frente a su mediana de 30 d ≥ k pp,
volumen Upbit ≥ 1.000 M KRW, episodios del mismo token separados ≥ 7 d. Entrada al cierre de d+1, H 2 d, perp cubierto con β·BTC.
217 tokens, 146 con episodios. 0,14 % RT por pata + funding real; IS desde 2020-03; OOS 2026-06-01 → 2026-10-31 sellado.
Resultados: `research/inv29_kpremium/out/results.json`. Jaccard de días con 8E 0,03-0,09 (no es repetida).

| Variante | Trades IS | Bruto / neto por trade | SR IS | Placebo p | Sin top-10 | Pre-2025 / 2025-26 (neto/tr) | Costos ×2 | OOS | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| seguir k 3 | 367 | −0,28 / −0,01 % | 0,00 | 0,18 | −0,78 % | −0,77 / +0,63 % | −0,36 % | 66 tr −0,14 % | 0,028 | ❌ refutada |
| seguir k 5 | 194 | −1,16 / −0,85 % | −0,40 | 0,78 | −1,90 % | −0,80 / −0,90 % | −1,19 % | 45 tr −1,62 % | 0,001 | ❌ refutada |
| revertir k 3 | 367 | +0,28 / −0,69 % | −0,29 | 0,84 | −1,15 % | +0,15 / −1,39 % | −1,04 % | 66 tr −0,45 % | 0,001 | ❌ refutada |
| revertir k 5 | 194 | +1,16 / +0,16 % | 0,07 | 0,28 | −0,45 % | +0,17 / +0,16 % | −0,18 % | 45 tr +1,00 % | 0,084 | ❌ refutada |

- Walk-forward 730/182 entre las 4: SR 0,04 (+2,7 %), cambia de variante casi en cada segmento.
- Las 4 tienen placebo p > 0,1 (regla de refutada). El signo depende del régimen: seguir gana con BTC sobre la SMA200 (+1,79 %/tr) y pierde
  bajo ella (−1,54 %/tr); revertir al revés. La prima propia no agrega nada sobre la dirección del mercado.
- El funding pesa: en seguir k 3 el neto (−0,01 %) supera al bruto (−0,28 %) porque las alts con prima coreana alta tienen funding muy
  negativo (los largos cobran). Revertir k 5 tiene bruto +1,16 %, pero el funding y los costos se lo comen y sin las 10 mejores pierde.
- 0 candidatas. Ops/semana IS 0,6-1,1 (OOS 2-3).

### BL1 · Listados KRW de Bithumb de monedas con perp (familia Investigación 30; PREREG_INV30_bithumb.md commit ae731fc + enmienda 9165829, N 957 → 961, DSR con N 961)

Evento: primer día (KST) con vela KRW en Bithumb (API v1, mercados vivos hoy: sesgo de supervivencia), perp de Binance ≥ 7 d antes, sin
listado de Upbit a ± 3 d: 151 episodios IS en 139 días, 145 con perp operable. Entrada al cierre del día UTC del listado, perp cubierto
con β·BTC. 0,14 % RT por pata + funding real; OOS 2026-06-01 → 2026-10-31 sellado. Resultados: `research/inv29_kpremium/out30/results.json`.
La 1.ª corrida usó la fecha UTC de la vela (día KST − 1) y compraba antes del listado: daba +4,8 %/trade falso; se descartó (out30_bug.log).

| Variante | Trades IS | Bruto / neto por trade | SR IS | Placebo p | Sin top-10 | Pre-2025 / 2025-26 (neto/tr) | Costos ×2 | OOS | DSR | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| seguir H 1 | 145 | −1,05 / −1,19 % | −0,82 | 0,915 | −2,35 % | −1,04 / −1,42 % | −1,51 % | 23 tr −6,34 % | 0,00 | ❌ refutada |
| seguir H 3 | 145 | −1,88 / −1,85 % | −0,61 | 0,98 | −5,09 % | +0,07 / −4,82 % | −2,17 % | 23 tr −15,25 % | 0,00 | ❌ refutada |
| revertir H 1 | 145 | +1,05 / +0,56 % | 0,39 | 0,035 | −0,41 % | +0,42 (88 tr) / +0,78 % | +0,25 % | 23 tr +5,77 % | 0,0004 | 🟡 débil, no candidata |
| revertir H 3 | 145 | +1,88 / +1,22 % | 0,40 | 0,045 | −0,77 % | −0,69 / +4,17 % | +0,91 % | 23 tr +14,68 % | 0,0085 | 🟡 débil, no candidata (pre-2025 pierde) |

- Walk-forward 730/182 entre las 4: SR 1,64 (+58 %), elige revertir.
- Lectura: el salto del listado ocurre dentro del día del listado; desde el cierre de ese día el perp devuelve parte (−1 a −2 % frente a
  BTC en 1-3 d). Coherente con 7W (Upbit-seguir medía las 24 h desde la hora del listado, con datos de 1 h).
- revertir H 1 pasa placebo, ambos cortes, costos ×2, mitades (+4,2 / +3,9 %), entrada un día tarde (+0,62 %) y OOS; falla SR IS ≥ 1
  (0,39), sin las 10 mejores (−0,41 %/tr) y DSR. El corto paga funding (bruto 1,05 → neto 0,56 %). 0,48 ops/semana.
- 0 candidatas. Abierto con pre-registro nuevo: entrada intradía con velas de 1 h desde la hora del listado (aviso de Bithumb) para medir
  si el pico y la reversión están separados; cuenta como variante nueva.
