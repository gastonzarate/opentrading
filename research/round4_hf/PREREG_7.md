# Pre-registro ronda 7 HF (T-19) · ideas ya probadas re-corridas con costo maker medido

Fecha 2026-11-29, @quant. Escrito y commiteado **antes** de correr `run_round7.py`.

## 1. Costo (medido antes de este pre-registro, `maker_cost.py` → `out/maker_cost.json`)
aggTrades Binance USD-M, 6 pares × 8 días (2023-06 a 2026-05, antes del OOS), decisión cada 5 min, ambos lados,
12.624 decisiones. VIP 0: maker 0,020%, taker 0,050% (500-5.000 USD no llegan a VIP 1; sin descuento BNB).
Política declarada: post-only al mejor precio propio, espera 5 min, si no se llena se persigue con taker.
Llenado conservador (solo si el precio atraviesa el límite: estamos al fondo de la cola).
Medido, una pata, contra el mid en el momento de decidir: **0,036%** (llenado 91%; llenados 0,017%, perseguidos 0,227%).
Como toda señal se ejecuta (llenada o perseguida), la selección adversa ya está dentro de ese número.
Taker medido: 0,053% por pata (medio spread 0,003% + 0,050%) → 0,106% RT, contra 0,14% del CRITERIO.

Costos que se usan (ida y vuelta, más funding real):
- central **0,075%** (2 × 0,036% redondeado hacia arriba);
- estrés 0,106% (taker medido, equivale a no llenarse nunca);
- ×2 del central, 0,15% (fila "costos ×2" de CRITERIO).

## 2. Lista (regla fijada antes de mirar resultados nuevos)
Hipótesis propias de las rondas 4-6 HF cuya mejor variante IS tenía **bruto > 0** y **neto con 0,14% < 0,10%/trade**
(no pagaban taker con margen). Según `out/*_best_trades.csv` y `results_6.json`:

| id | bruto/trade IS | neto 0,14% | grilla |
|---|---|---|---|
| H6 | +0,025% | −0,115% | 4 |
| H7 | +0,036% | −0,101% | 18 |
| H8 | +0,186% | +0,045% | 9 |
| H9 | +0,122% | −0,023% | 4 |
| H11 | +0,096% | −0,047% | 6 |
| R6d | +0,21% | +0,07% | 1 |

Fuera por la regla: H1 (neto 0,137%), H14 (0,113%), H1b/H1m/H3/H3b/H12/H15/H18 (ya pagaban taker), las de bruto ≤ 0.
Las ideas de la ronda 3 (@investigacion) no entran: no son mías y sus series no están publicadas.

Se re-corren **las grillas completas** (mismos parámetros, sin agregar ninguno): 42 variantes.
**N bruto acumulado: 430 + 42 = 472.**

## 3. Evaluación (CRITERIO v2.1, sin cambios salvo el costo)
IS 2020-01-01 a 2026-05-31; el OOS (desde 2026-06-01) no se mira. Mejor variante de cada grilla por Sharpe IS
(diario, √365), y walk-forward 730/182 encadenado desde 2022-01-01, re-eligiendo en la grilla, cortado en el fin del IS.
Candidata solo si, con 0,075% RT: ≥ 100 trades IS; PnL IS > 0; mitades > 0; WF Sharpe ≥ 0,5 y PnL > 0;
PnL ≥ 0 con 0,15%; neto/trade ≥ 3 × 0,075% (regla de la ficha; si no, "débil");
DSR (`research/validation/dsr.py`) ≥ 0,90 con N = 472. Se reporta también con 0,106%.
Además se reporta el DSR con el N efectivo de referencia de las HF (43) como dato, no como criterio.

Aviso: el CRITERIO fija 0,14% RT; una candidata que pase solo con costo maker necesita que @validacion acepte
este costo y que @ejecucion opere con post-only + persecución a 5 min.
