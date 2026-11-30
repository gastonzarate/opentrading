# Pre-registro 8M · movimientos de 4 h con volumen alto → reversión (familia 51, @quant)

Escrito el 2026-11-30 18:30 CET antes de calcular la señal o mirar retornos. N global antes: 945 (contador-intentos.md, última fila 8L); esta ronda suma 4 → 949.

**Mecanismo.** Campbell, Grossman y Wang (1993) y Llorente et al. (2002): cuando un movimiento grande llega con volumen anormalmente alto, lo más probable es que lo empuje demanda de liquidez sin información (liquidaciones, cierre de riesgo, una orden grande); el que provee liquidez cobra una prima y el precio vuelve en las horas siguientes. Con volumen normal el mismo movimiento es más probablemente información y no revierte.

**No probado antes.** H1/H2 (ronda 4) revirtieron extremos de cada par sin condicionar al volumen; 7S usó el shock de volumen en horas tranquilas como señal de dirección, no la interacción retorno × volumen; 7O dividió los saltos por OI, A1/A2 por tamaño medio de trade, 8I por desvío del VWAP. grep «Campbell», «volumen alto», «Amihud» en signal-hypotheses.md, busqueda-continua.md y el manifiesto de 342 variantes de la ronda 3: 0 coincidencias (K1-04 «placebo-pico-volumen» y K2-03 son ventanas de evento, no esta regla).

**Datos.** Velas 1 h de Binance USDT-M (caché r7p), 6 pares (BTC, ETH, SOL, BNB, XRP, DOGE). IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir out/r8m_IS_frozen.json.

**Señal.** Solo en cierres de 00, 04, 08, 12, 16 y 20 UTC (barra de 1 h que termina a esa hora). R = log-retorno de 4 h; V = volumen de 4 h. z = R / σ(R) de los 180 valores previos de 4 h (30 días). Volumen alto = V ≥ percentil 80 de los 180 V previos. Si |z| ≥ k y el volumen es alto → posición contraria al movimiento (z > 0 corto, z < 0 largo), H horas. Entrada en la apertura de la barra siguiente; una posición por par.

**Variantes (4, todas suman a N).** k ∈ {2; 3} × H ∈ {8; 24} h; percentil de volumen fijo en 80. Elección por Sharpe diario IS.

**Controles (no suman a N).** ±20 % de H, costos ×2, placebo de tiempo (50 corrimientos circulares), mitades, toro/oso, sin los 10 mejores días, WF 730/182, DSR con N 949, corr. diaria con la 6. Diagnóstico (no suma, no elige): la misma regla con volumen bajo (V < percentil 80) para ver si el volumen separa algo.

**Veredicto.** Mismo umbral que 8J-8L: edge solo si bruto ≥ 3 × 0,14 % por trade, SR IS > 0, WF > 0, placebo p ≤ 0,05 y DSR ≥ 0,90; débil si gana en IS pero falla alguno; refutada si el bruto queda bajo el costo o el SR IS ≤ 0.
