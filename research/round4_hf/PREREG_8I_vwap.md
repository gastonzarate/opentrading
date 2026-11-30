# Pre-registro 8I · desvío del VWAP diario anclado → reversión (familia 46, @quant)

Escrito el 2026-11-30 antes de calcular la señal o mirar retornos. N global antes: 929 (contador-intentos.md); esta ronda suma 4 → 933.

**Mecanismo.** El VWAP del día es el precio de referencia de los ejecutores algorítmicos (órdenes grandes partidas a lo largo del día) y de los market makers que cubren inventario. Un desvío grande del precio respecto del VWAP del día, sin noticias, suele venir de flujo de impacto temporal que se deshace cuando los algoritmos vuelven a comprar o vender cerca del VWAP.

**No probado antes.** grep «VWAP» en el log da 0. Las rondas 4-5 probaron reversión tras movimientos extremos medidos en retornos de 1-4 barras, no la distancia a un ancla diaria por volumen.

**Datos.** Velas 1 h de Binance USDT-M (r7p), 6 pares. IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta congelar en out/r8i_IS_frozen.json.

**Señal.** VWAP_t = Σ(precio típico × quote_vol) / Σ quote_vol desde las 00:00 UTC hasta el cierre de la barra t (incluida). dev = log(close/VWAP). Escala = desvío estándar de los retornos de 1 h de las 720 barras previas × √(horas transcurridas desde 00:00 UTC). z = dev / escala. Solo desde la 4.ª hora del día (≥ 4 barras en el VWAP). z ≥ k → corto H h; z ≤ −k → largo H h. Entrada en la apertura de la barra siguiente; una posición por par.

**Variantes (4, todas suman a N).** k ∈ {2; 3} × H ∈ {4; 8} h. Se elige por Sharpe diario IS.

**Controles (no suman).** WF 730/182, ±20 % de k y H, costos ×2, mitades (2023-12-01), toro/oso, placebo de tiempo (50 corrimientos circulares 7-180 días), top-10 días, DSR con N 933 y N 4, corr. diaria con la 6.

**Veredicto.** Igual que 8H: refutada si neto ≤ 0, placebo p ≥ 0,10 o bruto < 3 × 0,14 %.
