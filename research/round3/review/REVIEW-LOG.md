# Ronda 3 — registro de revisión (R)

Estado de auditoría por hipótesis. Fuente para `results/SUMMARY.md`.
Re-corridas independientes en `review/<ID>_rerun.py`: no importan el harness, leen los
parquet crudos de `~/.cache/opentrading-research/data` y reimplementan fechado, retorno
forward, IC no solapado, permutación y OOS.

Muestra del 10 % de REFUTADA: se sortea con `numpy.random.default_rng(20261028)` sobre la
lista ordenada de IDs REFUTADA cuando estén todas; K3-07 y K3-12 se re-corrieron igual
porque validan el harness.

Estados: `aceptada` · `aceptada con notas` · `pendiente de corrección` · `re-corrida`.

| id | tester | commit | veredicto | revisión | re-corrida | notas |
|---|---|---|---|---|---|---|
| K3-07 | H | 3bf0830 → 7e84bcb | ❌ REFUTADA | aceptada con notas | sí: IC no solap 7D −0.058 (p 0.24–0.29, n=407); OOS +0.05; con +7 días de retraso −0.061 | Fechado COT verificado contra PR 7864-19 (2018-19) y la tabla del 9-dic-2025; feriados y +1 día solo retrasan. El greedy no solapado descarta el reporte siguiente a cada publicación corrida a lunes (420→380 obs): conservador, no cambia el signo. P&L sin `max_age`: mantenía la posición 6 semanas durante el cierre 2018-19; corregido en 7e84bcb con `hold="10D"` (Sharpe 0.21→0.20, checks y veredicto idénticos, verificado). Cerrada por el TL. |
| K3-12 | H | 3bf0830 | ❌ REFUTADA | aceptada con notas | sí: mismas 72 reuniones, CAR +0.647 % vs placebo +0.06 % (p bilateral 0.11–0.16); OOS +0.05 %; sin 2020 CAR +0.22 % (p=0.66) | Calendario FOMC cotejado reunión por reunión (2017-09 → 2026-09, excluye 18-mar-2020 cancelada, DST correcto). El close 1h indexado por fin de vela es anterior al statement. CAR/vol p=0.046 sin ajustar; con Bonferroni ×4 = 0.19. El efecto bruto lo explica 2020 (7 reuniones). Cerrada por el TL. |

## Auditorías del harness

| commit | cambio | resultado |
|---|---|---|
| 3bf0830 | harness base (causalidad, batería, P&L, event-study) | OK: sin fugas en asof/forward_return/decision_times/funding/placebo |
| a7a36e3 | `n_effective` + tope por defecto de posiciones viejas | retenido: tope 1.5×mediana anulaba los lunes en señales de días hábiles (exposición 0.853) |
| 42997e3 | piso de 1 barra + `max_age_default` | retenido: seguía sin el término p95 |
| 0129f00 | `limit = max(1.5×mediana, 1.1×p95, 1 barra)` | **OK**. Suite 33/33. Días hábiles: tope 3.3D, exposición 0.997 (on_update y each_bar; las 4 anuladas son posteriores al último dato). Semanal con hueco de 6 semanas: tope 10.5D, P&L plano dentro del hueco. COT real sin hold: tope 11D, P&L plano en ene-2019. K3-07/K3-12: solo cambian git_commit y generated_at. |
