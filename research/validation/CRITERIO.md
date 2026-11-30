# Criterio de "estrategia validada" (@validacion) — v2.5, 2026-11-30 (v2.5: cartera 7E por forward, §10; v2.3: costo por operación y costo maker, §9; v2.2: piloto real chico, §7; v2.1: validación por prueba en adelante, §5; v2: regla completa del DSR, §2.1; v1.1: σ de muestreo)

Se aplica igual a todas las candidatas y a la estrategia 6 (línea base). El dictamen es uno de:
**aprobada** (pasa a paper con @ejecucion), **rechazada**, **necesita más datos**.

## 0. Reproducción (excluyente)
- Re-implementación propia desde el código de la estrategia (no se reusa el script de investigación).
- Datos públicos de Binance USDT-M mainnet, con fecha de descarga anotada.
- Si los números no se reproducen dentro de un margen razonable (Sharpe ±0,3 o mismo signo y orden
  de magnitud del PnL), **rechazada** hasta que se explique la diferencia.

## 1. Sin trampas de construcción (excluyente)
- Señal del día d con datos cerrados del día d; ejecución en la apertura de d+1. Nada de look-ahead en loaders.
- Stops con relleno consciente de gaps (si abre más allá del stop, se llena en la apertura).
- Sharpe sobre la serie **diaria de tiempo** (días sin posición = 0), anualizado √365. Nunca por trade.
- Muestras no solapadas para cualquier test estadístico de la señal; revisar todas las fases.
- Calendario 24/7: sin huecos de fines de semana ni días faltantes no explicados.

## 2. Umbrales para aprobar (todos)
| Prueba | Umbral |
|---|---|
| Costos realistas (taker 0,05%×2 + slippage 0,02%×2 = **0,14% ida y vuelta**) + funding; costo maker solo con §9 | PnL neto > 0 en ciclo completo |
| Fuera de muestra verdadero (datos posteriores a la fecha en que se fijaron los parámetros) | PnL neto > 0 y Sharpe ≥ 0,5 si hay ≥ 30 trades; si hay menos, como máximo "necesita más datos" |
| Mitades H1/H2 | PnL neto > 0 en las dos |
| Walk-forward (re-elige parámetros en 730 d, opera 182 d, encadenado) | Sharpe ≥ 0,5 y PnL > 0 |
| Costos ×2 (0,28% RT; con costo maker de §9, 2 × el costo usado) | PnL neto ≥ 0 |
| Sensibilidad ±20% en cada parámetro (uno a la vez) y grilla de umbrales 3×3 | ninguna celda cambia de signo; Sharpe de la peor ≥ 50% del central |
| Dependencia de pocos trades | ≥ 100 trades en la muestra total; PnL sin los 2 mejores trades > 0 |
| Múltiples pruebas | Deflated Sharpe (Bailey–López de Prado) ≥ 0,90, calculado como dice §2.1 con `dsr.py` |
| Regímenes (bull/bear por SMA200, terciles de vol, años) | se reporta siempre; si todo el PnL viene de un régimen, el dictamen lo dice y la frecuencia esperada se calcula en ese régimen |
| Correlación de retornos diarios con la 6 y con las aprobadas | se reporta; > 0,5 → no suma diversificación, se trata como variante, no como estrategia nueva |
| Operaciones/semana esperadas | se reporta (promedio y en el régimen actual) |

### 2.1 Cómo se calcula el Deflated Sharpe (v2, 2026-11-29)
Se fijó por método antes de recalcular ninguna candidata (commit de esta sección anterior a la tabla de T-11).
El umbral **DSR ≥ 0,90 no cambia**. Implementación de referencia: `research/validation/dsr.py`.

**Fórmula** (Bailey & López de Prado 2014, "The Deflated Sharpe Ratio", *J. Portfolio Management* 40(5)):
DSR = Φ( (SR̂ − SR₀)·√(T−1) / √(1 − γ₃·SR̂ + (γ₄−1)/4·SR̂²) ), con
SR₀ = σ_SR · [ (1−γ)·Φ⁻¹(1−1/N) + γ·Φ⁻¹(1−1/(N·e)) ], γ = 0,5772 (Euler–Mascheroni). Todo en unidades diarias.

**1. Qué cuenta como ensayo (N bruto).** Toda variante (hipótesis × combinación de parámetros) que se haya
backtesteado sobre datos que se solapan con el período IS de la candidata, de cualquier ronda, familia o
agente de la empresa. Entran **todas**: refutadas, débiles, las que murieron por costos y las de grilla que
nadie miró. Razón: el sesgo de selección lo produce haber mirado el resultado, no el motivo del descarte
(Bailey & López de Prado 2014 §3; López de Prado 2018, *Advances in Financial Machine Learning*, cap. 11–14:
"registrar todos los ensayos"). Una variante descartada por costos se evaluó con costos y perdió la
competencia por el máximo: es un ensayo. N nunca se reinicia por ronda.

**2. N efectivo (K).** Las variantes de una misma grilla son casi la misma apuesta; contarlas como
independientes sobreestima N. Se agrupan como en López de Prado & Lewis 2019 ("Detection of false investment
strategies using unsupervised learning methods", *Quantitative Finance* 19(9)) y López de Prado 2019
("A data science solution to the multiple-testing crisis in financial research", *J. Financial Data Science* 1(1)):
- serie diaria IS de cada variante, calendario completo, días sin posición = 0, mismos costos (0,14% RT + funding);
- correlación de Pearson ρ entre variantes; distancia d = √((1−ρ)/2);
- clustering jerárquico con enlace promedio, corte en d = 0,5 (equivale a ρ medio = 0,5, el mismo umbral que
  usamos para "no suma diversificación");
- variantes sin ninguna operación en IS forman 1 clúster entre todas;
- variantes sin serie diaria disponible cuentan como 1 clúster cada una (el agrupamiento no se presume, se mide).
- **N = K** (número de clústeres). Se reportan siempre N bruto y K. Simplificación respecto de López de Prado 2019:
  corte fijo en vez de ONC con silhouette, para que el resultado sea determinista y no se pueda afinar.

**3. σ del Sharpe entre ensayos.** No se mide sobre ningún conjunto de variantes. Se usa el error de muestreo del
Sharpe bajo la nula que el DSR contrasta (SR verdadero = 0 en los K ensayos): σ_SR = 1/√(T−1) diario
(≈ √(365/(T−1)) anual; Lo 2002, "The statistics of Sharpe ratios", *FAJ* 58(4), con SR = 0). Razón: Bailey &
López de Prado estiman V[SR̂ₙ] entre ensayos porque, bajo la nula, esa dispersión es puro azar. En nuestros
ensayos no lo es: las ideas que mueren por costos tienen SR verdadero negativo (ronda 4: media −0,83, σ 1,44);
inflan la dispersión pero no compiten por el máximo, y la fórmula, que centra la nula en 0, convierte ese
desvío en un máximo esperado de 3,8 anual. Con SR verdadero = 0 en todos se obtiene el máximo esperado por azar
más alto que la nula justifica. Como referencia sin peso se reporta σ entre los mejores de cada clúster.

**4. SR evaluado y T.** Sharpe diario IS de la variante elegida, sobre los T días IS del calendario (ceros
incluidos), con γ₃ (skew) y γ₄ (curtosis) de esa serie. Si una candidata solo tiene Sharpe por trade (†), no se
le puede calcular DSR: queda "necesita más datos" en esta prueba hasta tener su serie diaria.

**Ejemplo numérico** (T = 2.343 días, 2020-01-01 → 2026-05-31; σ_SR anual = 0,395):
| N | SR₀ anual (máximo por azar) | Sharpe IS para DSR 0,90 (sin skew/curtosis) |
|---|---|---|
| 20 | 0,75 | 1,26 |
| 40 | 0,86 | 1,37 |
| 137 | 1,04 | 1,55 |
| 501 | 1,21 | 1,71 |
Una candidata con Sharpe IS 1,10 da DSR 0,56 con N = 137 y 0,76 con K = 30: en ninguno de los dos casos pasa.
La v1 (σ = 1,44 entre variantes, N = 137) pedía ≈ 4,3.

**Qué cambió respecto de v1.1:** se define el conjunto de ensayos (toda la empresa, datos solapados, descartados
incluidos), el algoritmo de N efectivo deja de ser opcional y queda fijo, y el caso sin serie diaria tiene regla.

### 2.2 N de la empresa: registro oficial (v2.4, 2026-11-29, T-26)
Un solo número, que lleva @validacion. Cada ronda anota aquí cuánto suma **antes** de publicar su DSR; si dos rondas
corren en paralelo, cada una suma sobre el último N de esta tabla más lo que la otra ya pre-registró.

**Regla de conteo (desde T-11).** Base: N = 390 de T-11 (K = 26 de la ronda 4 + 342 ronda 3 + 22 familia de la 6).
Desde ahí cada variante nueva suma 1 (1 clúster por variante), tenga o no serie diaria. No se re-agrupa la empresa entera
en cada ronda: bajaría N, pero sería elegir el conteo después de ver resultados. Excepción única: una re-especificación de
una variante ya contada cuya serie diaria IS tiene **ρ ≥ 0,5 medida** con ella (mismo clúster por §2.1.2) no suma; sin ρ
medida, suma 1.

| paso | suma | N |
|---|---|---|
| T-11 (base) | — | 390 |
| Ronda 5 XS X1–X8 (T-9) | +32 | 422 |
| Ronda 5 HF (H19/H20/H21) | +3 | 425 |
| Ronda 6 HF R6a–R6e (T-16) | +5 | 430 |
| T-19 re-corrida maker (H6, H7, H8, H9, H11 grillas + R6d) | +42 | 472 |
| Ronda 7 R7a–R7g × L {7, 14} (T-20) | +14 | 486 |
| **Omitidas en la cadena hasta hoy:** ronda 4 FX extremos de funding (PR #27, 8 variantes, no entraron a las 137 de T-11 ni a T-14) | +8 | 494 |
| T-12 control de la precisión de z de X7 (pool 40, z en el universo; sin ρ medida) | +1 | 495 |
| R7f con OI = 0 como faltante (chequeo de datos de T-20; sin ρ medida) | +1 | **496** |
| No suman: X7 pool_fill y univ del §0 de @validacion (ρ 0,984 y 0,950 con X7, medidas) | 0 | 496 |

**N oficial = 496.** La próxima idea entra con N ≥ 497. Reemplaza al 472 de §9.4 y al 444 de ronda 7.
Varas que implica (T = 2.343, IS 2020-01-01 → 2026-05-31; `dsr.py`, `sr_required`):
| DSR v2 | Sharpe IS anual exigido |
|---|---|
| ≥ 0,50 (§5.1.3, entrar a paper) | **1,20** (= máximo por azar SR₀; no depende de skew ni curtosis) |
| ≥ 0,90 (aprobar por backtest) | 1,71 normal; 1,67–1,68 con skew 2–3,6 y curtosis 40–90 |
Con T = 2.530 (la 6): 1,16 y 1,65. Pasar de 472 a 496 sube la vara 0,006: ningún dictamen cambia por el conteo.

**σ del DSR.** Es siempre la de §2.1.3 (1/√(T−1) diario, 0,395 anual con T = 2.343), nunca el desvío entre variantes.
Ronda 7 usó σ = 0,71 (desvío entre variantes, regla v1) y por eso publicó DSR 0,026 para R7e; con §2.1.3 y N = 496,
R7e da **0,60** (Sharpe IS 1,29, skew 5,8, curtosis 125) y R7c 0,20, R7a 0,10, R7f y R7g 0,00. Eso no aprueba nada:
R7e pasa el filtro §5.1.3 pero le falta §0 (reproducción propia) y el resto de §5.1 antes de pedir cupo.

Reproducir:
```
~/.cache/opentrading_round4/venv/bin/python -c "import sys; sys.path.insert(0,'research/validation'); import dsr; print(dsr.sr_required(2343,496,p=0.5), dsr.sr_required(2343,496))"
# DSR de ronda 7: dsr.dsr(serie_IS, 496) sobre research/round7/out/daily_R7*.csv (rama research/r7-carry-bear), columna pnl, hasta 2026-05-31
```

## 3. Reglas de decisión
- Falla cualquier excluyente (0, 1) → **rechazada**.
- Pasa todo menos OOS verdadero por falta de trades → **necesita más datos** (se define cuántos días/trades faltan).
- Pasa todo → **aprobada para paper**. Validada de verdad = además 2 semanas de paper sin desvío grande (lo mide @ejecucion).
- Falla solo el DSR → no es "aprobada"; puede entrar a la prueba en adelante de §5 si cumple su elegibilidad (§5.1).
  En ese caso valida la prueba en adelante, no el backtest.

## 4. Reproducir
```
python research/validation/exploit6_audit.py            # usa caché en ~/.cache/opentrading_validation
python research/validation/exploit6_audit.py --refresh  # vuelve a bajar los datos
```
Salida: `research/validation/out/exploit6_audit.json`, `exploit6_daily_returns.csv`, `exploit6_trades.csv`.

Deflated Sharpe (§2.1):
```
python research/validation/dump_trials_round4.py   # series IS de las 137 variantes de la ronda 4
python research/validation/dsr.py --trials research/validation/out/trials_round4_is_daily.csv --out research/validation/out/n_efectivo_round4.json
```

## 5. Validación por prueba en adelante (paper) — v2.1, 2026-11-29
Fijada antes de que haya datos de paper que mirar (X7 y la 6 arrancan el 2026-11-29). Por método: los números
salen de las fórmulas de abajo y de `paper_prereg.json`; ninguno se eligió mirando una candidata.
Implementación: `research/validation/paper_test.py`. Pre-registro: `research/validation/paper_prereg.json`.

**Por qué existe.** Con N = 422 ensayos sobre el histórico (§2.1), el DSR pide Sharpe IS ≈ 1,67; ninguna candidata llega.
Los días de paper son datos que nadie miró: ahí no hay sesgo de selección del histórico, solo el de cuántas
candidatas ponemos en paper a la vez. La prueba contrasta SR verdadero = 0 sobre esos días.

### 5.1 Quién entra (elegibilidad, todas)
1. Pasa §0 (reproducida por @validacion) y §1.
2. Pasa todas las filas de §2 salvo el DSR (y salvo el OOS si ya se miró: entonces no cuenta como OOS).
   En particular walk-forward Sharpe ≥ 0,5.
3. DSR v2 (§2.1) ≥ 0,50: con lo que ya sabemos, es más probable que su Sharpe sea real que suerte.
4. ≥ 2 operaciones/semana esperadas en el régimen actual (si no dispara hoy, el paper no junta evidencia).
5. Correlación de retornos diarios < 0,5 con cada estrategia que ya está en paper (si no, es una variante:
   ocupa cupo sin aportar).
Orden de entrada: mayor DSR v2 primero. La 6 corre en paper desde antes de v2.1 como línea base: ocupa cupo y se
evalúa con la misma regla, aunque no cumple 5.1.3 (DSR 0,05).

### 5.2 Cupos y N de la prueba
- Máximo **3 candidatas en paper a la vez**; máximo **4 cupos en todo el período** hasta el plazo del objetivo
  (cada candidata que entra gasta un cupo aunque después se descarte; un cupo no se recupera).
- N = 4 cupos. Familia de pruebas con confianza 0,90 (la misma del DSR), corrección de Šidák:
  α_i = 1 − 0,90^(1/4) = 0,026 por candidata → **z_i = 1,94**.
- Abrir más cupos exige subir la versión de este documento antes de que entre la candidata nueva, y baja α_i para todas.

### 5.3 Duración mínima y umbral para aprobar
- Estadístico (PSR de Bailey & López de Prado 2012 contra SR* = 0), sobre la serie diaria de paper, calendario
  completo, días sin posición = 0, neto de comisiones, slippage y funding reales:
  z_paper = SR̂_d·√(T−1) / √(1 − γ₃·SR̂_d + (γ₄−1)/4·SR̂_d²).
- **Horizonte H (MinTRL)**, fijado al entrar y que no se mueve:
  H = 1 + (1 − γ₃·SR_p + (γ₄−1)/4·SR_p²)·(z_i / SR_p)² días, con SR_p = Sharpe diario planeado =
  min(walk-forward, OOS) del backtest y γ₃, γ₄ de su serie IS. Si el SR verdadero es SR_p, a los H días la prueba
  pasa con probabilidad ≈ 50%; H es un mínimo, no una garantía.
- **Aprobada** = T ≥ H días **y** z_paper ≥ 1,94 **y** PnL neto acumulado > 0 **y** sin desvío (§5.5).
  No hay aprobación anticipada: mirar cada semana y aprobar en la primera que cruce infla α.
- Al cumplir H sin z ≥ 1,94 → **rechazada** (no se extiende el plazo).
- Operaciones: se reportan las esperadas en H (ops/sem del backtest × H/7); menos de 100 operaciones en H → como
  máximo "necesita más datos" aunque z pase.

Tabla genérica (sin skew ni curtosis extra), semanas de paper:
| Sharpe verdadero anual | confianza 0,80 una cola (z 0,84) | 0,90 (z 1,28) | 0,90 con 4 cupos (z 1,94) |
|---|---|---|---|
| 0,5 | 148 | 343 | 788 |
| 1,0 | 37 | 86 | 197 |
| 1,5 | 17 | 38 | 88 |
| 2,0 | 9 | 22 | 50 |
| 3,0 | 4 | 10 | 22 |

### 5.4 Corte temprano (futilidad, vinculante)
Se mira cada semana desde el día 14. Se descarta antes si pasa cualquiera:
- lo observado es improbable bajo lo que prometía el backtest: z_fut = (media_paper − SR_p·σ_paper)/(σ_paper/√T) ≤ −2,33
  (p < 0,01 de que el backtest diga la verdad);
- drawdown en paper peor que 1,5 × el máximo drawdown del backtest IS;
- desvío de ejecución (§5.5).
Cortar por futilidad solo puede rechazar, nunca aprobar: no infla α.

### 5.5 Desvío máximo vs backtest (fidelidad de ejecución)
@ejecucion corre en paralelo el **backtest sombra**: el harness con los parámetros congelados sobre los mismos días
de paper. Se compara día a día (desde que la sombra tiene ≥ 20 operaciones):
| Medida | Aceptable |
|---|---|
| Correlación diaria paper vs sombra | ≥ 0,80 |
| PnL acumulado paper − sombra | dentro de ±max(0,5% del capital asignado, 25% del PnL de la sombra) |
| Operaciones paper vs sombra | diferencia ≤ 10% |
| Slippage medio por lado | ≤ 4 bps (2× lo supuesto en §2) |
Fuera de cualquiera → **rechazada por desvío** (se puede volver a pre-registrar tras arreglar la ejecución; gasta otro cupo).
Esto es lo que la definición de la empresa llama "2 semanas sin desvíos grandes": es necesario, no suficiente.

### 5.6 Datos de entrada y huecos
Log diario de @ejecucion en CSV (`date, pnl_paper, pnl_shadow, ops, ops_shadow[, slip_bps]`, contrato en
`paper_test.py`). Los días faltantes son huecos: se reportan, no se rellenan con 0, y no cuentan para T.

### 5.7 Resultado contra el plazo (2026-11-29)
El objetivo vence 2027-02-28 y pide 4 semanas en real: el paper tiene que terminar el 2027-01-31 = **64 días**.
| Candidata | SR_p | H (MinTRL) | ops en H | ops hasta 2027-01-31 | Sharpe que haría falta ver en 64 días |
|---|---|---|---|---|---|
| X7 | 1,06 | 1.160 días = 166 semanas (3,2 años) | ≈ 1.030 | ≈ 57 | 4,4 |
| 6 (línea base) | 0,52 | 4.842 días (13 años) | ≈ 260 | ≈ 3 | 4,8 |
**Con este método ninguna candidata actual puede quedar validada antes del plazo.** Ni con 1 solo cupo y confianza
0,80 alcanza: Sharpe 1 pide 37 semanas. En 9 semanas el paper solo puede detectar desvío de ejecución (§5.5) o
descartar por futilidad (§5.4); no puede confirmar un Sharpe ≈ 1. Cómo seguir es una decisión de la persona.

## 6. Reproducir §5
```
python research/validation/paper_test.py plan                       # MinTRL y tabla de §5.7 → out/paper_plan_v21.json
python research/validation/paper_test.py eval --id X7 --log <log_paper_X7.csv>
```
Python del venv de la ronda 4 (`~/.cache/opentrading_round4/venv`).

## 7. Piloto real chico: entrada, corte y salida — v2.2, 2026-11-29
Decisión de la persona en T-15 (opción A, `memory/decisiones/t-15-la-persona-eligio-a-piloto-real-chico-29-11-2026.md`):
monto chico (500 USD en total por defecto), tope de pérdida y corte automático. Fijada **antes de que haya candidatas**
(ninguna califica hoy: X7 cayó en T-12, la 6 es línea base, la ronda 6 dio 0). Los límites por estrategia se cargan
desde `research/validation/pilot_limits.json` (esquema y reglas de cálculo en ese archivo); @ejecucion los implementa.
El piloto **no valida** la estrategia: la validación estadística sigue siendo §5. El piloto mide si opera en real
como en el backtest y si la empresa puede cumplir la meta de 4 semanas.

### 7.1 Entrada a real (todas)
| # | Requisito | Umbral | Fuente |
|---|---|---|---|
| E1 | Prueba con datos completos | Backtest con el universo que incluye monedas deslistadas (data.binance.vision, como T-12) pasa todas las filas de §2 salvo el DSR, y además §5.1 (DSR v2 ≥ 0,50, walk-forward Sharpe ≥ 0,5, correlación < 0,5 con las que ya están en real). Si la estrategia solo opera BTC/ETH, E1 se cumple con el backtest normal | T-15 punto (1); §2, §5.1 |
| E2 | Semanas de paper | **N = 4 semanas** completas (lunes–domingo UTC) con los parámetros congelados, **y** ≥ 20 operaciones en el backtest sombra. Si a las 4 semanas hay < 20, se extiende por semanas hasta 6; si a las 6 sigue < 20, no entra | §5.5 (mínimo de 20 ops para medir desvío) |
| E3 | Camino de órdenes real | Al menos las **2 últimas semanas** de las N corren con el mismo código de envío de órdenes que usará real, contra Binance demo (`demo-fapi`). Un paper con llenado simulado (como X7 hoy) cuenta para E2 pero no para E3 | T-15 «sin fallas de ejecución» |
| E4 | Sin fallas de ejecución en las N semanas | 0 descuadres de posición vs sombra sin resolver al rebalanceo siguiente; 0 órdenes rechazadas sin reintento exitoso; huecos (días sin registro, §5.6) ≤ 1 día en total | §5.6; T-15 |
| E5 | Desvío vs backtest dentro de banda | Todas las medidas de §5.5 dentro de lo aceptable al cierre de la semana N: correlación diaria paper–sombra ≥ 0,80; PnL acumulado paper − sombra dentro de ±max(0,5% del capital, 25% del PnL de la sombra); operaciones con diferencia ≤ 10%; slippage medio ≤ 4 bps por lado | §5.5, `paper_prereg.json` → `deviation` |
| E6 | Sin señal de que va mal | Ninguna regla de futilidad de §5.4 disparada (z_fut > −2,33 y drawdown de paper < 1,5 × maxDD del backtest) | §5.4 |
| E7 | Calza en el capital | Con el capital asignado (§7.3), cada orden que daría la sombra a su tamaño mínimo (en X7: 8% del capital por pata) ≥ 1,5 × el mínimo nocional de Binance del símbolo (en el piloto puede tocar ese mínimo) | Binance `exchangeInfo` filtro `MIN_NOTIONAL` |
| E8 | Aprobación de gasto | Una `approval_request` spend_money propia por estrategia, con monto, duración, métrica y los umbrales de §7.2 copiados de `pilot_limits.json` | T-15 |

**Por qué 4 semanas y no 6.** (a) En semanas el paper no puede confirmar un Sharpe (§5.7: Sharpe 1 pide 37 semanas
aun con confianza 0,80), así que 2 semanas más no compran evidencia estadística. Lo que el paper sí mide es la
fidelidad de ejecución, y esa necesita ≥ 20 operaciones de la sombra (§5.5): a la frecuencia de la meta (5 ops/sem)
son 4 semanas, y E2 extiende hasta 6 si la estrategia dispara menos. (b) En 4 semanas la futilidad de §5.4 se mira en
los días 14, 21 y 28. (c) Plazo: la meta pide 4 semanas en real que terminen el 2027-02-28 (domingo), es decir real
desde el lunes 2027-02-01 a más tardar. Con N = 4 el último día para arrancar paper es el lunes **2027-01-04**; con
N = 6 sería el 2026-12-21. Elegir 4 da dos semanas más a @investigacion para encontrar candidatas. Implica una
frecuencia mínima de 20/6 = 3,3 ops/sem (más estricto que el 2 de §5.1.4).
Los días de paper ya acumulados cuentan si los parámetros y el código no cambiaron desde que empezaron.

### 7.2 Corte automático en real (por estrategia; lo ejecuta el bot, sin esperar a nadie)
Al disparar: cierra todo con órdenes reduce-only, apaga entradas nuevas y avisa a @ejecucion y @validacion.
Ningún corte se revierte solo.
| # | Corte | Umbral | Fuente | Después |
|---|---|---|---|---|
| C1 | Drawdown | Drawdown del capital de la estrategia (pico a valle, marcado a mercado, neto de costos y funding) > **1,5 × \|maxDD\|** del backtest de E1 a la misma escala de tamaño | T-15 (decisión de la persona); igual a §5.4 | Rechazada para el piloto: sale y gasta el cupo |
| C2 | Pérdida diaria | Pérdida del día UTC (realizada + no realizada) > **1,0 × \|peor día\|** del backtest de E1. Si la estrategia ya tiene un tope diario más estricto en su config, gana el más estricto (exploit_6: 5%, `config.py` de PR #22) | Peor día de ~7 años de backtest: perder más indica algo fuera del modelo | Pausa. Si la sombra perdió lo mismo ese día (diferencia dentro de la banda C3b), puede volver con una aprobación nueva; si no, es C3 |
| C3a | Slippage | Media por lado de las últimas 20 órdenes > **4 bps** | §5.5 (2× lo supuesto en §2) | Fuera hasta explicar la causa |
| C3b | PnL real vs sombra | \|PnL acumulado real − sombra\| > max(**0,5%** del capital asignado, **25%** del PnL de la sombra), desde que la sombra lleva ≥ 20 ops en real | §5.5 | Fuera hasta explicar la causa |
| C3c | Operaciones | Diferencia de operaciones real vs sombra > **10%** en las últimas 4 semanas (con ≥ 20 ops de sombra) | §5.5 | Fuera hasta explicar la causa |
| C3d | Estado | Descuadre de posición vs sombra sin resolver al rebalanceo siguiente, o el bot no puede confirmar su estado durante **2 ciclos** de su cadencia | §5.6; E4 | Cierra y queda fuera hasta explicar |
| C4 | Futilidad | z_fut ≤ **−2,33** sobre los días de real (desde el día 14, cada semana) | §5.4 | Rechazada para el piloto |
| C5 | Tope del piloto | Pérdida acumulada del piloto entero > **1,5 × \|maxDD\|** del backtest combinado de las estrategias en real con los pesos de §7.3 | T-15 aplicado al conjunto | Todo fuera; volver pide una decisión nueva de la persona |
Tope físico: cada estrategia opera en una subcuenta (o con margen aislado) fondeada solo con su asignación, con
apalancamiento ≤ la exposición bruta del backtest. La pérdida máxima posible es el monto aprobado.
Tras C3 se puede volver a real solo con 1 semana de paper limpia en el camino de órdenes real (E3–E5) y una aprobación
nueva. C1 y C4 no se reintentan en este piloto.

### 7.3 Reparto del capital entre estrategias
- Cada estrategia que entra a la vez recibe w_i ∝ 1/σ_i, con σ_i la volatilidad diaria de su backtest de E1
  (días sin posición = 0): todas aportan el mismo riesgo. No se pondera por Sharpe estimado: con DSR < 0,90 las
  diferencias de Sharpe no se distinguen del azar, y 1/N supera a los pesos optimizados fuera de muestra (DeMiguel,
  Garlappi & Uppal 2009, "Optimal versus naive diversification", *RFS* 22(5)). Inverso a la vol es 1/N en riesgo.
- Una sola estrategia: recibe todo el monto aprobado. Si E7 no se cumple con su peso, no entra (o la persona sube el monto).
- Los pesos se fijan al entrar y no se rebalancean entre estrategias: el PnL de cada una queda en su subcuenta y sus
  cortes se miden sobre su propio capital.
- Una estrategia que entra después no toma capital de las que ya están: trae su propio monto en su propia aprobación.
- Una estrategia cortada no reparte su capital entre las otras: vuelve a la cuenta principal.

### 7.4 Qué se mide en real y qué cuenta para la meta
**Registro diario por estrategia** (mismo CSV de §5.6 más columnas): `date, pnl_real, pnl_shadow, ops, ops_shadow,
slip_bps, fees, funding, equity, capital_asignado`. PnL neto = después de comisiones, slippage y funding reales,
marcado a mercado al cierre UTC. Reporte semanal de @ejecucion con los cortes de §7.2 y su distancia al umbral.

**Semana que cuenta para la meta de 4 semanas seguidas con PnL neto positivo:**
- Semana = lunes 00:00 a domingo 23:59:59 UTC. La primera semana parcial no cuenta.
- PnL de la semana = variación del equity del **piloto entero** (todas las estrategias en real), marcado a mercado,
  neto de costos y funding, sin depósitos ni retiros. Es la meta del objetivo («el bot opera con dinero real»), no la de una estrategia.
- Positiva = PnL neto > 0 USD.
- Cuenta solo si al menos una estrategia estuvo en real toda la semana, sin huecos > 24 h y sin intervención manual
  salvo los cortes automáticos. Una semana que no cuenta corta la racha igual que una negativa.
- Una semana con un corte cuenta con su PnL, aunque haya terminado fuera de mercado.
- Una semana sin operaciones da PnL 0: no es positiva.

**Lo que la meta no prueba.** Con Sharpe verdadero 0, la chance de 4 semanas positivas seguidas en una ventana dada
es 0,5⁴ = 6%; con Sharpe 1 es 9,5% y con Sharpe 2, 14% (P(semana > 0) = Φ(SR/√52)). Cumplirla no aprueba nada
(§5 sigue mandando) y no cumplirla no rechaza. Ojo con estrategias de baja frecuencia: la 6 tuvo semanas con PnL > 0
solo en 15% de las semanas de su backtest (la mayoría está plana), así que sola casi no puede cumplir la meta.

Ejemplo de umbrales (solo para mostrar el cálculo; ninguna de las dos califica hoy):
| | maxDD backtest | C1 (1,5×) | peor día | C2 | fuente |
|---|---|---|---|---|---|
| 6 (v6.2) | −28,1% | −42,1% | −5,3% | −5,0% (gana `config.py`) | `out/exploit6_daily_returns.csv` (`paper_prereg.json` anota −30,3%, de otra corrida) |
| X7 (pool, no la ficha de T-12) | −29,8% | −44,7% | −8,8% | −8,8% | `out/x7_repro_daily_univ.csv` |
Con 500 USD en una sola estrategia, C1 es una pérdida de ≈ 210–225 USD. Si la persona quiere un tope menor, se baja el
monto, no el multiplicador (bajar el multiplicador corta por ruido normal de la estrategia).

## 8. Reproducir §7
```
python research/validation/pilot_limits.py <serie_E1.csv> --col <columna> --id <id> [<otra.csv> --col <c> --id <id2>]
# maxDD, peor día, σ diaria, % semanas > 0, cortes C1/C2; con varias: pesos 1/σ y corte C5
```

## 9. Costo por operación: taker y maker — v2.3, 2026-11-29 (T-21)
Fuente: medición de T-19 (@quant, `research/round4_hf/maker_cost.py`, rama research/round4-hf, commits b69f41b/57e3fe7):
aggTrades de BTC, ETH, SOL, BNB, XRP, DOGE, 8 días fijados antes (2023-06 a 2026-05, antes del OOS), 12.624 decisiones,
VIP 0, 500–5.000 USD por orden. @validacion re-corrió el script sin cambios: salida idéntica.
Medido: taker 0,106% RT; post-only al mejor precio, 5 min, persecución taker, cola al fondo: 0,071% RT (91% llenado;
peor par DOGE 0,078% RT); frente de la cola 0,048% RT. Es una reconstrucción sin libro (bid/ask = último agresor).

### 9.1 Costo base del dictamen
- **Ejecución taker: sigue en 0,14% RT** + funding, y costos ×2 = 0,28%. No se baja a 0,106%: la medición es de 6 pares
  líquidos y a 5 min al azar; las candidatas operan pools más amplios (X7: top-15 con deslistados) y salen por stop en
  movimientos rápidos. El margen de 0,034% RT cubre eso y el error del modelo sin libro.
- **Ejecución post-only con persecución a 5 min: 0,075% RT** + funding, solo si se cumplen M1–M5 (9.2). Si no, 0,14%.
- Una candidata que pasa §2 solo con 0,075% y no cumple todavía M5 queda **"necesita más datos (maker)"**, no aprobada.
  Puede pedir cupo de paper (§5) para juntar la evidencia de M5, con la política de órdenes pre-registrada.

### 9.2 Condiciones para usar el costo maker en una estrategia (todas)
- M1. La política de órdenes es parte de la regla pre-registrada (post-only al mejor precio, espera 5 min, si no se llena
  persigue con taker; nunca "maker o nada": lo que no se llena es lo que se iba a favor, T-19). El backtest aplica el costo
  maker solo a las patas que van con esa política; stops, salidas forzadas y rebalanceos urgentes van a 0,14% RT (0,07%/pata).
- M2. Pares y tamaño dentro de lo medido: los 6 pares de T-19 y 500–5.000 USD por orden. Para otros pares, se mide el costo
  con el mismo método en esos pares (días fijados antes, fuera del OOS) y se usa max(medido, 0,075%).
- M3. Momento de la señal: si las órdenes caen en un horario o condición distinta a "cada 5 min al azar" (p. ej. 00:00 UTC,
  cerca del funding, tras un salto), se mide el costo sobre las marcas de tiempo de la señal en IS y se usa max(medido, 0,075%).
- M4. Retraso: el backtest modela que la pata entra hasta 5 min después de la señal (o muestra que ese retraso no cambia
  el bruto por trade en más de 10%).
- M5. Confirmación en paper (T-10/T-13, @ejecucion): con el mismo código de órdenes que real y ≥ 50 llenados de esa política,
  costo medido por pata (comisión + diferencia contra el mid al decidir, incluidas las persecuciones) ≤ 0,0375% y
  llenado ≥ 85%. Si el costo medido supera el supuesto, se recalcula el dictamen con max(medido, 0,075%) × 1 y × 2;
  si deja de pasar, sale de la lista (§5.4/§7.2 C3 siguen valiendo).
- H20 pata A (excepción ya aceptada, ronda 5 HF): usa su modelo de llenado con cola (δ 0,10%), porque está construido así;
  igual le aplican M2–M5. La pata B y las salidas van a 0,14%.

### 9.3 Estrés de costos ×2
Se mantiene sobre el costo usado: con maker, ×2 = **0,15% RT** ≥ 0. Eso equivale a exigir que la estrategia no pierda
aunque todo se ejecute como taker (0,14%). El piso de neto por trade de los pre-registros (3 × costo) pasa a 0,23% con
maker y sigue en 0,42% con taker.

### 9.4 Solo hacia adelante
- Aplica a dictámenes y pre-registros desde 2026-11-29. Lo ya refutado sigue refutado.
- Reabrir una idea con el costo maker pide una re-corrida pre-registrada (como `PREREG_7.md`) cuyas variantes suman al N del
  DSR. Las 42 de T-19 ya están sumadas. N de la empresa: ver §2.2 (**496** desde T-26; la próxima idea entra con N ≥ 497).
- El costo base taker se puede revisar (solo hacia adelante) cuando el paper tenga ≥ 50 llenados taker:
  base = max(medido en paper, 0,106%). Nunca se baja por lo que pasaría con un costo menor.

### 9.5 Reproducir
```
cd <worktree research/round4-hf>
~/.cache/opentrading_round4/venv/bin/python research/round4_hf/maker_cost.py   # -> out/maker_cost.json
# pooled.all.thr5: fill 0,912, 0,0356%/pata; taker 0,053%/pata; pairs.<par>.all.thr5 por par
```

## 10. Cartera 7E V1: forward en lugar de OOS sellado — v2.5, 2026-11-30 (T-47)
Fijada antes del primer día de forward (2026-12-01 00:00 UTC). Se aplica a 7E V1 (F1+E2+E3+D2+M7, pesos 1/5) tal como
quedó congelada en `research/round4_hf/FROZEN_7E_V1_forward.json` (commit e430825, rama research/round4-hf, en origin).
Números de abajo: `daily_7E_V1_IS.csv` (T 1.887, σ diaria 0,49 %, γ₃ 0,09, γ₄ 24, peor día −5,1 %, maxDD −10,5 %).

### 10.1 ¿Forward como sustituto del OOS sellado? Sí, con cuatro condiciones
**Por qué sí.** El sesgo de selección de 7E (miembros elegidos mirando su IS y su OOS) vive en los datos históricos:
nadie pudo elegir mirando días que todavía no existían. Los días posteriores al commit de congelado son el único OOS
limpio posible para esta cartera; el OOS 2026-06 → 2026-11 ya se usó para elegir miembros y no cuenta (se reporta sin peso).
**Lo que el forward no arregla.** No sube el DSR (0,78 < 0,90): por §3 la cartera no puede ser "aprobada" por backtest y
su único camino a validada es §5. El forward la evalúa; no corrige el Sharpe IS inflado.
Condiciones:
1. **Ocupa un cupo de §5.2** (el 3.º de 4; X7 y la 6 ya gastaron 2). Es un solo ensayo: la cartera se juzga en bloque.
2. **Nada se cambia mirando el forward**: ni pesos, ni sacar o agregar miembros, ni parámetros. Cualquier cambio reinicia
   el forward desde cero y gasta otro cupo. Si un miembro rompe por un bug de ejecución, se corrige sin tocar la regla y
   el día queda marcado en el log.
3. **Las otras filas de §2 se exigen igual** sobre la cartera, con mi reproducción propia (§0, §1) antes del día de decisión:
   costos ×2 (§9.3), ±20 % por parámetro de cada miembro, sin los 2 mejores trades, mitades, regímenes, correlación < 0,5
   con la 6 y con cada estrategia en paper (incluida F1 en observación, porque F1 es 1/5 de la cartera).
   Si alguna falla → rechazada, diga lo que diga el forward.
4. **Costo de F1**: se juzga con maker 0,075 % RT solo si F1 cumple §9.2 (≥ 50 llenados en paper) al día de decisión; si no,
   F1 entra a la serie juzgada con taker 0,14 % RT.

### 10.2 Muestra, métrica y umbrales
**Dos decisiones distintas:**
- **(A) Apta para piloto real (§7)** = lo que entra en el plazo. Reemplaza, para 7E, el OOS de E1.
- **(B) Validada estadísticamente (§5.3)** = no entra en el plazo. Con SR_p = 0,87 (Sharpe IS 1,73 con recorte del 50 %
  por múltiples pruebas, Harvey & Liu 2015 "Backtesting", *JPM* 42(1); no hay WF ni OOS limpio de la cartera para usar
  min(WF, OOS)), H = 1.830 días ≈ 8.000 operaciones. Aun creyendo el Sharpe IS 1,73, H = 478 días ≈ 2.100 operaciones.
  Los días de paper y de real cuentan para H mientras el congelado no cambie; se reporta el z cada mes, sin aprobar antes de H.

**Muestra mínima para (A): 200 operaciones** de la serie recomputada por @validacion (§10.3), **y** 4 semanas completas
lunes–domingo (E2 de §7.1). Se mira **una sola vez**: el primer domingo 23:59 UTC en que se cumplan las dos cosas, desde el
2027-01-03. A 31 ops/sem cae el **domingo 2027-01-17** (48 días, ≈ 213 ops); real desde el lunes 2027-01-18 deja 6 semanas
para la racha de 4. Si al domingo 2027-01-31 no llegó a 200 → **rechazada para el piloto**: la frecuencia prometida (31/sem)
no se cumple y la cartera no ayuda a la meta de 5 ops/sem. El momento de mirar depende del conteo de operaciones, no del PnL:
no infla α.
Por qué 200 en operaciones: §2 pide ≥ 100 trades y que el resultado no dependa de los 2 mejores; con 200 ops la prueba
"sin los 2 mejores" deja de ser trivial, y el costo y slippage medio por operación se miden con error chico. **El poder
estadístico lo dan los días, no las ops**: con el Sharpe anual dado, más operaciones por semana no acortan H.
Ojo con la composición: F1 aporta la mayoría de las ops; E2 (FOMC) y E3 (CPI) tendrán 1–2 eventos cada uno hasta enero.
El forward prueba la cartera, no a cada miembro; los miembros de eventos siguen con evidencia solo de IS.

**Umbrales de (A)**, todos, sobre la serie diaria recomputada (calendario completo, ceros incluidos, neto de costos y funding):
| # | Prueba | Umbral |
|---|---|---|
| A1 | PnL neto forward de la cartera | > 0 |
| A2 | Sharpe forward anual (√365) | ≥ 0,5 (la fila OOS de §2, literal) |
| A3 | Sin los 2 mejores trades del forward | PnL > 0 |
| A4 | Sin futilidad (§5.4), mirado cada domingo desde el día 14 | z_fut > −2,33 con SR_p = 1,73 y drawdown forward < 15,8 % (1,5 × 10,5 %) |
| A5 | Desvío de ejecución (§5.5) en el paper de @ejecucion vs la serie recomputada | dentro de banda, a nivel cartera y en cada miembro con ≥ 20 ops |
| A6 | Resto de §7.1 (E2–E8) | como en §7.1; E3 pide 2 semanas en el camino de órdenes real antes del día de decisión |
**Corte**: A4 o A5 fuera en cualquier domingo → rechazada en ese momento (solo rechaza, nunca aprueba). A1, A2 o A3 fuera
en el día de decisión → rechazada para el piloto; no se extiende ni se vuelve a mirar. Rechazada por (A) no detiene la
cuenta de (B) si la cartera sigue en paper sin cambios, pero no vuelve al piloto antes del plazo.
Cuenta para la meta como **1 estrategia**, no 5.

**Riesgo de pedir 48 días en vez de 100** (fórmula de PSR con γ₃/γ₄ de la serie IS):
| Sharpe verdadero anual | P(pasa A1+A2) a 48 días | a 100 días |
|---|---|---|
| 0 (todo era selección) | 43 % | 40 % |
| 0,87 (recorte 50 %) | 55 % | 58 % |
| 1,73 (el IS es real) | 67 % | 74 % |
En el IS, 34 % de las ventanas de 48 días tienen Sharpe < 0,5 y 31 % PnL < 0. **Ninguno de los dos plazos distingue una
cartera real de una sin ventaja**: 100 días casi no compran evidencia sobre 48 (43 → 40 %). Una cartera sin ventaja pasa
(A) ~4 de cada 10 veces. Lo que la protege en real no es la estadística sino el tope del piloto: C1 = 1,5 × maxDD ≈ 15,8 % del
capital asignado (≈ 79 USD sobre 500) y C2 = peor día 5,1 %. Pasar (A) significa "no contradice el backtest y se ejecuta
igual que la sombra", no "validada". Si la persona no acepta ese riesgo, la alternativa honesta es no llevar 7E a real antes
del 2027-02-28 y esperar a (B).

### 10.3 Cómo se verifica que el forward no se tocó
1. **Congelado previo**: commit e430825 con fecha < 2026-12-01T00:00Z, presente en `origin/research/round4-hf` (no se puede
   reescribir sin que se note). En cada mirada verifico `sha256` de cada archivo de `code_sha256` del JSON y que todo
   commit del log desciende de e430825.
2. **Log diario en git, solo agregar**: @quant agrega cada día UTC una fila a `research/round4_hf/forward/7E_V1_daily.csv`
   (`date, pnl_F1, pnl_E2, pnl_E3, pnl_D2, pnl_M7, pnl_V1, ops_<miembro>, inputs_sha256`) y las operaciones a
   `7E_V1_trades.csv` (miembro, par, lado, ts entrada/salida, precios, costo, funding), con push dentro de las 24 h del cierre.
   Verifico con `git log -p` que ningún commit modifica o borra filas anteriores; una corrección es una fila nueva
   `correccion` con su causa, nunca una edición.
3. **Entradas crudas archivadas**: el OI de Binance (M7) solo se puede bajar ~30 días hacia atrás y el DVOL (D2) viene de
   Deribit; @quant guarda cada día los crudos usados (o su sha256 y la fuente) y el calendario FOMC/CPI de dic–ene, fijado
   hoy a partir de las fechas publicadas por la Fed y el BLS.
4. **Recomputo propio, que es el que juzga**: corro el código congelado (sha256 verificado) sobre datos que bajo yo de
   Binance/Deribit, para los días del forward, cada domingo. Tolerancia: misma lista de trades (ts y lado) y |Δ PnL diario|
   ≤ 1 bp del capital por miembro. Fuera de eso el forward queda en pausa hasta explicar la diferencia; si la causa es un
   cambio de regla o de parámetro, se reinicia (condición 2 de §10.1).

### 10.4 Reproducir §10
```
cd <worktree research/round4-hf>
shasum -a 256 research/round4_hf/{hf_lib,run_round8,f1_shadow,r5a_run,r5a_fetch,r5c_run,r5c_fetch,r6c_run,r7e_run}.py research/round4_hf/PREREG_7E_ensemble.md
git merge-base --is-ancestor e430825 HEAD && git log -p -- research/round4_hf/forward/   # solo líneas "+"
# probabilidades de la tabla de §10.2: PSR con σ, γ₃, γ₄ de out/daily_7E_V1_IS.csv, umbral 0,5 y 0, T = 48 y 100
```
