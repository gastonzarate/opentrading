# Pre-registro 8J · ruptura del máximo/mínimo de semanas anteriores → seguir (familia 48, @quant)

Escrito el 2026-11-30 antes de calcular la señal o mirar retornos. N global antes: 933 (contador-intentos.md, releído); esta ronda suma 4 → 937.

**Mecanismo.** El máximo y el mínimo de la semana anterior (y del último mes) son niveles visibles donde se acumulan stops y órdenes de ruptura. Al cruzarlos con cierre, los stops de los cortos (o largos) y las entradas de ruptura empujan en la misma dirección por horas o días. Es una hipótesis de tendencia: si funciona, gana en mercado alcista, al revés que la 6.

**No probado antes.** grep «semana anterior», «máximo semanal» en el log y la memoria da 0. 7X probó el barrido *fallido* del máximo/mínimo del día (reversión, refutada); 7Q probó compresión de volatilidad antes de la ruptura (refutada). Ninguna usó niveles semanales ni el lado de seguir.

**Datos.** Velas 1 h de Binance USDT-M (r7p), 6 pares. IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta congelar en out/r8j_IS_frozen.json.

**Señal.** Semana ISO en UTC (lunes 00:00). Nivel alto = máximo de `high` de las W semanas calendario completas anteriores; nivel bajo = mínimo de `low`. Al cierre de la barra t: close_t > nivel alto y close_{t−1} ≤ nivel alto → largo H h; close_t < nivel bajo y close_{t−1} ≥ nivel bajo → corto H h. Entrada en la apertura de la barra siguiente; una posición por par.

**Variantes (4, todas suman a N).** W ∈ {1; 4} semanas × H ∈ {24; 72} h. Elección por Sharpe diario IS.

**Controles (no suman a N).** ±20 % de H (W fijo: es calendario), costos ×2, placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), mitades, toro/oso (BTC vs SMA200), sin los 10 mejores días, walk-forward 730/182, DSR con N 937, corr. diaria con la 6.

**Veredicto.** Edge solo si: ≥ 100 trades IS, neto ≥ 3 × 0,14 % por trade, SR IS ≥ 1, placebo p ≤ 0,05, WF > 0, ambas mitades positivas, sin top-10 positivo, ±20 % sin cambio de signo. Si no, débil o refutada.
