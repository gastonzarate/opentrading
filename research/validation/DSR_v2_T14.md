# T-14: DSR v2 de la ronda 5 (X7, X2) y lista corta para paper (CRITERIO v2.1 §5.1)

## DSR v2 (§2.1) de la ronda 5
Ensayos: N = 390 (T-11) + 32 de la ronda 5 = **422** (bruto 533). La ronda 5 publica solo la serie diaria de la
variante elegida de cada hipótesis, no las 32: por regla, cada variante sin serie cuenta como 1 clúster.
Series: `research/round5_xs/out/daily_X7.csv`, `daily_X2.csv` (rama `research/r5-xs-daily`, a75be41), IS 2020-01-01 → 2026-05-31, T = 2.343.

| Candidata | Sharpe IS | skew / curt | Máximo por azar SR₀ | Sharpe IS que exige | DSR v2 (N = 422) | WF Sharpe | OOS Sharpe (ya mirado) | corr. con la 6 |
|---|---|---|---|---|---|---|---|---|
| **X7** carry+momentum (L7 R1 k5) | 1,30 | 1,17 / 13,3 | 1,19 | 1,67 | **0,62** | 1,06 | 1,17 | 0,02 |
| **X2** momentum 7 d (L7 R1) | 0,62 | 1,07 / 13,7 | 1,19 | 1,67 | **0,07** | 0,77 | 1,18 | −0,02 |

Ninguna pasa 0,90. X7 es la candidata con DSR más alto de todas las rondas (antes: H1b 0,51).
Correlación diaria X7–X2: 0,72 en IS y 0,62 en OOS → X2 es una variante de X7, no suma diversificación.
(El 0,08 que reportó @investigacion para X7 usaba σ entre variantes con N = 287, la regla v1.)

## Lista corta para paper (§5.1, mismas condiciones para todas)
| Candidata | 5.1.2 resto de §2 (WF ≥ 0,5) | 5.1.3 DSR v2 ≥ 0,50 | 5.1.4 ≥ 2 ops/sem hoy | 5.1.5 corr < 0,5 | Resultado |
|---|---|---|---|---|---|
| **X7** | sí (WF 1,06; costos×2 +157%; mitades +80/+133; ±20% peor 0,87, sin cambio de signo; 1.768 trades) | 0,62 | 6,2 (OOS 6,7) | 0,02 con la 6 | **entra** (T-13). Falta: reproducción propia (§0) y que T-12 (con deslistados) no la baje de 5.1.2/5.1.3 |
| **6** (línea base) | WF no aplica (OOS 1 trade) | 0,05 | 0,38 | — | **ocupa cupo** por decisión previa (T-10); se evalúa igual |
| **H20** (@quant, ronda 5 HF: 0,5 H1m + 0,5 H19, solo BTC > SMA200) | sí según ficha (WF 1,25; costos×2 +97%; ±20% sin cambio de signo; 1.848 trades) | **0,75** (N = 425) | **0** hoy (BTC < SMA200); 10,1 en días alcistas | −0,01 con X7, 0,00 con la 6 | **en espera**: entra cuando cumpla 5.1.4 (se mira al cierre diario). Falta: reproducción propia (§0) y llenado maker realista. H con SR_p 1,20 (WF; OOS contaminado) = 670 días |
| X2 | sí (WF 0,77) | 0,07 | 5,9 | 0,72 con X7 | no (variante de X7, DSR bajo) |
| H1b | no (WF 0,37) | 0,51 | 0 (BTC < SMA200) | — | no |
| H1m | sí (WF 0,67) | 0,40 | 0 | — | no |
| H12 | WF 0,54 completo, 0,45 cortado | 0,31 | 5,5 | −0,04 | no |
| Ronda 3 (K3-13 0,23; K2-08 0,15; resto ≤ 0,05) | — | < 0,50 | — | — | no |
| K2-01 delisting | sin serie diaria (Sharpe solo por trade) | no calculable | ≈ 0,3 | — | no (no dispara lo suficiente) |

Cupos usados: 2 de 4 (X7 y la 6). H20 cumple todo menos 5.1.4 y queda primera en espera para el tercer cupo.
Ninguna otra candidata de las rondas 1–5 cumple §5.1. N del DSR con la ronda 5 HF: 390 + 32 (ronda 5 XS) + 3 = 425.

## Contra el plazo
Ver CRITERIO.md §5.7: X7 necesita H = 1.160 días (3,2 años) de paper para la confianza de la regla; hasta el
2027-01-31 hay 64 días. Ninguna candidata puede quedar validada por §5 antes del 2027-02-28.

## Reproducir
```
cd /Users/gaston/Documents/Code/opentrading/research/validation
~/.cache/opentrading_round4/venv/bin/python dsr_table_t14.py     # DSR X7/X2 y corr → out/dsr_v2_t14.json
~/.cache/opentrading_round4/venv/bin/python paper_test.py plan   # horizontes → out/paper_plan_v21.json
```
