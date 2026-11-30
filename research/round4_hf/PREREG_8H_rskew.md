# Pre-registro 8H · asimetría realizada intradía → reversión (familia 45, @quant)

Escrito el 2026-11-30 antes de calcular la señal o mirar retornos. N global antes: 897; esta ronda suma 4 → 901.

**Mecanismo.** Demanda de lotería: cuando los retornos recientes tienen cola derecha larga (asimetría realizada alta), los minoristas sobrepagan y el precio rinde menos después; con cola izquierda larga pasa lo contrario. Amaya, Christoffersen, Jacobs y Vasquez (2015, JFE) lo documentan en acciones con asimetría realizada intradía; en cripto se reporta en sección cruzada semanal. Aquí se prueba en serie de tiempo, por par.

**No probado antes.** El log no tiene asimetría, curtosis ni momentos superiores como señal (grep «skew», «asimetr», «kurt»: solo aparecen como diagnóstico de PnL). 7O usó saltos (tamaño, no forma de la distribución) y 7Q la compresión del rango.

**Datos.** Velas 1 h de Binance USDT-M de ~/.cache/opentrading_round4/r7p, 6 pares (BTC, ETH, SOL, BNB, XRP, DOGE), barras de decisión de 4 h. IS 2021-06-01 → 2026-05-31. OOS desde 2026-06-01 sellado: se abre solo después de congelar la variante en out/r8h_IS_frozen.json.

**Señal.** RSK = asimetría muestral de los últimos 72 retornos de 1 h, tomada al cierre de cada barra de 4 h. Umbral alto = cuantil 1−q de RSK en las 360 barras de 4 h previas (60 días, desplazado 1 barra); umbral bajo = cuantil q. RSK ≥ umbral alto → corto H horas; RSK ≤ umbral bajo → largo H horas. Entrada en la apertura de la barra siguiente, una posición por par.

**Variantes (4, todas cuentan en N).** q ∈ {0,05; 0,10} × H ∈ {24; 72} h. Se elige por Sharpe diario IS.

**Controles (no suman a N).** WF 730/182, ±20 % de q y H, costos ×2, mitades (corte 2023-12-01), toro/oso (BTC vs SMA200), placebo de tiempo (50 corrimientos circulares de 7-180 días), top-10 días, DSR con N 901 y con N de la ronda, correlación diaria con la 6.

**Veredicto.** Edge = criterio v1 (CRITERIO.md); débil = neto > 0 con alguno de WF, placebo p < 0,05 o DSR fallando; refutada = neto ≤ 0 o placebo p ≥ 0,10 o bruto < 3 × 0,14 %.
