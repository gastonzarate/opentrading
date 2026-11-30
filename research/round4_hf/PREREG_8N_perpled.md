# Pre-registro 8N · movimientos de 4 h liderados por el perp frente a liderados por el spot (familia 52, @quant)

Escrito el 2026-11-30 18:40 CET antes de calcular la señal o mirar retornos. N global antes: 949 (contador-intentos.md, fila 8M); esta ronda suma 4 → 953.

**Mecanismo.** Un movimiento grande hecho sobre todo en el perp (volumen del perp alto frente al del spot) es apalancamiento sin compra o venta real y se deshace cuando cierran esas posiciones; uno hecho con mucho volumen spot es demanda de tenencia y sigue. 8M mostró que el volumen total separa algo (volumen bajo pierde en las 4 variantes) sin llegar a edge; aquí se separa por composición del volumen.

**No probado antes.** M5 (5A) usó la diferencia del ratio taker comprador spot vs perp en 4 h sin condicionar a saltos (refutada); R6d el desbalance taker sin condición; 8M el volumen total. Ninguna usó la cuota de volumen del perp sobre spot+perp ni la condicionó a un movimiento extremo.

**Datos.** Velas 1 h de Binance USDT-M (caché r7p) y velas spot 15 m de Binance (caché r5a, desde 2021-01, volumen en unidades base), 6 pares. IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir out/r8n_IS_frozen.json.

**Señal.** En cierres de 00, 04, ..., 20 UTC. z = R4h / σ de los 180 valores previos de 4 h (igual que 8M). c = Vperp / (Vperp + Vspot) de esas 4 h; alto = c ≥ percentil 80 de sus 180 valores previos, bajo = c ≤ percentil 20. Si |z| ≥ k: c alto → contraria al movimiento; c bajo → a favor del movimiento; si no, nada. H horas, entrada en la apertura de la barra siguiente, una posición por par.

**Variantes (4, todas suman a N).** k ∈ {2; 3} × H ∈ {8; 24} h; percentiles fijos 80/20. Elección por Sharpe diario IS.

**Controles (no suman a N).** ±20 % de H, costos ×2, placebo de tiempo (50 corrimientos), mitades, toro/oso, sin los 10 mejores días, WF 730/182, DSR con N 953, corr. diaria con la 6; diagnóstico por pata (solo revertir c alto, solo seguir c bajo).

**Veredicto.** Mismo umbral que 8J-8M.
