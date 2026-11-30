# Pre-registro 8L · reversión del residuo de 4 h de cada alt frente a BTC, cubierta (familia 50, @quant)

Escrito el 2026-11-30 antes de calcular la señal o mirar retornos. N global antes: 941 (tras la 8K); esta ronda suma 4 → 945.

**Mecanismo.** Un movimiento propio de una alt en 4 h (liquidaciones de ese par, una ballena, un rumor sin confirmar), separado de lo que explica BTC, viene de flujo de un solo par sin información sectorial y se deshace en las horas siguientes. La cobertura con β·BTC quita la exposición al mercado.

**No probado antes.** La «Moneda cross-sectional» de la sección 6 del log fue diaria por apiñamiento; 8E fue cuota de volumen de Upbit; 8K fue el rezago de 15 m en el sentido de BTC (seguir, no revertir el residuo). Las reversiones de las rondas 4-5 (H1, H2) fueron sobre el retorno bruto del par, sin quitar BTC. grep «residuo» en el log: solo usos estadísticos.

**Datos.** Velas 1 h de Binance USDT-M (r7p). Operadas ETH, SOL, BNB, XRP, DOGE; cobertura en BTC. IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta congelar en out/r8l_IS_frozen.json.

**Señal.** Solo en cierres de 00, 04, 08, 12, 16 y 20 UTC. R = log-retorno de 4 h. β = cov/var de retornos de 1 h alt vs BTC de las 720 barras previas. e = R_alt − β·R_BTC; z = e / σ(e) de los 180 valores previos de 4 h (30 días). z ≥ k → corto alt + largo β BTC; z ≤ −k → largo alt + corto β BTC; H h. Entrada en la apertura de la barra siguiente; una posición por alt. La pata BTC paga su 0,14 % × β y su funding.

**Variantes (4, todas suman a N).** k ∈ {2; 3} × H ∈ {4; 8} h. Elección por Sharpe diario IS.

**Controles (no suman a N).** ±20 % de k y H, costos ×2 (solo pata alt; se reporta), placebo de tiempo (50 corrimientos), mitades, toro/oso, sin los 10 mejores días, WF 730/182, DSR con N 945, corr. con la 6.

**Veredicto.** Mismo umbral que 8J/8K; el bruto de la cartera cubierta tiene que superar 3 × (0,14 % × (1 + β)).
