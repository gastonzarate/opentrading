# Criterio de "estrategia validada" (@validacion) — v2.1, 2026-11-29 (v2.1: validación por prueba en adelante, §5; v2: regla completa del DSR, §2.1; v1.1: σ de muestreo)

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
| Costos realistas (taker 0,05%×2 + slippage 0,02%×2 = **0,14% ida y vuelta**) + funding | PnL neto > 0 en ciclo completo |
| Fuera de muestra verdadero (datos posteriores a la fecha en que se fijaron los parámetros) | PnL neto > 0 y Sharpe ≥ 0,5 si hay ≥ 30 trades; si hay menos, como máximo "necesita más datos" |
| Mitades H1/H2 | PnL neto > 0 en las dos |
| Walk-forward (re-elige parámetros en 730 d, opera 182 d, encadenado) | Sharpe ≥ 0,5 y PnL > 0 |
| Costos ×2 (0,28% RT) | PnL neto ≥ 0 |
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
