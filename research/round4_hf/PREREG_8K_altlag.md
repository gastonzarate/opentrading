# Pre-registro 8K · rezago de alts frente a un impulso de BTC → alcanzar (familia 49, @quant)

Escrito el 2026-11-30 antes de calcular la señal o mirar retornos. N global antes: 937 (contador-intentos.md, releído tras la 8J); esta ronda suma 4 → 941.

**Mecanismo.** El precio se forma primero en BTC; los arbitrajistas y market makers ajustan las alts con retraso. Si BTC da un impulso grande en 15 m y una alt todavía no lo acompañó (en proporción a su beta), el hueco tiende a cerrarse en la hora siguiente.

**No probado antes.** grep «rezago», «BTC lidera» en el log y la cola: 0. X5 (6B) fue lead-lag del mismo par entre exchanges; la 8J y F1 son tendencia propia del par. Antes de correr: no es tendencia multi-semana (H ≤ 2 h), así que no se espera corr. con F1; se reporta igual.

**Datos.** Velas 15 m de Binance USDT-M (round4_data.pkl), BTC como líder; operadas ETH, SOL, BNB, XRP, DOGE. IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta congelar en out/r8k_IS_frozen.json.

**Señal.** r = log-retorno de la barra de 15 m. σ_BTC = desvío de r_BTC de las 2.880 barras previas (30 días); z = r_BTC / σ_BTC. β = cov(r_alt, r_BTC) / var(r_BTC) de las 2.880 barras previas. Si |z| ≥ k y la alt se movió en el sentido de BTC menos de la mitad de lo esperado (sign(r_BTC)·r_alt < 0,5·β·|r_BTC|) → entrar en la alt en el sentido de BTC, H h. Entrada en la apertura de la barra siguiente; una posición por par.

**Variantes (4, todas suman a N).** k ∈ {3; 4} × H ∈ {1; 2} h. Elección por Sharpe diario IS.

**Controles (no suman a N).** ±20 % de k y H, costos ×2, placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), mitades, toro/oso, sin los 10 mejores días, WF 730/182, DSR con N 941, corr. diaria con la 6 y con F1.

**Veredicto.** Edge solo si: ≥ 100 trades IS, neto ≥ 3 × 0,14 % por trade (si no, débil por costos), SR IS ≥ 1, placebo p ≤ 0,05, WF > 0, ambas mitades positivas, sin top-10 positivo, ±20 % sin cambio de signo.
