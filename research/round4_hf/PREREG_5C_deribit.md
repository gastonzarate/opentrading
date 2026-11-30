# Ronda 5C · opciones de Deribit (@quant, búsqueda continua, familia 2) — registro previo

Escrito el 2026-11-30 01:27 (Europe/Madrid), **antes de descargar o mirar los datos de opciones**.
Presupuesto fijo: 6 hipótesis × 4 variantes = **24 variantes nuevas**. Contador global 569 → **593**.
El DSR se calcula con N=593 y, como referencia, con N=24.

## Datos (gratuitos, API pública de Deribit)

| fuente | contenido | desde | resolución |
|---|---|---|---|
| `public/get_volatility_index_data` | DVOL BTC y ETH (IV 30 d implícita, estilo VIX) | 2021-03 | 1 h |
| `history.deribit.com public/get_last_trades_by_currency_and_time` (kind=option) | trades de opciones con IV, precio índice, lado agresor, instrumento | 2021-03 | muestra: hasta 1.000 trades en los últimos 30 min de cada hora |
| caché ronda 4 (`round4_data.pkl`) | klines perp 15 m y funding de Binance | 2020 | 15 m |

De los trades se derivan por hora, con delta Black-Scholes calculada con la IV del trade (r = 0):
- **ATM30**: IV mediana de trades con |delta| 0,40-0,60 y vencimiento 20-45 d.
- **RR25**: IV mediana de calls con delta 0,15-0,35 menos IV mediana de puts con delta −0,35 a −0,15, vencimiento 14-60 d.
- **TERM**: IV ATM (|delta| 0,40-0,60) con vencimiento 1-10 d menos ATM30.
- **FLOW**: (prima comprada agresora en calls − en puts) − (vendida en calls − en puts), en USD, por hora.
Hora sin trades suficientes (< 3 en el grupo) → valor faltante, se rellena con el último valor válido hasta 6 h; después, sin señal.

Sin datos gratuitos (no se prueban, no suman a N): open interest por strike histórico (gamma de dealers, max pain, pinning al vencimiento). Solo Tardis.dev.

## Reglas comunes (iguales a ronda 5A, `hf_lib.py`)

- Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M. BTC y ETH usan sus propias opciones; SOL, BNB, XRP y DOGE usan las de BTC (factor común de mercado).
- Decisión al cierre de la barra de 1 h con dato hasta ese cierre; entrada en el open de la barra siguiente; salida por tiempo. Un trade por par a la vez, 1/6 del capital por par.
- Costo 0,14 % ida y vuelta + funding cobrado dentro del trade.
- z-scores con ventana móvil causal de 30 días (720 barras de 1 h).
- **IS: 2021-04-01 → 2026-05-31. OOS: 2026-06-01 → hoy, sellado** hasta escribir `out/r5c_IS_frozen.json` con la variante elegida por Sharpe IS.
- Sharpe diario mark-to-market √365; filtros §5.1 de CRITERIO: ≥ 100 trades, neto/trade ≥ 3× costo, WF 730/182, ±20 % en el umbral, DSR ≥ 0,90. Veredictos edge / débil / refutada / sin datos con las mismas definiciones que 5A.

## Hipótesis (por qué el mercado reacciona tarde · variantes declaradas)

**D1 · Prima de volatilidad (VRP) extrema.** VRP = DVOL − volatilidad realizada 7 d anualizada del perp (1 h).
Por qué tarde: cuando la IV queda muy por encima de la realizada, los compradores de protección pagan un seguro caro tras una caída; quienes cubren con delta venden futuros y el miedo se disipa en días (prima de riesgo que se cobra con retraso). VRP muy negativa = complacencia antes de un shock.
Regla: z(VRP) ≥ k → long; z ≤ −k → short. Variantes: k {1,5; 2,0} × salida {24 h; 72 h} = 4.

**D2 · Shock de DVOL y reversión.** ΔDVOL en 24 h, z ≥ k.
Por qué tarde: los picos de IV coinciden con ventas forzadas y cobertura de dealers short gamma; al normalizarse la IV, el hedge se deshace y el precio rebota.
Regla: z(ΔDVOL 24 h) ≥ k → long. Sin rama short. Variantes: k {2,0; 2,5} × salida {24 h; 72 h} = 4.

**D3 · Skew 25-delta extremo (nivel).** z(RR25).
Por qué tarde: el skew refleja demanda de puts o calls de traders con convicción (Xing-Zhang-Zhao 2010: skew de puts empinado anticipa caídas) o, al revés, miedo excesivo que revierte. Mecanismo ambiguo: se declaran los dos signos.
Regla: z ≤ −k (puts caros) → short en «seguir», long en «contra»; simétrico para z ≥ k. Salida 24 h. Variantes: k {1,5; 2,0} × {seguir; contra} = 4.

**D4 · Cambio de skew (flujo informado).** ΔRR25 en 24 h, z.
Por qué tarde: el trader informado prefiere el apalancamiento de la opción; el market maker reprecia el skew primero y el subyacente se ajusta después vía la cobertura delta (Easley-O'Hara-Srinivas 1998, Pan-Poteshman 2006).
Regla: z ≥ k → long; z ≤ −k → short. Variantes: k {1,5; 2,0} × salida {12 h; 24 h} = 4.

**D5 · Estructura temporal invertida.** z(TERM).
Por qué tarde: IV corta por encima de la de 30 d = estrés inmediato; los coberturistas pagan de más y, pasado el evento, el precio revierte. Contango muy empinado = calma con riesgo de ruptura.
Regla: z ≥ k → long; z ≤ −k → short. Variantes: k {1,5; 2,0} × salida {24 h; 72 h} = 4.

**D6 · Flujo agresor de opciones.** z(FLOW) de la suma de 4 h.
Por qué tarde: compras agresivas de calls (o de puts) con prima grande son posiciones direccionales informadas; el dealer cubre comprando (vendiendo) el subyacente durante horas.
Regla: z ≥ k → long; z ≤ −k → short. Variantes: k {2,0; 2,5} × salida {4 h; 12 h} = 4.

## Qué no se hace

- Nada de funding diario cross-sectional (estrategia 6, de @investigacion), ni microestructura de libro (5A, cerrada).
- Ninguna variante extra después de mirar resultados; si sale una idea nueva, va a otra ronda y suma a N.
