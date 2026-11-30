# Ronda 6C · eventos macro programados: CPI, NFP, FOMC (@quant, búsqueda continua, familia 4) — registro previo

Escrito el 2026-11-30 01:55 (Europe/Madrid), **antes de mirar precios alrededor de los eventos**. Solo se miraron los calendarios (cantidad de fechas y horas).
Presupuesto fijo: 5 hipótesis × 4 variantes = **20 variantes nuevas**. Contador global: 589 + 24 de 5C (pendiente) = 613 → **633**.
El DSR se calcula con N = 633 y, como referencia, con N = 20.

## Qué ya se probó (no se repite)

- K3-12 (ronda 3): deriva de 24 h antes de la FOMC. Refutada, p = 0,157.
- K3-13 (ronda 3): fade del salto de 30 min tras CPI o NFP, salida a 4 h. Débil: +0,46 %/trade, pero la misma regla a las 08:30 ET en días sin dato da +0,16 % (diferencia p = 0,35). Quedó anotado probar NFP solo "con datos nuevos": aquí se pre-registra como E1, con el control placebo obligatorio.
- K3-16 (vencimientos que coinciden con FOMC/CPI) y K3-22 (apertura de Wall Street): refutadas.

## Datos

| fuente | contenido | uso |
|---|---|---|
| ALFRED (St. Louis Fed), vintages de PAYEMS y CPIAUCNS, caché `~/.cache/opentrading-research/data/alfred_cal` | fecha de publicación de NFP y CPI | una por mes (NFP: viernes primero; CPI: la última del mes, regla de ronda 3 que descarta la vintage espuria 2026-09-01), 08:30 America/New_York → UTC |
| federalreserve.gov `fomccalendars.htm` + históricos, caché `fed/fomc` | reuniones FOMC y hora del comunicado (18:00 o 19:00 UTC) | solo `kind = scheduled` con hora |
| Binance (caché ronda 4) | klines perp 15 m, funding | precios y costos |

Las fechas de BLS y de la Fed se anuncian con meses de antelación; usar el calendario realizado no filtra información del futuro salvo los dos datos movidos por el cierre de gobierno de oct-nov 2025, que se documentan y se dejan.

## Reglas comunes (iguales a 5A/5C/6B, `hf_lib.py`)

- Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M. Barras de 15 m; T = hora del evento; la barra con etiqueta T cubre [T, T+15 m). Decisión al cierre de una barra con datos hasta ese cierre, entrada en el open siguiente, salida por tiempo. Un trade por par a la vez, 1/6 del capital por par.
- Salto de ventana w tras el evento: J = close(barra T + w − 15 m) / open(barra T) − 1; entrada en T + w.
- z del salto: J / σ, con σ = desvío móvil causal (30 días, 2.880 barras, hasta la barra anterior a T) del retorno de 30 min.
- Costo 0,14 % ida y vuelta + funding cobrado dentro del trade.
- **IS: 2021-04-01 → 2026-05-31. OOS: 2026-06-01 → hoy, sellado** hasta escribir `out/r6c_IS_frozen.json` con la variante elegida por Sharpe IS de cada hipótesis.
- Sharpe diario mark-to-market √365; filtros §5.1 de CRITERIO: ≥ 100 trades, neto/trade ≥ 3× costo, WF 730/182, ±20 % en el umbral (o en la ventana cuando no hay umbral), DSR ≥ 0,90. Veredictos edge / débil / refutada / sin datos con las mismas definiciones que 5A.
- **Control placebo obligatorio (no suma a N, no elige nada):** la variante elegida se corre a la misma hora en días hábiles sin evento del mismo tipo. Un edge exige que el neto por trade en días con evento supere al placebo con p < 0,05 (Welch). Si no, como mucho débil.

## Techo de frecuencia (declarado antes de correr)

Hay unos 32 eventos al año (12 CPI, 12 NFP, 8 FOMC). Con 6 pares y una señal por evento y par, el máximo es ~3,7 ops/sem para toda la familia y ~1,4 ops/sem por hipótesis de un solo tipo de evento. Ninguna hipótesis llega sola a 2 ops/sem; la familia solo sirve como complemento.

## Hipótesis (por qué el mercado reacciona tarde · variantes declaradas)

**E1 · Fade del salto post-NFP (solo NFP).** J con w = 30 min tras NFP, z = J/σ.
Por qué tarde: el NFP tiene la mayor revisión posterior y la reacción inicial la hacen algoritmos sobre el titular; en cripto el libro es fino a las 08:30 ET (Asia cerró, EE. UU. no abrió) y el salto se exagera y revierte.
Regla: z ≥ k → short; z ≤ −k → long. Variantes: k {1,0; 2,0} × salida {4 h; 8 h} = 4.

**E2 · Seguir la reacción a la FOMC (comunicado + conferencia).** J con w {30 min; 60 min} tras el comunicado, sin umbral (signo de J).
Por qué tarde: la conferencia de prensa empieza 30 min después del comunicado y el mercado de cripto, con menos participantes macro, incorpora el cambio de tasas esperado durante el día siguiente.
Regla: J > 0 → long; J < 0 → short. Variantes: w {30; 60 min} × salida {4 h; 24 h} = 4.

**E3 · Deriva antes del CPI (long).** Long desde T − h hasta la salida, todos los CPI.
Por qué tarde: prima de riesgo previa al anuncio (Lucca-Moench para FOMC); los que no quieren cargar riesgo al dato venden antes y la prima se cobra al acercarse el evento. La versión FOMC 24 h ya se refutó; el CPI mueve más a cripto desde 2022.
Variantes: entrada {T − 24 h; T − 8 h} × salida {T − 15 min; T + 2 h} = 4.

**E4 · Seguir la reacción al CPI a 1-2 días.** J con w = 15 min tras el CPI, z = J/σ.
Por qué tarde: la sorpresa de inflación cambia la trayectoria de tasas esperada; los fondos que asignan a cripto rebalancean durante la sesión de EE. UU. y la de Asia siguiente, no en los primeros minutos. Horizonte distinto del fade de 4 h de K3-13.
Regla: z ≥ k → long; z ≤ −k → short. Variantes: k {0,0 (solo signo); 1,5} × salida {24 h; 48 h} = 4.

**E5 · Alts rezagadas detrás de BTC tras cualquier evento.** z_BTC del salto de 30 min tras CPI, NFP o FOMC; se operan solo ETH, SOL, BNB, XRP, DOGE.
Por qué tarde: el flujo macro entra primero por BTC (ETF, CME, market makers grandes); las alts ajustan con rezago por menor liquidez.
Regla: si |z_BTC| ≥ k y el z del salto de la alt, en el sentido de BTC, es menor que z_BTC / 2 → la alt en el sentido de BTC. Variantes: k {1,5; 2,5} × salida {1 h; 4 h} = 4.

## Cruce con la estrategia 6

La 6 rankea funding diario entre monedas. Aquí no se usa funding como señal: solo calendario y precio. Si algo pasa se mide la correlación diaria con `research/validation/out/exploit6_daily_returns.csv`.

## Qué no se hace

- Ninguna variante extra después de mirar resultados (ni otros eventos como PPI, PCE o retail sales, ni otras ventanas); una idea nueva va a otra ronda y suma a N.
