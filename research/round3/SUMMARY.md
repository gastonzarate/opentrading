# Ronda 3: 100 hipótesis de trading, resumen final

Backtests de 100 hipótesis de señal (fichas en `docs/research/round3/`, catálogo en `docs/research/signal-hypotheses.md`) con el harness común de `research/round3/harness`. Este documento consolida los veredictos después de la auditoría de R y la re-corrida final.

- **Harness:** `69ff2e3` más `33358eb` (`data_end` en el veredicto y snapshot fijo de Hyperliquid). Suite 65/65.
- **Datos:** corte fijo `OT_DATA_END=2026-10-28T00:00Z`, todo desde caché, reproducible bit a bit. Ver `review/FINAL-RERUN.md` y `review/final_rerun_drift.csv`.
- **Integración:** `67b7a7a`. Re-corrida final de R: `569c61d` + `49dc237`.
- **Protocolo:** `docs/research/round3/BACKTEST-PROTOCOL.md`. Registro de auditoría por hipótesis: `review/REVIEW-LOG.md`.

## Resultado en una línea

| ✅ EDGE | 🟡 DÉBIL-REAL | ❌ REFUTADA | 🔬 RESEARCH-ONLY | ⛔ DATA-GATED | ⏳ PENDIENTE |
|---|---|---|---|---|---|
| 0 | 7 | 85 | 2 | 3 | 3 (K2-11; K1-08 y K3-01 por Tardis) |

Ninguna hipótesis llega a ✅ con la evidencia actual. La única candidata, K2-11, está pendiente de la entrega de T5 y de la re-corrida independiente. La re-corrida final no cambió ningún veredicto (8 marcadas por la regla de deriva, todas resueltas).

## 1. Tabla de las 100

- **Métrica primaria.** Para señales continuas es el IC no solapado de la variante primaria, con n y horizonte. Para eventos es el CAR medio contra el placebo, con n.
- **p:** es el de la primaria declarada.
- **Sharpe neto:** con costos y, en battery, sobre el período con señal.
- **† Sharpe por trade.** Se calcula como media/desvío × √(trades/año) en `t5.panel_event`, `_t3.pooled_event` y `t1lib.multi_event_study`, sin funding ni neteo de trades solapados. No es comparable con el resto (sección 4).
- **Revisión:** "re-corrida R" es una re-implementación independiente (script en `review/`); "muestra 10 %" es el sorteo `default_rng(20261028)` por bloque; "auditada" significa revisión de código y JSON. Todas entran en la re-corrida final. Las réplicas están en `results/extra/`.

| ID | Hipótesis | Tester oficial | Veredicto final | Métrica primaria | p | Sharpe neto | Revisión |
|---|---|---|---|---|---|---|---|
| [K1-01](results/K1-01.json) | Pendiente de la curva de funding (perp vs trimestral COIN-M anualizado) | T1 | ❌ REFUTADA | IC -0.019 (n=1105, 2D) | 0.521 | -0.52 | muestra 10 %: sample_T1_rerun.py |
| [K1-02](results/K1-02.json) | Dispersión de funding entre venues del mismo activo (fragmentación) | T1 | ❌ REFUTADA | IC -0.038 (n=1208, 1D) | 0.174 | 0.23 | auditada |
| [K1-03](results/K1-03.json) | Aceleración (2ª diferencia) del funding agregado ponderado por OI | T1 | ❌ REFUTADA | IC -0.004 (n=1791, 1D) | 0.86 | -0.40 | muestra 10 %: sample_T1_rerun.py |
| [K1-04](results/K1-04.json) | Impulso de liquidaciones forzadas -> reversión por sobre-corrección (COIN-M, muestra parcial) | T1 | ❌ REFUTADA: por falta de potencia (horas z>2: BTC n=7, ETH n=4); re-test con Tardis pendiente | IC 0.002 (n=4807, 6h) | 0.895 | -0.57 | auditada |
| [K1-05](results/K1-05.json) | Asimetría long/short de liquidaciones como gauge de capitulación (COIN-M, muestra parcial) | T1 | ❌ REFUTADA: por falta de potencia; re-test con Tardis pendiente | IC 0.015 (n=2402, 12h) | 0.468 | -0.71 | auditada |
| [K1-06](results/K1-06.json) | Mapa de niveles de liquidación reconstruido de OI + precio (imán hacia el cúmulo denso) | T1 | ❌ REFUTADA: signo invertido (p=0.047 en contra del mecanismo) | IC -0.03 (n=4495, 12h) | 0.047 | -1.62 | auditada |
| [K1-07](results/K1-07.json) | Pendiente de la term-structure de IV (7d/30d) | T2 | 🟡 DÉBIL-REAL: feature de vol para sizing; la señal más fuerte de la ronda | IC 0.316 (n=709, 3D) | 0.0005 | — | re-corrida R: K1-07_rerun.py |
| K1-08 | Gamma exposure de dealers (GEX) por strike | T2 | ⏳ PENDIENTE Tardis (cuota agotada, HTTP 429): segundo pase en PR aparte | — | — | — | pendiente |
| [K1-09](results/K1-09.json) | Max-pain drift hacia el vencimiento (OI estimado por volumen) | T2 | ❌ REFUTADA | IC 0.158 (n=89, 2D) | 0.127 | 0.39 | muestra 10 %: sample_T2b_rerun.py |
| [K1-10](results/K1-10.json) | Put/Call ratio de volumen (Deribit) contrarian | T2 | ❌ REFUTADA | IC -0.004 (n=1369, 2D) | 0.864 | -0.90 | auditada |
| [K1-11](results/K1-11.json) | Flujo de OI por tipo de margen (inverse/coin-M vs linear/USDT) en Bybit | T1 | ❌ REFUTADA | IC 0.01 (n=698, 3D) | 0.803 | -0.24 | auditada |
| [K1-12](results/K1-12.json) | Spread top-traders vs cuentas globales (Binance long/short) como señal de posicionamiento | T1 | ❌ REFUTADA | IC 0.029 (n=2233, 1D) | 0.161 | 1.24 | auditada |
| [K1-13](results/K1-13.json) | Desbalance taker buy/sell en perps (presión de agresor) y divergencia perp-spot | T1 | ❌ REFUTADA | IC 0.006 (n=5180, 12h) | 0.611 | -1.41 | auditada |
| [K1-14](results/K1-14.json) | OI fantasma: crecimiento de OI sin volumen (acumulación silenciosa) | T1 | ❌ REFUTADA | IC -0.059 (n=744, 3D) | 0.116 | -1.12 | auditada |
| [K1-15](results/K1-15.json) | Hyperliquid: concentración del OI por wallet [PROXY top-N, sin universo completo de wallets] | T2 | ❌ REFUTADA: PROXY top-N (100 wallets, snapshot único del leaderboard) | IC 0.026 (n=134, 1D) | 0.755 | -1.55 | muestra 10 %: sample_K1-15_rerun.py |
| [K1-16](results/K1-16.json) | Spread de funding DEX (Hyperliquid) vs CEX (Binance) | T2 | ❌ REFUTADA | IC 0.017 (n=1235, 1D) | 0.542 | -1.86 | muestra 10 %: sample_T2T3_rerun.py |
| [K1-17](results/K1-17.json) | Desbalance net-trader del pool GMX (contrarian) | T2 | ❌ REFUTADA: IC de la fase 0 no representativo (ETH); BTC null | IC 0.01 (n=386, 3D) | 0.858 | -2.40 | re-corrida R: K1-17_rerun.py |
| [K1-18](results/K1-18.json) | Reversión del snap pre-settlement de funding (00/08/16 UTC) | T1 | ❌ REFUTADA: reversión horaria genérica: el placebo 04/12/20 UTC da igual o más | IC 0.035 (n=7814, 4h) | 0.002 | -1.31 | auditada |
| [K1-19](results/K1-19.json) | Divergencia de funding entre quote-assets (USDT-M vs USDC-M) | T1 | ❌ REFUTADA | IC 0.018 (n=998, 1D) | 0.58 | -0.76 | auditada |
| [K1-20](results/K1-20.json) | Persistencia del signo de funding (rachas) como contrarian | T1 | ❌ REFUTADA | IC -0.033 (n=868, 3D) | 0.331 | -0.04 | auditada |
| [K1-21](results/K1-21.json) | Beta de funding: residual idiosincrático del funding de la alt vs BTC | T1 | ❌ REFUTADA: redundante con el nivel de funding | IC -0.016 (n=2324, 24h) | 0.061 | -1.20 | re-corrida R: K1-21_check.py |
| [K1-22](results/K1-22.json) | Lead-lag de OI: el OI de BTC lidera la rotación a alts | T1 | ❌ REFUTADA | IC -0.027 (n=1791, 1D) | 0.246 | -5.88 | auditada |
| [K1-23](results/K1-23.json) | Dispersión de IV entre activos (BTC/ETH DVOL) | T2 | ❌ REFUTADA | IC -0.043 (n=651, 3D) | 0.553 | — | auditada |
| [K1-24](results/K1-24.json) | Degradación de colateral: funding ETH + borrow Aave WETH - yield stETH | T1 | ❌ REFUTADA | IC -0.07 (n=445, 3D) | 0.117 | -0.24 | auditada |
| [K1-25](results/K1-25.json) | Convexidad de liquidación: leverage agregado en Hyperliquid [PROXY top-N, sin universo completo de wallets] | T2 | ❌ REFUTADA: PROXY top-N (snapshot único del leaderboard) | IC -0.149 (n=134, 1D) | 0.162 | — | auditada |
| [K2-01](results/K2-01.json) | Delisting Forced-Exit Drift (Binance spot) | T5 | 🟡 DÉBIL-REAL: no sobrevive el control por vol (CAR/vol p=0.088); familia «token recién listado/deslistado cae» | CAR -28.88 % vs -1.57 % (n=120) | 0.0002 | 3.41† | auditada |
| [K2-02](results/K2-02.json) | Listing Teaser-to-Trade Gap | T3 (apoyo a T5) | ❌ REFUTADA: por falta de potencia (n=12 vs cohorte ±20 d; crudo n=73, p=0.14); sesgo de supervivencia en venues alternos | CAR +2.55 % vs -0.41 % (n=12) | 0.681 | 0.58 | auditada |
| [K2-03](results/K2-03.json) | Mantenimiento programado de Binance y volatilidad en otro venue (Bybit BTCUSDT) | T1 (apoyo a T5) | ❌ REFUTADA: por falta de potencia (n=33 mantenimientos únicos) | CAR +1.53 % vs +1.33 % (n=33) | 0.297 | — | muestra 10 %: sample_K2-03_rerun.py |
| [K2-04](results/K2-04.json) | Incidentes en status pages (Coinbase) y desvío de precio del venue vs índice (Binance) | T1 (apoyo a T5) | ❌ REFUTADA: por falta de potencia (n=17 incidentes; la API retiene 50) | CAR +0.33 % vs +0.27 % (n=17) | 0.151 | — | auditada |
| [K2-05](results/K2-05.json) | GitHub Release-Cadence Pre-Mainnet (tags) | T5 | ❌ REFUTADA | IC 0.028 (n=2961, 14D) | 0.145 | 0.24 | auditada |
| [K2-06](results/K2-06.json) | Governance Pass-to-Execute (timelock) window | T5 | ❌ REFUTADA | CAR -0.43 % vs -0.27 % (n=492) | 0.585 | -0.69† | auditada; réplica T3 (Governor on-chain, ❌) |
| [K2-07](results/K2-07.json) | Snapshot Vote-Turnout Surprise | T3 (apoyo a T5) | ❌ REFUTADA | IC 0.026 (n=2188, 3D) | 0.247 | — | muestra 10 %: sample_K2-07_rerun.py |
| [K2-08](results/K2-08.json) | TGE: debut de liquidez en Binance spot (HODLer Airdrops/Megadrop) y deriva de los dias 0-3 | T1 (apoyo a T5) | 🟡 DÉBIL-REAL: retorno simple −15.9 % (la métrica muestra el log); exceso sobre listados ordinarios del mismo mes no significativo (−9.4 pp, p=0.17); P&L no significativo, cola de squeeze | CAR -22.32 % vs -1.61 % (n=61) | 0.000333 | 1.46 (por tiempo, con funding y slippage) | re-corrida R: K2-08_preaudit.py + K2-08_reconcile.py; réplica T3 (todos los Will List, −8.1 %) |
| [K2-09](results/K2-09.json) | Exchange Cold-to-Hot Reshuffle Timing [PROXY heurístico cold/hot] | T2 (apoyo a T5) | ❌ REFUTADA: cobertura parcial (7 exchanges, sin Binance ni Bybit; cold/hot heurístico); redundante con la persistencia de vol (HAR) | IC 0.26 (n=348, 3D) | 0.004 | — | re-corrida R: K2-09_check.py; réplica T3 (etiquetas Cold/Hot, ⛔) |
| [K2-10](results/K2-10.json) | Stablecoin Mint/Redeem Authorization Timing | T2 (apoyo a T5) | ❌ REFUTADA | IC 0.013 (n=952, 3D) | 0.7 | 0.60 | auditada; réplica T3 (solo USDC, ❌) |
| [K2-11](results/K2-11.json) | Futures Contract Listing (Perp Debut) Momentum | T5 | ⏳ PENDIENTE: entrega de T5 (P&L en el perp) y re-corrida independiente de R (hoy ✅ provisional de T5) | CAR -5.74 % vs -0.68 % (n=150) | 0.0002 | 1.25† | re-corrida R: K2-11_preaudit.py (pre-auditoría); réplica T3 (spot ≥30 d, p=0.067) |
| [K2-12](results/K2-12.json) | Index-Rebalance Anticipation (CoinDesk/CMC indices; Grayscale replicantes) | T3 | ❌ REFUTADA: anuncio de Grayscale posterior a la ejecución (ventana de la ficha no operable) | CAR +1.23 % vs +0.03 % (n=34) | 0.316 | 0.35† | auditada |
| [K2-13](results/K2-13.json) | Validator/Operator Public Downtime Signal (slashing de operadores, ETH/BTC) | T3 (apoyo a T5) | ❌ REFUTADA: por falta de potencia (n=10 racimos) | CAR -1.19 % vs +0.06 % (n=10) | 0.362 | 0.49† | muestra 10 %: sample_K2-13_rerun.py |
| [K2-14](results/K2-14.json) | CoinMarketCal Event-Density Clustering | T3 (apoyo a T5) | ⛔ DATA-GATED: requiere API key de CoinMarketCal | — | — | — | auditada |
| [K2-15](results/K2-15.json) | Exchange Reserve-Attestation Publication Lag | T3 (apoyo a T5) | ⛔ DATA-GATED: sin histórico público de atestaciones con fecha | — | — | — | auditada |
| [K2-16](results/K2-16.json) | Fork/Upgrade Activation-Block Countdown (Ethereum) | T4 (reasignada desde T5) | ❌ REFUTADA: por falta de potencia (n=13, solo Ethereum L1) | CAR +4.23 % vs +0.40 % (n=13) | 0.355 | 0.46 | auditada; réplica T5 (ETH+BCH, ❌) |
| [K2-17](results/K2-17.json) | Airdrop Snapshot-Date Farming Unwind (PROXY curado a mano, n=8) | T3 (apoyo a T5) | ❌ REFUTADA: por falta de potencia (n=6), PROXY curado a mano | CAR +10.51 % vs +1.26 % (n=6) | 0.139 | -1.49† | auditada |
| [K2-18](results/K2-18.json) | Regulatory-Filing Timestamp Edge (EDGAR) | T3 (apoyo a T5) | ❌ REFUTADA: null también solo en horario hábil 06:00–17:30 ET (p=0.22) | CAR +0.96 % vs +0.93 % (n=626) | 0.344 | — | auditada |
| [K2-19](results/K2-19.json) | Mining-Difficulty-Adjustment Timing (BTC) | T5 | ❌ REFUTADA | IC -0.099 (n=244, 5D) | 0.141 | 0.23 | auditada |
| [K2-20](results/K2-20.json) | NPM/PyPI Dependency-Release Pre-Catalyst (major bumps de SDK) | T3 (apoyo a T5) | ❌ REFUTADA | CAR +0.93 % vs -1.03 % (n=74) | 0.288 | 0.11† | muestra 10 %: sample_T3support_rerun.py; réplica T5 |
| [K2-21](results/K2-21.json) | Wikipedia Pageview Pre-Spike | T5 | ❌ REFUTADA: solo aparece en ventanas solapadas | IC 0.05 (n=1119, 3D) | 0.11 | 0.48 | auditada |
| [K2-22](results/K2-22.json) | Exchange API Rate-Limit/Spec Change as Flow Tell (Binance spot) | T3 (apoyo a T5) | ❌ REFUTADA | CAR +100.91 % vs -82.12 % (n=22) | 0.267 | — | auditada |
| [K2-23](results/K2-23.json) | DNS/Subdomain Pre-Launch Tells (CT logs) | T3 (apoyo a T5) | ❌ REFUTADA: fechado crt.sh con ANTEDATE_LAG 2D | CAR -0.81 % vs -3.58 % (n=138) | 0.198 | -0.18† | auditada |
| [K2-24](results/K2-24.json) | Scheduled Token Burn Countdown (BNB auto-burn) | T3 (apoyo a T5) | ❌ REFUTADA | CAR +1.66 % vs +0.44 % (n=34) | 0.313 | 0.52 | auditada; réplica T5 |
| [K2-25](results/K2-25.json) | Flujo pre-settlement de funding (reloj de corte) en los 30 min previos | T1 | 🟡 DÉBIL-REAL: timing feature: específico del reloj de settlement (p=0.002 vs 45 slots), neto −6.4 bp | IC 0.038 (n=7476, 30min) | 0.001 | -3.75 | re-corrida R: T1_rerun.py |
| K3-01 | Max-pain / OI pin drift pre-expiry (Deribit, OI por strike) | T2 | ⏳ PENDIENTE Tardis (cuota agotada, HTTP 429): segundo pase en PR aparte | — | — | — | pendiente |
| [K3-02](results/K3-02.json) | Quarterly-Expiry Gamma Flip (vol post-trimestral) | T2 | ❌ REFUTADA | CAR +42.20 % vs +46.71 % (n=31) | 0.295 | — | auditada |
| [K3-03](results/K3-03.json) | Funding pre-expiry de opciones (Deribit) y reversión post-expiry | T1 | ❌ REFUTADA | IC 0.02 (n=83, 12h) | 0.864 | -0.26 | auditada |
| [K3-04](results/K3-04.json) | CME Bitcoin Futures Roll Pressure | T3 | ❌ REFUTADA | IC 0.111 (n=105, 2D) | 0.302 | 0.54 | muestra 10 %: sample_T2T3_rerun.py |
| [K3-05](results/K3-05.json) | Options Expiry Vol-Crush Carry | T2 | ❌ REFUTADA: el DVOL sí cae tras el expiry mensual, pero no hay carry operable | CAR +16.34 % vs +16.39 % (n=91) | 0.959 | — | re-corrida R: K3-05_dvol_rerun.py |
| [K3-06](results/K3-06.json) | Migración del OI por strike (proxy por volumen acumulado) | T2 | ❌ REFUTADA | IC 0.016 (n=1369, 2D) | 0.573 | 0.27 | auditada |
| [K3-07](results/K3-07.json) | CFTC COT Leveraged-Funds Net Position (BTC CME) | H | ❌ REFUTADA | IC -0.075 (n=380, 7D) | 0.197 | 0.22 | re-corrida R: K3-07_rerun.py |
| [K3-08](results/K3-08.json) | CME Micro vs Standard OI Ratio | T3 | ❌ REFUTADA | IC -0.015 (n=238, 5D) | 0.802 | -0.30 | auditada |
| [K3-09](results/K3-09.json) | CME Settlement-Window (BRR 16:00 London) Drift | T3 | ❌ REFUTADA | IC 0.028 (n=2300, 2H) | 0.179 | -1.43 | auditada |
| [K3-10](results/K3-10.json) | CME Holiday Closure Vol-Bunching / Reopen Reconciliation | T3 | ❌ REFUTADA | IC 0.139 (n=49, 2H) | 0.306 | -0.70 | auditada |
| [K3-11](results/K3-11.json) | CME Basis Term-Structure Slope (proxy: basis anualizado front) | T3 | ❌ REFUTADA: signo invertido | IC 0.125 (n=306, 10D) | 0.035 | -0.72 | auditada |
| [K3-12](results/K3-12.json) | FOMC Pre-Announcement Drift (BTC) | H | ❌ REFUTADA: 72 reuniones (FOMC del 2026-10-28 fuera) | CAR +0.65 % vs +0.07 % (n=72) | 0.157 | 0.51 | re-corrida R: K3-12_rerun.py |
| [K3-13](results/K3-13.json) | CPI/NFP Vol-Crush Reversal | T3 | 🟡 DÉBIL-REAL: reversión genérica de las 08:30 ET (no específica del dato) | IC -0.194 (n=216, 4H) | 0.004 | 0.74 | re-corrida R: K3-13_rerun.py + K3-13_reconcile.py |
| [K3-14](results/K3-14.json) | Macro-Blackout Vol Compression (densidad de eventos) | T3 | ❌ REFUTADA | IC 0.018 (n=1119, 3D) | 0.509 | — | auditada |
| [K3-15](results/K3-15.json) | Fed Balance-Sheet / Reserves Weekly Delta -> BTC (liquidez neta) | T3 | ❌ REFUTADA | IC 0.056 (n=471, 7D) | 0.242 | 0.15 | auditada |
| [K3-16](results/K3-16.json) | Options Expiry × FOMC/CPI Collision | T3 | ❌ REFUTADA: por falta de potencia (2 colisiones) | IC 0.009 (n=1119, 3D) | 0.777 | — | muestra 10 %: sample_T2T3_rerun.py |
| [K3-17](results/K3-17.json) | ETF Premium/Discount to NAV (NAV reconstruido) | T3 | ❌ REFUTADA | IC 0.031 (n=977, 1D) | 0.322 | 0.45 | auditada |
| [K3-18](results/K3-18.json) | ETF Volume-Share Rotation | T3 | ❌ REFUTADA | IC -0.105 (n=186, 5D) | 0.158 | 0.42 | auditada |
| [K3-19](results/K3-19.json) | Index Rebalance Front-Running (Grayscale GDLC/DEFG/GSC/AI) | T3 | ❌ REFUTADA: anuncio de Grayscale posterior a la ejecución | CAR -1.27 % vs +0.22 % (n=34) | 0.41 | 0.36† | auditada |
| [K3-20](results/K3-20.json) | Nasdaq/BTC Correlation Regime Shift | T3 | ❌ REFUTADA | IC 0.028 (n=665, 5D) | 0.476 | 0.56 | auditada |
| [K3-21](results/K3-21.json) | MSTR/Equity-Proxy Premium Divergence (holdings reales) | T3 | ❌ REFUTADA | IC 0.081 (n=401, 5D) | 0.121 | -0.48 | auditada |
| [K3-22](results/K3-22.json) | US Equity Open/Close Spillover | T3 | ❌ REFUTADA: signo invertido | IC -0.063 (n=2312, 2H) | 0.004 | -1.68 | auditada |
| [K3-23](results/K3-23.json) | Quarter-End Rebalancing Flow | T3 | ❌ REFUTADA | IC -0.106 (n=36, 3D) | 0.512 | 0.30 | auditada |
| [K3-24](results/K3-24.json) | Asimetría del funding por slot de settlement / sesión (reversión 1-8h) | T1 | 🟡 DÉBIL-REAL: parcial vs nivel de funding −0.023 (p=0.045); decae OOS | IC -0.031 (n=7724, 8h) | 0.004 | 0.50 | re-corrida R: T1_rerun.py |
| [K3-25](results/K3-25.json) | Triple-Witching Spillover (equities -> vol BTC) | T2 | ❌ REFUTADA | CAR +10.89 % vs +10.38 % (n=35) | 0.651 | — | auditada |
| [K4-01](results/K4-01.json) | Lending Liquidation Cascade Proximity | T4 | ❌ REFUTADA: PROXY top-N (prestatarios ≥5M, point-in-time) | IC -0.005 (n=619, 2D) | 0.888 | 0.53 | muestra 10 %: sample_K4-01_T4_rerun.py; réplica T1 |
| [K4-02](results/K4-02.json) | Post-Liquidation Overshoot Reversion | T4 | ❌ REFUTADA: IC de la fase 0 no representativo (media de 8 fases 0.016) | IC 0.036 (n=4008, 8H) | 0.016 | -0.49 | muestra 10 %: sample_T4_rerun.py |
| [K4-03](results/K4-03.json) | Utilization-Spike Borrow-Rate Shock | T4 | ❌ REFUTADA | IC -0.003 (n=670, 2D) | 0.944 | -0.17 | muestra 10 %: sample_T4_rerun.py |
| [K4-04](results/K4-04.json) | Bad debt / deficit en Aave v3 (DeficitCreated) y retorno del token de gobernanza AAVE | T1 (apoyo a T4) | ❌ REFUTADA: por falta de potencia (n=4 días con déficit >1k USD; DeficitCreated desde 2025-02) | IC -0.023 (n=202, 3D) | 0.742 | -0.64 | auditada; réplica T4 (n=0) |
| [K4-05](results/K4-05.json) | Oracle-Spot Staleness Gap | T4 | ❌ REFUTADA: signo invertido; reversión intrahoraria genérica | IC 0.04 (n=22904, 2H) | 0.000333 | -2.96 | re-corrida R: T4_rerun.py |
| [K4-06](results/K4-06.json) | Pre-Heartbeat Liquidation Clustering | T4 | 🔬 RESEARCH-ONLY: concentración mecánica: las liquidaciones se habilitan con el update del oráculo; descriptivo | IC -0.003 (n=21921, 1H) | 0.721 | — | auditada |
| [K4-07](results/K4-07.json) | Cross-Oracle Divergence (Pyth vs Chainlink) | T4 | ❌ REFUTADA | IC -0.004 (n=13268, 2H) | 0.612 | — | auditada |
| [K4-08](results/K4-08.json) | LST Redemption-Queue Overhang (Lido) | T4 | ❌ REFUTADA | IC 0.016 (n=405, 3D) | 0.746 | -0.08 | auditada |
| [K4-09](results/K4-09.json) | LST Depeg -> Looping Unwind | T4 | ❌ REFUTADA: signo invertido | IC 0.196 (n=2590, 12H) | 0.000333 | -4.40 | auditada |
| [K4-10](results/K4-10.json) | LST Rebase-Day Flow | T4 | ❌ REFUTADA | CAR -0.09 % vs +0.01 % (n=1261) | 0.145 | -1.53 | auditada |
| [K4-11](results/K4-11.json) | LRT Points-Program Cliff | T4 | ⛔ DATA-GATED: sin histórico público de puntos | — | — | — | auditada |
| [K4-12](results/K4-12.json) | Canonical-Bridge Net-Flow Lead | T4 | ❌ REFUTADA | IC 0.014 (n=729, 2D) | 0.719 | -0.07 | auditada |
| [K4-13](results/K4-13.json) | Withdrawal-Queue Release (7d challenge, Arbitrum) | T4 | ❌ REFUTADA | CAR -0.04 % vs +0.02 % (n=194) | 0.857 | -0.17 | auditada |
| [K4-14](results/K4-14.json) | Bridge-Halt / Pause Risk-Off | T4 | ❌ REFUTADA: por falta de potencia (n=4 pausas de OP Stack) | n=4, sin métrica | — | — | auditada |
| [K4-15](results/K4-15.json) | Cross-Chain Stablecoin Mint/Burn Imbalance (CCTP) | T4 | ❌ REFUTADA | IC -0.048 (n=592, 2D) | 0.231 | 0.04 | auditada |
| [K4-16](results/K4-16.json) | Sequencer-Downtime Dislocation (Arbitrum) | T4 | 🔬 RESEARCH-ONLY: por falta de potencia (n=10 caídas del secuenciador); acción sub-minuto | CAR -0.07 % vs +0.00 % (n=10) | 0.609 | -0.68 | auditada |
| [K4-17](results/K4-17.json) | L1 Base-Fee Regime -> Risk Appetite | T4 | 🟡 DÉBIL-REAL: Sharpe por tiempo 0.60 (coverage 0.56); sesgo de supervivencia declarado | IC 0.093 (n=939, 2D) | 0.004 | 0.60 | re-corrida R: T4_rerun.py + K4-17_sharpe_reconcile.py |
| [K4-18](results/K4-18.json) | Gas-Price Percentile Capitulation | T4 | ❌ REFUTADA | IC 0.0006 (n=344, 5D) | 0.992 | 0.29 | auditada |
| [K4-19](results/K4-19.json) | DEX-Pool Reserve-Imbalance Pre-Move | T4 | ❌ REFUTADA | IC -0.007 (n=11370, 4H) | 0.445 | -0.98 | auditada |
| [K4-20](results/K4-20.json) | Spread funding perp CEX vs tasa de borrow Aave v3 (apalancamiento on-chain) | T1 | ❌ REFUTADA | IC -0.037 (n=661, 2D) | 0.346 | -0.17 | auditada |
| [K4-21](results/K4-21.json) | DAI/sDAI Savings-Rate (DSR) Regime | T4 | ❌ REFUTADA: solo aparece en ventanas solapadas | IC 0.334 (n=28, 5D) | 0.096 | — | auditada |
| [K4-22](results/K4-22.json) | CDP Stability-Fee Shock -> Collateral Pressure | T4 | ❌ REFUTADA | IC 0.067 (n=32, 3D) | 0.718 | — | auditada |
| [K4-23](results/K4-23.json) | Proximidad al cap de OI en perps DEX (GMX utilización del pool) | T2 | ❌ REFUTADA: mitad GMX ❌ (cap poco vinculante); mitad Hyperliquid ⛔ | IC 0.000548 (n=1096, 1D) | 0.985 | -1.84 | auditada |
| [K4-24](results/K4-24.json) | Cambio de parámetros de riesgo de Aave v3 (LT/LTV a la baja) y retorno del colateral en la ejecución | T1 (apoyo a T4) | ❌ REFUTADA: por falta de potencia (n=16) | CAR -0.28 % vs -0.34 % (n=16) | 0.968 | 0.08† | auditada; réplica T4 |
| [K4-25](results/K4-25.json) | Onboarding de colateral en Aave v3 (ReserveInitialized) y retorno del activo listado | T1 (apoyo a T4) | ❌ REFUTADA: por falta de potencia (n=11) | CAR -2.33 % vs -1.28 % (n=11) | 0.777 | -1.58† | auditada; réplica T4 |

## 2. Las 7 🟡 y las 2 🔬

| ID | Para qué sirve | Condición / reparo |
|---|---|---|
| **K1-07** | **Feature de vol para sizing.** La pendiente de la term-structure de IV (7d/30d) anticipa el movimiento absoluto futuro de BTC. IC 0.32 a 3D; parcial vs HAR + DVOL ≈ 0.25, p<0.001 en las 3 fases y OOS. **La señal más fuerte de la ronda.** | Predice magnitud, no dirección: sirve para dimensionar o para vol, no como entrada direccional. Sin P&L direccional. |
| **K4-17** | Régimen de base fee de L1 como termómetro de apetito por riesgo. Sharpe por tiempo 0.60 (coverage 0.56), p=0.0037. | P&L positivo pero modesto, con maxDD −50 %. Sesgo de supervivencia declarado. Usar como filtro de régimen, no solo. |
| **K3-13** | Fade del primer movimiento después de CPI/NFP (08:30 ET), Sharpe 0.74. | **No es específico del dato:** el mismo fade aparece en las 08:30 ET sin publicación (p=0.35 trade). Es reversión genérica de la apertura macro. |
| **K3-24** | Asimetría del funding por slot de settlement. p=0.004, Sharpe 0.50. | Parcial vs nivel de funding −0.023 (p=0.045). Decae OOS (≈0 en la re-corrida). Feature secundaria. |
| **K2-25** | Flujo en los 30 min previos al settlement de funding: específico del reloj (p=0.002 contra los otros 45 slots). | **Timing feature, no estrategia:** neto −6.4 bp, Sharpe −3.75. Sirve para elegir cuándo ejecutar. |
| **K2-01** | Deriva después del anuncio de delisting en Binance spot: CAR log −28.9 % en [1h,144h], n=120, hit 78 %, OOS −26.8 %. | No sobrevive el control por vol (CAR/vol p=0.088). Sharpe 3.41† por trade, no comparable. Ejecución: short sobre un token que sale de Binance. Familia "listado". |
| **K2-08** | Caída de los tokens nuevos en sus 3 primeros días (HODLer/Megadrop): −15.9 % simple contra BTC, n=61, hit 80 %. | Contra listados ordinarios del mismo mes: −9.4 pp, p=0.17. OOS del exceso −4.8 pp. P&L en el perp con funding real (−3.8 %/trade) y 50 bp de slippage: +8.4 %/trade, t por mes 1.47, Sharpe por tiempo 1.46, **peor trade −98.7 %, maxDD −98.6 % a 1x**. |
| 🔬 **K4-06** | Liquidaciones concentradas justo después de los updates del oráculo: 71 % del USD liquidado cae en 5 bloques tras un salto >0.3 % (2.4 % del tiempo). | **Mecánico:** las liquidaciones solo se habilitan con el update. Descriptivo, sub-minuto. |
| 🔬 **K4-16** | Caídas del secuenciador de Arbitrum (n=10). | Sin potencia y con acción sub-minuto. Queda como evento a monitorear. |

## 3. Familias con evidencia acumulada

- **"Token recién listado (o deslistado) cae."** Son eventos casi disjuntos con la misma dirección:
  - K2-08 (TGE, −15.9 %);
  - la réplica de T3 sobre todos los "Will List" (−8.1 % vs −1.0 % del mismo token maduro; el 77 % sin perp el día 0);
  - K2-11 (debut del perp, −5.7 % log en 5 d: reversión del pump previo de +21.6 %; contra un placebo emparejado por pump, −8.4 % vs −2.9 %, p=0.015 en la pre-auditoría de R; con spot ≥30 d, p=0.067 según T3);
  - K2-01 (delisting, −28.9 % log);
  - K2-02 (gap anuncio→apertura, +2.2 % crudo, p=0.14).

  El fenómeno es robusto en dirección, pero **la ejecución se lo come**: funding en contra del short, squeezes de cola, tokens sin perp y venues alternos caros. Hipótesis para la ronda 4: K2-08 restringida a tokens sin historia previa (−19.6 % vs −7.2 % en los 18 con perp previo), con sizing por riesgo de squeeze.
- **"Reversión horaria genérica" que se disfraza de efecto de evento.** K3-13 (08:30 ET), K1-18 (reversión pre-settlement: el placebo a otras horas da igual), K4-05 (gap oráculo-spot: reversión intrahoraria) y K2-25 (específico del reloj, pero no rentable). Una sola señal de reversión de corto plazo explicaría varias fichas; vale testearla una vez y bien.
- **Vol clustering.** K1-07 es la única que sobrevive al control HAR. K2-09 y K1-21 (y el bruto de varias más) eran persistencia de vol o del nivel de funding. K3-05 confirma que el DVOL cae después del expiry mensual (−2.8 pp vs semanal, p<0.001), pero no deja carry operable.
- **Nivel de funding como factor dominante** en el bloque K1. Los derivados del funding (K1-01, K1-03, K1-19, K1-20, K1-21, K3-24) no agregan información, salvo efectos chicos (K3-24).

## 4. Limitaciones que hay que leer con la tabla

- **Sharpe por trade (†)** en `t5.panel_event`, `_t3.pooled_event` y `t1lib.multi_event_study`: media/desvío × √(trades/año), sobre CAR log, sin funding y sin netear solapes. Solo K2-08 tiene un Sharpe por tiempo conciliado (1.46). El arreglo queda para la ronda 4.
- **Retornos log vs simple:** los CAR de eventos son logarítmicos. En caídas grandes exageran lo que gana un short (K2-08: log −22.3 %, simple −15.9 %).
- **Hyperliquid (K1-15, K1-25):** PROXY top-N con un snapshot único del leaderboard, bajado el 2026-10-28 a las 16:34Z (16.5 h después del corte). Universo elegido por estado actual: sesgo de supervivencia.
- **K2-09:** cobertura parcial. Las etiquetas de dawsbot cubren 7 exchanges, sin Binance ni Bybit; el rol cold/hot es heurístico. Con las etiquetas oficiales Cold/Hot, T3 encontró solo 39 transferencias.
- **K2-02:** costo de 0.08 % RT optimista para MEXC/Gate (0.2–0.4 %). Sesgo de supervivencia: solo pares todavía listados en los venues alternos.
- **K2-04:** sin el corte de datos, el último día de la serie Coinbase–Binance inflaba el placebo (p 0.845). Con el corte, p=0.151. Vale la versión con corte.
- **PROXY curados a mano:** K2-17 (8 airdrops, 6 usables, fechas de anuncio verificadas), K4-01/K4-04 (top-N de prestatarios / DeficitCreated) y K1-15/K1-25 (top-N de wallets).
- **K2-18:** `acceptanceDateTime` de EDGAR se usa como instante público. La variante solo en horario hábil (06:00–17:30 ET) confirma el null.
- **Ventana de datos corta:** K2-04 (≈7 semanas), K2-08 (2024–2026, un solo régimen de listados), K4-04 (DeficitCreated desde 2025-02).
- **Universos con sesgo de supervivencia** (tokens con par en Binance hoy): K2-07, K2-12, K2-23, K3-19, K4-17, entre otros. Todos están declarados en las notas de cada JSON.

## 5. Pendientes

| ID | Estado | Qué falta |
|---|---|---|
| **K2-11** | ⏳ (✅ provisional de T5) | Entrega de T5: P&L en el perp con funding, 0.16 % RT y slippage; arreglo del descarte silencioso en `t5/sources.binance_perp_debuts`; conteo de exclusiones por motivo. Después, la re-corrida independiente de R con los 5 criterios del TL (Bonferroni, exceso sobre el placebo emparejado por pump con p<0.05, OOS con el mismo signo y orden, P&L neto >0 en el perp, magnitud = exceso), más el contraste spot ≥14 d vs ≥30 d y el control por vol y retorno previos. Si falla 2, 3 o 4, queda 🟡. |
| **K1-08, K3-01** | ⏳ Tardis | Cuota compartida de datasets.tardis.dev agotada (HTTP 429, "data transfer limit"). Segundo pase en un PR aparte. Las re-pruebas de K1-04/K1-05 con liquidaciones de Tardis van en el mismo pase. |

## 6. Uso de recursos

- **BigQuery:** 240.18 GB de 1 TB. Casi todo es la consulta de K2-09 (T2 para T5, 237.2 GB); T3 usó 2.35 GB y el resto son consultas chicas. La re-corrida final salió de caché, con 0 GB facturados. Ledger en `~/.cache/opentrading-research/bq-ledger.csv`.
- **Compras:** ninguna. Se relevaron precios (Coinglass, Tardis) sin comprar.
- **Fuentes bloqueadas:** Tardis (429 por cuota), CoinMarketCal (requiere API key, K2-14), The Graph decentralized (API key), CourtListener (401), Tally (key).
- **Secretos:** solo por variables de entorno (`SEC_USER_AGENT` de EDGAR). No aparecen en el árbol, en la caché ni en los JSON.

## 7. Lecciones de método

1. **Suerte de la fase 0.** El IC no solapado con una sola fase de muestreo puede salir significativo por azar. K1-17 (ETH fase 0 −0.12 contra una media de 72 fases +0.005) y K4-02 obligaron a exigir `phase_ok` (todas las fases con el mismo signo).
2. **Look-ahead point-in-time en los loaders.** GMX fechaba por el inicio del bucket (+1 h de adelanto) y crt.sh por `not_before`, que puede estar antedatado hasta 48 h (`ANTEDATE_LAG=2D`). El instante público hay que auditarlo fuente por fuente.
3. **Una reversión genérica se disfraza de efecto de evento** (K3-13, K4-05, K1-18). El placebo en horas o días sin evento es el control que lo distingue.
4. **Vol clustering:** toda señal sobre magnitud necesita control HAR (|r| pasado 1D/7D/30D). Sin él, K2-09 parecía una señal.
5. **Placebo correcto.** El mismo token maduro no controla el efecto "listado nuevo": hay que comparar contra otros listados contemporáneos (K2-08, K2-02). Mezclar estratos sin aviso en el placebo daba p falsos (arreglo `3fab34b`).
6. **Dilución y definición del Sharpe.** El P&L sobre toda la serie diluía señales parciales: K4-17 pasó de 0.45 a 0.60 con la ventana del período con señal. El Sharpe por trade sobreestima cuando los trades se solapan o el funding va en contra.
7. **Anclas duplicadas.** Los anuncios repetidos en el mismo instante o en la misma vela inflaban n. La deduplicación por vela llevó K2-03 de 38 a 33.
8. **Fechado de la fuente frente a la operación.** Grayscale anuncia los rebalanceos después de ejecutarlos (K3-19, K2-12): la ventana de la ficha no era operable. El déficit de Aave del exploit de KelpDAO se registró on-chain 2.5 semanas después de la noticia (K4-04).
9. **Un efecto mecánico no es una señal** (K4-06).
10. **DATA-GATED solo después de intentar un PROXY.** Varias fichas que parecían bloqueadas se pudieron testear con un proxy declarado (K4-01, K4-04, K1-15, K2-17, K2-09).
11. **Fallas silenciosas.** Un 429 del CMS de Binance descartaba eventos sin aviso (K2-03 dio 32 en vez de 33). Los loaders tienen que fallar con error y los tests tienen que contrastar n contra el total de la fuente.
12. **Reproducibilidad.** Las series vivas cambian la p entre corridas (K3-12 0.157 → 0.158; K2-04 0.845 → 0.151). Con el corte fijo (`OT_DATA_END`) y los snapshots fechados, dos pasadas dan resultados idénticos bit a bit.
13. **Coordinación.** Las réplicas movidas con `git mv` borraban los oficiales de otros testers en los merges, y hubo trabajo duplicado después de reasignaciones (K2-06, K2-09, K2-10, K2-16). Conviene verificar `git status | grep '^D '` en cada integración y confirmar quién tiene cada ficha antes de reasignar.
