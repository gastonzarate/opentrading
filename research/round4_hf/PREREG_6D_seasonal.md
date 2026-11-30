# Ronda 6D · estacionalidad con mecanismo (@quant, búsqueda continua, familia 5) — registro previo

Escrito el 2026-11-30 03:10 (Europe/Madrid), **antes de mirar retornos por hora, día o fecha de vencimiento**.
Presupuesto fijo: 5 hipótesis × 4 variantes = **20 variantes nuevas**. Contador global 633 → **653**.
El DSR se calcula con N = 653 y, como referencia, con N = 20.

## Qué ya se probó (no se repite)

- H3 momentum de sesión EU→US (débil), H4 reversión de Asia en Europa (refutada), H5 deriva alrededor del cobro de funding (refutada),
  H6 estacionalidad horaria rolling (refutada), H14 fin de semana «seguir» (refutada) — ronda 4.
- Weekend/CME-gap reversal (refutada, ronda 3), K3-16 vencimientos con FOMC/CPI y K3-22 apertura de Wall Street (refutadas).
- Funding diario cross-sectional: estrategia 6 (@investigacion), fuera de alcance.

## Datos

| fuente | contenido | uso |
|---|---|---|
| Binance (caché ronda 4, `round4_data.pkl`) | klines perp 15 m y funding, 6 pares | precios y costos |
| Calendario Deribit (regla fija) | vencimiento semanal: viernes 08:00 UTC; mensual: último viernes del mes 08:00 UTC | S2 |
| farside.co.uk (tablas públicas) | flujo neto diario de ETF spot de BTC (desde 2024-01-11) y ETH (desde 2024-07-23), USD | S4 |

El calendario de vencimientos es conocido de antemano. El flujo de ETF del día d se publica después del cierre de EE. UU.: la señal usa el flujo de d−1 y opera en d.

## Reglas comunes (iguales a 5A/5C/6B/6C, `hf_lib.py`)

- Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M salvo que la hipótesis diga otra cosa. Barras de 15 m. Decisión al cierre de una barra con datos hasta ese cierre,
  entrada en el open siguiente, salida por tiempo. Un trade por par a la vez, 1/6 del capital por par.
- z de un retorno de ventana W: r / σ, σ = desvío móvil causal (30 días) del retorno de la misma longitud W.
- Costo 0,14 % ida y vuelta + funding cobrado dentro del trade.
- **IS: 2021-04-01 → 2026-05-31 (S4: desde el inicio del ETF). OOS: 2026-06-01 → hoy, sellado** hasta escribir `out/r6d_IS_frozen.json` con la variante elegida por Sharpe IS.
- Sharpe diario mark-to-market √365; filtros §5.1 de CRITERIO: ≥ 100 trades, neto/trade ≥ 3× costo, WF 730/182, ±20 % en el umbral (o en la ventana), DSR ≥ 0,90.
  Veredictos edge / débil / refutada / sin datos con las definiciones de 5A.
- **Placebo (no suma a N, no elige nada):** S1, S2 y S3 se corren también desplazadas una semana (mismo día y hora, fecha sin el evento). Un edge exige superar al placebo con p < 0,05 (Welch).
- Se reportan correlación diaria con la 6, PnL con BTC sobre/bajo SMA200, costos ×2 y peso de los 5 mejores días.

## Hipótesis (por qué el mercado reacciona tarde · variantes declaradas)

**S1 · Cambio de mes.** Long en todos los pares.
Por qué: rebalanceos mensuales de fondos y entradas de ahorro periódico (DCA, aportes a ETF y planes) llegan los primeros días hábiles del mes; quien las conoce no tiene costo para adelantarse y el efecto no se arbitra del todo (turn-of-month en acciones, Lakonishok-Smidt 1988).
Regla: entrada a las 20:00 UTC del día −D (D días antes del último día del mes), salida a las 20:00 UTC del día +X del mes nuevo.
Variantes: D {1; 2} × X {2; 4} = 4.

**S2 · Momentum tras el vencimiento de Deribit.** Viernes 08:00 UTC.
Por qué: antes del vencimiento los dealers largos en gamma cubren contra el movimiento y el precio queda «clavado»; al vencer, esa cobertura se libera y el primer movimiento posterior sigue sin freno durante horas.
Regla: r = retorno 08:00 → 12:00 UTC del viernes; z(r) ≥ k → long, ≤ −k → short, entrada 12:00, salida 24 h después.
Variantes: vencimiento {todos los viernes; solo el mensual} × k {1,0; 1,5} = 4.

**S3 · Viernes de cierre de CME.** Long en todos los pares.
Por qué: los fondos con exposición regulada en CME reducen riesgo antes del cierre del viernes (21:00 UTC) y el fin de semana queda sin ellos; la venta del viernes por la tarde no responde a información y revierte cuando el mercado se normaliza.
Regla: entrada el viernes a la hora h, salida el día y hora s.
Variantes: h {19:00; 21:00 UTC} × s {sábado 12:00; domingo 22:00 UTC} = 4.

**S4 · Flujo de ETF spot del día anterior.** Solo BTC (ETF BTC) y ETH (ETF ETH).
Por qué: los participantes autorizados compran el subyacente para las creaciones cerca del fixing de NAV de las 16:00 ET; un día de flujo fuerte suele seguir con otro (los asesores rebalancean en varios días), así que el flujo de ayer anticipa compras de hoy.
Regla: flujo neto de d−1 ≥ +u → long; ≤ −u → short; entrada 13:30 UTC del día d, salida a la hora s.
Variantes: u {100; 300 millones USD} × s {21:00 UTC del día d; 13:30 UTC del día d+1} = 4.

**S5 · Asia sigue a EE. UU.** Todos los pares.
Por qué: la sesión de EE. UU. concentra el flujo institucional; el minorista asiático reacciona al abrir su día y persigue el movimiento de la noche anterior (atención limitada, retraso de horario).
Regla: r = retorno 13:30 → 21:00 UTC; z(r) ≥ k → long, ≤ −k → short (seguir) o al revés (contra); entrada 00:00 UTC, salida 08:00 UTC.
Variantes: k {1,5; 2,0} × {seguir; contra} = 4.

## Techo de frecuencia (declarado antes de correr)

S1 ≈ 0,23 ventanas/sem × 6 pares ≈ 1,4 ops/sem. S2 ≈ 1 viernes/sem × 6 pares × fracción con |z| ≥ k. S3 = 6 ops/sem (correlacionadas: son una sola apuesta por semana).
S4 ≈ 2 pares × días con |flujo| ≥ u. S5 ≈ 6 pares × días con |z| ≥ k. El N efectivo de S1-S3 es el número de fechas, no de trades.

## Qué no se hace

- Ninguna variante extra después de mirar resultados; una idea nueva va a otra ronda y suma a N.
- Nada de funding diario (estrategia 6) ni de horas ya probadas en H3-H6.

## Adenda 1 (2026-11-30 03:15, pedido de @lead en T-45, antes de correr nada)

- **Placebo de horas/días al azar para cada efecto** (además del desplazamiento de una semana; no suma a N ni elige nada).
  Con la variante elegida por Sharpe IS, 50 réplicas con semilla fija (20261130) en las que cada evento se mueve por separado:
  S1 ancla (último día del mes 20:00) ± {7..12} días; S2 ancla (viernes 08:00) ± {24..96} h en horas enteras;
  S3 viernes → otro día hábil (−1..−4 días, misma hora); S4 flujos de ETF permutados entre fechas; S5 ancla 13:30 ± {2..10} h.
  p placebo = (réplicas con neto/trade IS ≥ real + 1) / 51. Candidata exige p < 0,05.
- **Concentración**: % del PnL IS que aportan los 5 mejores días. Si supera 50 %, la hipótesis no puede ser candidata (queda débil como mucho).
- σ del z: desvío móvil causal de 30 días del retorno de la misma longitud W (S2 W = 4 h, S5 W = 7 h 30 m).
- S4 usa la próxima fecha hábil de la tabla de Farside como día d; la tabla es la publicada hoy (no point-in-time: Farside corrige días con reporte tardío).
- ±20 %: S2, S4 y S5 sobre el umbral; S1 y S3 sobre la duración del trade.
