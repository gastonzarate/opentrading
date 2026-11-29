# T-11: Deflated Sharpe con la regla v2 (CRITERIO.md §2.1), aplicada igual a todas

Regla commiteada antes de calcular esta tabla: `e066857` (rama `research/validation-v2`).
Umbral DSR ≥ 0,90, sin cambios.

## Ensayos contados
| Conjunto | N bruto | Agrupamiento | Aporta a N |
|---|---|---|---|
| Ronda 4 (4, 4b, 4c), 2020-01-01 → 2026-05-31, T = 2.343 | 137 | clustering de series diarias IS (`dsr.py`) | **K = 26** |
| Ronda 3 (100 hipótesis, harness round3) | 342 | sin series diarias publicadas → bruto | 342 |
| Familia de la 6 (T-2/T-8) | 22 | sin series de las variantes → bruto | 22 |
| **Total (todas las muestras se solapan)** | **501** | | **N = 390** |

Reproducción de las 137 series: los Sharpe IS coinciden con `results*.json` de @quant en las 137 (diferencia 0,00).
σ del Sharpe entre las 137 variantes = 1,44 (lo que medía v1); entre los mejores de cada clúster = 1,78. Los dos
se reportan sin peso: la regla usa σ de muestreo bajo la nula (0,395 anual con T = 2.343).

Clústeres de la ronda 4 (26): las grillas se agrupan casi siempre dentro de su hipótesis; H2 se junta con parte
de H1, H3 con H3b; H1m (maker) y H1b (taker) quedan en clústeres distintos. Detalle: `out/n_efectivo_round4.json`.

## Tabla (N = 390 para todas)
| Candidata | T días IS | Sharpe IS | skew / curt | Máximo por azar SR₀ | Sharpe IS que exige | DSR | Ref. sin peso: DSR con K = 26 |
|---|---|---|---|---|---|---|---|
| **6** (v6.2, R-OR, línea base) | 2.530 | 0,53 | 2,1 / 38 | 1,13 | 1,59 | **0,05** | — |
| 6 / S1 sin dispersión (T-8) | 2.530 | 0,47 | n/d | 1,13 | 1,62 | 0,04 | — |
| 6 / S2 sin disp_z (T-8) | 2.530 | 0,47 | n/d | 1,13 | 1,62 | 0,04 | — |
| 6 / R-dz (T-2) | 2.530 | 0,39 | n/d | 1,13 | 1,62 | 0,03 | — |
| 6 / R-AND (T-8) | 2.530 | 0,32 | n/d | 1,13 | 1,62 | 0,02 | — |
| **H1b** (3,5σ, 24 h) | 2.343 | 1,19 | 3,6 / 90 | 1,18 | 1,64 | **0,51** | 0,86 |
| **H1m** (maker −0,3%) | 2.343 | 1,10 | 7,5 / 160 | 1,18 | 1,58 | **0,40** | 0,82 |
| **H12** (cascada, 24 h) | 2.343 | 0,95 | −4,1 / 185 | 1,18 | 1,86 | **0,31** | 0,63 |
| H1 (3,5σ, 8 h, long) | 2.343 | 0,36 | 0,8 / 51 | 1,18 | 1,69 | 0,02 | 0,14 |
| H3b | 2.343 | 0,44 | 18,5 / 657 | 1,18 | 1,56 | 0,01 | 0,13 |
| H15 (Donchian) | 2.343 | 0,29 | −1,3 / 31 | 1,18 | 1,72 | 0,01 | 0,10 |
| H14 (fin de semana) | 2.343 | 0,04 | −10,2 / 305 | 1,18 | 2,05 | 0,00 | 0,03 |
| Resto ronda 4 (H2–H11, H16, H18) | 2.343 | ≤ 0,40 | | 1,18 | 1,58–1,94 | ≤ 0,01 | ≤ 0,14 |
| K2-08 TGE (ronda 3) | 630 | 1,46 | n/d | 2,27 | 3,25 | 0,15 | — |
| K3-13 CPI/NFP (ronda 3) | 3.296 | 0,74 | n/d | 0,99 | 1,42 | 0,23 | — |
| K4-17 base-fee L1 (ronda 3) | 1.880 | 0,60 | n/d | 1,31 | 1,88 | 0,05 | — |
| K3-24 funding por slot (ronda 3) | 2.576 | 0,50 | n/d | 1,12 | 1,60 | 0,05 | — |
| K2-01 delisting (ronda 3) | — | 3,41† por trade | | | | sin DSR (no hay Sharpe por tiempo) | |
| K1-07 term-structure IV (ronda 3) | — | feature de vol, sin estrategia | | | | sin DSR | |
| K2-25 pre-settlement (ronda 3) | — | −3,75 | | | | no aplica | |

n/d: sin serie diaria; DSR con skew 0 y curtosis 3 (favorece a la candidata, porque todas las series medidas
tienen curtosis muy alta). Sharpe de ronda 3: "Sharpe neto por tiempo" de `research/round3/SUMMARY.md`.

## Resultado
- **Ninguna pasa** DSR ≥ 0,90 con la v2. No se abre ninguna validación completa.
- La regla v2 baja el Sharpe IS exigido de ≈ 4,3 (v1) a ≈ 1,6 para T ≈ 2.340: el umbral es alcanzable.
  Las más cerca son H1b (1,19 contra 1,64) y H1m (1,10 contra 1,58).
- Aun con el piso más favorable que la regla podría dar (K = 26, como si ronda 3 y la familia de la 6 no
  contaran), H1b da 0,86 y H1m 0,82: tampoco pasan. Publicar las series de ronda 3 bajaría N, pero no cambia el resultado.
- La 6 (línea base) da 0,05: su Sharpe IS de 0,53 está lejos del 1,59 que exige.
- Lectura para @investigacion / @quant: con N ≈ 400 hace falta Sharpe IS ≥ 1,6 diario neto (≈ 1,7 si la serie
  tiene la curtosis típica de estas señales). Cada 100 variantes nuevas suben el máximo por azar ≈ 0,05 si son
  independientes; las de una grilla correlacionada casi no suben K.

## Reproducir
```
cd /Users/gaston/Documents/Code/opentrading
python research/validation/dump_trials_round4.py          # 137 series IS (usa caché de ~/.cache/opentrading_round4)
cd research/validation && python dsr.py --trials out/trials_round4_is_daily.csv --out out/n_efectivo_round4.json
python dsr_table_t11.py                                    # out/dsr_v2_table.json
```
Python del venv de la ronda 4 (`~/.cache/opentrading_round4/venv`), necesita scipy.
