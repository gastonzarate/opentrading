# Ronda 3 — registro de revisión (R)

Estado de auditoría por hipótesis. Fuente para `results/SUMMARY.md`.
Re-corridas independientes en `review/<ID>_rerun.py`: no importan el harness, leen los
parquet crudos de `~/.cache/opentrading-research/data` y reimplementan fechado, retorno
forward, IC no solapado, permutación y OOS.

Muestra del 10 % de REFUTADA: por bloque, `ceil(10 %)` IDs sorteados con `numpy.random.default_rng(20261028)`
sobre la lista ordenada del bloque (T2 → K1-16; T3 → K3-04, K3-16; script `sample_T2T3_rerun.py`); K3-07 y K3-12 se re-corrieron igual
porque validan el harness.

Estados: `aceptada` · `aceptada con notas` · `pendiente de corrección` · `re-corrida`.

| id | tester | commit | veredicto | revisión | re-corrida | notas |
|---|---|---|---|---|---|---|
| K3-07 | H | 3bf0830 → 7e84bcb | ❌ REFUTADA | aceptada con notas | sí: IC no solap 7D −0.058 (p 0.24–0.29, n=407); OOS +0.05; con +7 días de retraso −0.061 | Fechado COT verificado contra PR 7864-19 (2018-19) y la tabla del 9-dic-2025; feriados y +1 día solo retrasan. El greedy no solapado descarta el reporte siguiente a cada publicación corrida a lunes (420→380 obs): conservador, no cambia el signo. P&L sin `max_age`: mantenía la posición 6 semanas durante el cierre 2018-19; corregido en 7e84bcb con `hold="10D"` (Sharpe 0.21→0.20, checks y veredicto idénticos, verificado). Cerrada por el TL. |
| K3-12 | H | 3bf0830 | ❌ REFUTADA | aceptada con notas | sí: mismas 72 reuniones, CAR +0.647 % vs placebo +0.06 % (p bilateral 0.11–0.16); OOS +0.05 %; sin 2020 CAR +0.22 % (p=0.66) | Calendario FOMC cotejado reunión por reunión (2017-09 → 2026-09, excluye 18-mar-2020 cancelada, DST correcto). El close 1h indexado por fin de vela es anterior al statement. CAR/vol p=0.046 sin ajustar; con Bonferroni ×4 = 0.19. El efecto bruto lo explica 2020 (7 reuniones). Cerrada por el TL. |
| K1-17 | T2 | be274d6 | ❌ REFUTADA | aceptada con correcciones | sí (`K1-17_rerun.py`): BTC fase 0 −0.001; ETH fase 0 −0.119 (p=0.015) pero media de las 72 fases +0.005, rango [−0.12, +0.11], solo 1/72 fases ≤ −0.10 | La ETH “p=0.02, p_adj≈0.06, candidato a forward” es suerte de fase del greedy no solapado: retirar esa frase de notes. Loader GMX: `snapshotTimestamp` es el inicio de un bucket horario que se actualiza durante la hora → hasta 1 h de look-ahead; indexar en +1h. Con +1h no cambia (ETH −0.115). |
| K3-05 | T2 | be274d6 | ❌ REFUTADA | aceptada con notas | sí (`K3-05_dvol_rerun.py`): DVOL 0→24h mensual+trim −3.4 % vs semanal −0.6 % (diff −2.8 pp, p<0.001). Salto en la barra del expiry −1.3/−2.0 % vs semanal −0.86 % (diff −0.7 pp, p=0.0005); resto 1→24h mensual −2.1 % (t=−3.3) vs semanal +0.3 %. Rebote del finde +2.6 % igual en todos los viernes | Primaria (|ret| post) null limpio. Feature IV: ~¼ del exceso está en la barra del expiry (compatible con el roll de la interpolación); ~¾ es una caída posterior propia de los expiries mensuales, que no revierte más rápido que el rebote genérico del finde. Ni artefacto puro ni edge de precio: DVOL no es operable directo. |
| K1-16 | T2 | be274d6 | ❌ REFUTADA | aceptada | sí (muestra): IC fase 0 +0.017 p=0.53 n=1235 = T2; media de 24 fases +0.004 [−0.024, +0.024] | — |
| K1-23 | T2 | be274d6 | ❌ REFUTADA | aceptada con notas | no | Solo BTC/ETH (SOL sin índice histórico): limitación de cobertura. Primaria sin P&L (target de vol); la variante `stress_ret` sí lo tiene. |
| K3-02 | T2 | be274d6 | ❌ REFUTADA | aceptada | no | — |
| K3-25 | T2 | be274d6 | ❌ REFUTADA | aceptada | no | — |
| K3-13 | T3 | 4390750 → 9c76633 | ✅ EDGE (auto) → **🟡 DÉBIL-REAL** (decisión TL) | conciliada; cierre pendiente de 40107ac + K3-10 | sí (`K3-13_rerun.py`, calendario propio UNRATE/CPILFESL deduplicado = el de T3 salvo 1 fecha). Entrada en la barra siguiente (R+45m): fade de spikes >1.5σ en releases +0.46 %/trade, t=2.25, Sharpe 0.75, IC −0.18 (n=216, 80 spikes). Mismo procedimiento en 2148 días hábiles sin release a las 08:30 ET: +0.16 %/trade, t=0.90, IC −0.04 (258 spikes). Diferencia release−genérico: trade +0.31 pp p=0.35; IC de spikes −0.25 p=0.07. OOS desde 2023-02: IC −0.19, p=0.08. NFP IC −0.26 (t=2.4) vs CPI −0.13 (t=0.9) | La reversión no se distingue de la reversión genérica de spikes a las 08:30 ET con el n disponible → no EDGE (regla del TL). Calendario: CPIAUCNS trae una vintage espuria Tue 2026-09-01 (no es release; el de agosto sale 2026-09-11): deduplicar CPI a una fecha por mes. 2025 (cierre) correcto: CPI 10-24 y 12-18, NFP 11-20 y 12-16. |
| K3-04 | T3 | c02efdd | ❌ REFUTADA | aceptada | sí (muestra): IC +0.111 p=0.26 n=105, IS +0.21 / OOS −0.20 = T3 | Proxy BTC=F declarado. La caché de Yahoo guarda la sesión en curso (parcial) con available_at futuro: inocuo en backtest, descartarla en el loader. |
| K3-16 | T3 | c02efdd | ❌ REFUTADA (sin potencia) | aceptada con notas | sí (muestra): 6 días con flag = 2 colisiones; |ret| 3D 6.61 % vs 6.92 %, p=0.90 = T3 | Con 2 eventos no hay test: en SUMMARY se marca "REFUTADA por falta de potencia", no null limpio. |
| K3-10 | T3 | c02efdd | ❌ REFUTADA | aceptada con notas | no | `CME Globex Crypto` marca Good Friday cerrado en 2018-20 y 2022, pero con cierre temprano (10:15 CT) en 2021 y 2023-26; esos 5 huecos viernes→domingo quedan clasificados como fin de semana normal y fuera de los eventos. No cambia el veredicto (p=0.31). CME cripto pasa a 24/7 desde 2026-05-29: la lista de huecos no tiene eventos posteriores (correcto). |
| K3-19, K2-12 | T3 | c02efdd | ⛔ DATA-GATED | **objetada** | — | Falta una vía gratis obvia: los comunicados trimestrales de Grayscale (GlobeNewswire/nasdaq.com, “Announces Rebalancing of Funds for Qn”), con fecha, altas y bajas de GDLC/DEFG/GSC desde ~2021; también los de Nasdaq Crypto Index/Hashdex. Pendiente de decisión del TL. |
| K3-08, K3-09, K3-11, K3-14, K3-15, K3-17, K3-18, K3-20, K3-21, K3-22, K3-23 | T3 | c02efdd | ❌ REFUTADA | aceptadas | no | K3-11 y K3-22: significativas con signo invertido. K3-15: available_at jueves 16:30 ET (+1 día hábil si feriado), conservador. K3-21 con holdings reales (Wayback strategy.com). JSON con git_commit `57c515e-dirty`: el diff sin commitear era solo macro_cal + test, luego commiteado en c02efdd. |

## Auditorías del harness

| commit | cambio | resultado |
|---|---|---|
| 3bf0830 | harness base (causalidad, batería, P&L, event-study) | OK: sin fugas en asof/forward_return/decision_times/funding/placebo |
| a7a36e3 | `n_effective` + tope por defecto de posiciones viejas | retenido: tope 1.5×mediana anulaba los lunes en señales de días hábiles (exposición 0.853) |
| 42997e3 | piso de 1 barra + `max_age_default` | retenido: seguía sin el término p95 |
| 0129f00 | `limit = max(1.5×mediana, 1.1×p95, 1 barra)` | **OK**. Suite 33/33. Días hábiles: tope 3.3D, exposición 0.997 (on_update y each_bar; las 4 anuladas son posteriores al último dato). Semanal con hueco de 6 semanas: tope 10.5D, P&L plano dentro del hueco. COT real sin hold: tope 11D, P&L plano en ene-2019. K3-07/K3-12: solo cambian git_commit y generated_at. |
| be274d6 (T2) | loaders deribit/gmx/hyperliquid | deribit y hyperliquid OK (fin de barra / liquidación). **gmx: bug de fechado** (bucket indexado por inicio de hora). Hallazgo general: p_perm sale solo de la fase 0 del no solapado; con datos horarios y horizonte de días la fase decide (K1-17 ETH). |
| b79d412 (H) | `phase_ok` + todas las fases (≤200) | OK. K1-17 ETH real end-to-end: 72 fases, media +0.0054, phase_ok=False → REFUTADA. Faltan (no bloqueante): fases en la línea .md y test sintético end-to-end de ruido. |
| 40107ac (H) | phase {mean,min,max,n,n_total}, empate en cero, test e2e semilla 48, solo continuous, fases en .md | **OK**. Suite 39/39. K1-17 re-corrida con este harness (rama T2 mergeada): ETH fase 0 −0.119 p=0.020, phase μ=+0.0054 k=72/72, phase_ok=False; BTC phase_ok=False; .md muestra `fases μ=… k=72 ⚠`. K3-07 (1 fase) y K3-12 (evento, sin phase) sin cambios. |
| c02efdd (T3) | `tests/_t3.finalize(vol_type=True)` | **objetado**: convierte DÉBIL-REAL en EDGE sin P&L para hipótesis de vol. El protocolo exige P&L neto > 0 para EDGE. No se activó en ningún veredicto actual. |
