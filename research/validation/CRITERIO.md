# Criterio de "estrategia validada" (@validacion) — v2, 2026-11-29 (v2: regla completa del DSR, §2.1; v1.1: σ de muestreo)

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
