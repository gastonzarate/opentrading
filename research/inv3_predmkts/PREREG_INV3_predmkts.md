# Pre-registro · Investigación familia #3 · Mercados de predicción (Kalshi Fed) · PM1-PM2

Escrito el 2026-11-30 05:20 CET (04:20 UTC), antes de correr ningún backtest. Cola en memory/decisiones/busqueda-continua.md (Investigación 3).

## Qué ya se probó (no se repite)
- **6C (E1-E5, @quant)**: precio de BTC/alts en la ventana del evento (CPI, NFP, FOMC: salto de 30-60 min y deriva antes del CPI). No usó expectativas de tasa entre reuniones.
- **S4 (6D)**: flujos diarios de ETF. **7L/7M**: prima de Coinbase. Ninguna ronda (1-9, 5A-5C, 6B-6D, 7E-7M, Inv #2) usó mercados de predicción ni la curva de tasas esperada.
- Esta ronda es la primera que usa Kalshi; Polymarket queda fuera de esta tanda (ver «Descartes de diseño»).

## Datos (verificados el 2026-11-30, API pública sin clave)
- Kalshi, series FED (2021-07 → 2025-12) y KXFED (2026 →): por reunión, una escalera de mercados binarios «tasa superior de la Fed por encima de T % tras la reunión» (strike_type greater). Velas horarias por mercado (yes_bid / yes_ask, se emiten solo en horas con cambio: se rellenan hacia adelante). Fetch: `fetch_kalshi_fed.py`.
- Precio: BTCUSDT y ETHUSDT diario con funding, `~/.cache/opentrading_round5/allperps_daily.pkl` (hasta 2026-10-31).

## Señal
- Probabilidad de cada strike = punto medio (yes_bid + yes_ask)/2 del cierre de hora; se descarta un strike si el spread > 0,10.
- Tasa esperada de la próxima reunión E_t = T_min + 0,25 · Σ P(> T_i), con los strikes vivos ese día; el cambio ΔE se calcula solo sobre los strikes con cotización válida en ambas fechas (evita saltos por strikes nuevos).
- Se mide a las 23:00 UTC de cada día (última vela horaria cerrada antes del cierre diario de Binance), se opera al cierre diario 00:00 UTC.
- «Próxima reunión» = el evento con fecha de decisión (close_time) estrictamente posterior al día siguiente. Se excluyen el día de la decisión y el siguiente (zona de 6C).

## Mecanismo (por qué el mercado cripto reacciona tarde)
Las tasas esperadas las reprecian en minutos los operadores de tasas (futuros de fed funds); Kalshi las sigue en horas. El perp de cripto lo mueve flujo minorista apalancado que no mira la curva de tasas y absorbe el cambio de liquidez esperada en días, cuando llega por titulares y por el dólar. Un recorte esperado más probable (ΔE < 0) es más liquidez futura → sube BTC/ETH con retraso; un alza esperada, lo contrario.

## Convenciones (CRITERIO §5.1 y busqueda-continua)
- IS: desde el primer dato (2021-07) hasta 2026-05-31. OOS: 2026-06-01 → 2026-10-31, no se mira al elegir.
- Costos 0,14 % ida y vuelta + funding real. Cartera 1/2 BTC + 1/2 ETH, posición única (sin apilar: una señal nueva mientras hay posición abierta en la misma dirección extiende la salida; en dirección opuesta cierra y abre).
- Sharpe MTM diario √365. Veredicto: WF 730/182 Sharpe ≥ 0,7, OOS > 0, costos×2 > 0, ±20 % del umbral sin cambio de signo, sin los 10 mejores trades > 0, DSR v2 con N vigente.

## Hipótesis
**PM1 · Seguir la repreciación de 1 día.** ΔE (24 h) ≤ −k → largo; ≥ +k → corto; salida al cierre de t+H.
Variantes: k ∈ {2, 5} pb × H ∈ {1, 3} días → 4.

**PM2 · Seguir la deriva de 5 días.** ΔE (5 días, misma reunión) ≤ −k → largo; ≥ +k → corto; salida al cierre de t+H.
Variantes: k ∈ {5, 10} pb × H ∈ {3, 7} días → 4.

**Total: 8 reglas → N vigente 767 → 775** (corregido 04:16 UTC: @quant registró 7N en paralelo con 767; reglas sin cambio).
Robustez que no suma: ±20 % de k de cada elegida; placebo de 200 permutaciones de los días de señal (misma cantidad y dirección, fechas al azar en IS).

## Techo de frecuencia (declarado antes de correr)
Hay ~8 reuniones por año y la repreciación se concentra en días de datos (CPI, NFP, discursos). Estimación: PM1 k=2 pb ~1-2 señales/semana; k=5 pb ~0,5/semana. Si pasa, suma ≤ 1 op/semana: útil para el objetivo de 5+/sem solo combinada.

## Descartes de diseño (no suman a N)
- Mercados de precio de BTC de Kalshi (KXBTCD, horarios): siguen al spot de Binance (la información va de Binance a Kalshi) y la historia es corta (< 3 años de IS).
- Polymarket: los mercados cripto son eventos sueltos (aprobación de ETF, ventas de MicroStrategy), sin una serie continua que dé frecuencia; los de la Fed duplican a Kalshi con menos historia. Si PM1/PM2 muestran bruto > 0, se pre-registra una réplica con Polymarket como confirmación.

## Qué no se hace
- No se cambian reglas tras ver resultados; no se mira OOS al elegir; no se tocan código de ejecución ni configuración de producción.
