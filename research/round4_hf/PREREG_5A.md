# Ronda 5A · microestructura (T-40) — registro previo

Escrito el 2026-11-30 01:20 (Europe/Madrid), **antes de descargar o mirar los datos de libro y de posicionamiento**.
Autor: @quant. Presupuesto fijo: 8 hipótesis × 4 variantes = **32 variantes nuevas**.
N acumulado de la empresa: 510 (ronda 8b) → **542**. El DSR se calcula con N=542 y, como referencia, con N=32.

## Datos (todos gratuitos, Binance público)

| fuente | contenido | desde | resolución |
|---|---|---|---|
| `data.binance.vision` futures/um/daily/**bookDepth** | profundidad acumulada (notional) a ±0,2/1/2/3/4/5 % del mid | 2023-01-01 | ~30 s → agregada a 15 m (media dentro de la barra, mínimo de la profundidad total ±1 %) |
| `data.binance.vision` futures/um/daily/**metrics** | OI, ratio long/short de top traders (cuentas y posiciones), ratio de todas las cuentas, ratio taker | 2021-01-01 | 5 m |
| `api.binance.com` /api/v3/klines spot 15 m | volumen y volumen comprador agresor en spot | 2021-01-01 | 15 m |
| caché ronda 4 (`round4_data.pkl`) | klines perp 15 m con taker_buy, funding | 2020-01-01 | 15 m |

Sin datos gratuitos: libro L2 tick a tick y feed histórico de liquidaciones (Binance no publica `liquidationSnapshot` de USDT-M).
Se cotiza Tardis.dev aparte; la ronda no espera esa compra.

## Reglas comunes (iguales a rondas 4-8, `hf_lib.py`)

- Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M. Decisión al cierre de barra de 1 h (M7: 15 m); entrada en el open de la barra siguiente; salida por tiempo.
- Un trade por par a la vez, 1/6 del capital por par. Long y short simétricos salvo donde se dice.
- Costo **0,14 % ida y vuelta** + funding de cada cobro dentro del trade. Sensibilidad informativa con 0,075 % (maker medido, ronda 7).
- z-scores con ventana móvil causal de 30 días (720 barras de 1 h), sin datos futuros.
- **IS: inicio de datos → 2026-05-31. OOS: 2026-06-01 → hoy, sellado**: el script no lo calcula hasta que la variante está elegida por IS y se escribe `out/r5a_IS_frozen.json`.
- Sharpe sobre la serie diaria mark-to-market, √365. Elección de variante por Sharpe IS. Filtros §5.1 de CRITERIO: ≥100 trades, neto/trade ≥ 3× costo para llamarla algo más que débil, WF 730/182, ±20 %, DSR ≥ 0,90.
- Veredicto: **edge** (pasa todo IS + WF > 0 + DSR ≥ 0,90), **débil** (Sharpe IS > 0 y WF > 0 pero falla DSR o el 3× costo), **refutada**, **sin datos**.

## Hipótesis (por qué el mercado reacciona tarde · variantes declaradas)

**M1 · Desequilibrio del libro persistente (OBI).** OBI = (bid − ask)/(bid + ask) de notional a ±1 % (o ±0,2 %), media de la hora.
Por qué tarde: la liquidez pasiva grande (market makers con inventario, ballenas acumulando con límites) se ve en el libro horas antes de que el flujo agresor la consuma; el precio se mueve recién cuando el lado fino se vacía.
Regla: z(OBI) ≥ k → long, ≤ −k → short, salida a 4 h. Variantes: banda {±0,2 %, ±1 %} × k {2,0; 2,5} = 4.

**M2 · Cambio del libro con precio quieto.** ΔOBI(±1 %) en 4 h, z ≥ k, con |retorno 4 h| < 0,5 σ.
Por qué tarde: el reposicionamiento de órdenes pasivas sin movimiento de precio es información que todavía no llegó al precio (acumulación silenciosa).
Regla: seguir el signo de ΔOBI. Variantes: k {2,0; 2,5} × salida {4 h, 12 h} = 4.

**M3 · Libro adelgazado antes de movimientos.** Profundidad total ±1 % por debajo del percentil q de 30 días.
Por qué tarde: con el libro fino el impacto de cada orden es mayor; el movimiento que empieza tiende a extenderse (momentum) o a revertir por falta de liquidez real (reversión). Se prueban los dos signos porque el mecanismo es ambiguo.
Regla: dirección = signo del retorno de la última hora (momentum) o el contrario (reversión), salida 4 h. Variantes: q {5 %, 10 %} × {momentum, reversión} = 4.

**M4 · Top traders contra la multitud.** Δ24 h del ratio long/short de posiciones de top traders (z) y Δ24 h del ratio de todas las cuentas (z) con signos opuestos.
Por qué tarde: las cuentas grandes (mejor informadas o con más capital) se posicionan antes; la multitud minorista entra tarde y del lado equivocado.
Regla: seguir a los top traders cuando z_top ≥ k y z_todas ≤ −k (y al revés), salida 8 h. Variantes: k {1,0; 1,5} × ventana Δ {24 h, 72 h} = 4.

**M5 · Flujo agresor spot contra perp.** Diferencia entre el ratio taker comprador de spot y de perp en 4 h, z.
Por qué tarde: la demanda spot es sin apalancamiento (compradores reales, arbitrajistas de ETF/OTC); el perp la sigue con retraso por el arbitraje de base.
Regla: z ≥ k → long perp, ≤ −k → short perp. Variantes: k {2,0; 2,5} × salida {4 h, 12 h} = 4.

**M6 · Absorción (CVD contra precio).** Delta agresor (taker_buy − taker_sell)/volumen en la ventana W, z ≥ k, pero retorno de la ventana ≤ 0 (o z ≤ −k con retorno ≥ 0).
Por qué tarde: si la compra agresora fuerte no sube el precio, hay vendedores pasivos absorbiendo (icebergs); cuando los agresores se cansan el precio cae. Distinta de R6d (ronda 6), que seguía el desbalance sin condición de precio.
Regla: ir contra los agresores, salida 4 h. Variantes: W {4 h, 12 h} × k {2,0; 2,5} = 4.

**M7 · Cascada de liquidaciones (proxy 5 m) y rebote.** En 15 m: OI cae ≥ x % y el precio cae ≥ y × σ15m (o sube, simétrico para shorts liquidados).
Por qué tarde: las liquidaciones forzadas venden sin mirar el precio; al terminar la cascada no queda vendedor y el precio rebota. Misma familia que H8 (ronda 4, OI Bybit 1 h, refutada); aquí con OI de Binance cada 5 m, que separa la cascada del movimiento normal. Se declara como hipótesis aparte y cuenta en N.
Regla: contra la cascada, entrada en el open siguiente (15 m), salida 4 h. Variantes: x {1,5 %; 3 %} × y {3; 5} = 4.

**M8 · Resiliencia del libro tras un shock.** Shock = |retorno 1 h| ≥ 3 σ. Se mide si la profundidad del lado consumido (bid tras caída, ask tras suba, ±1 %) vuelve en la hora siguiente a ≥ r × su nivel previo.
Por qué tarde: si los market makers reponen rápido, el shock fue de liquidez y revierte; si no reponen, hay información y continúa. El mercado tarda en distinguir los dos casos.
Regla: libro repuesto → reversión; libro sin reponer → continuación; entrada al cierre de la hora de medición, salida 4 h. Variantes: r {0,8; 1,0} × {solo rama reversión, ambas ramas} = 4.

## Qué no se hace

- No se repiten primas Coinbase/Corea, ETF ni listados (T-37), ni la base spot-perp (F3), ni divergencia OI-precio 1 h (F6), ni el desbalance taker sin condición (R6d).
- On-chain es de @investigacion (ronda 5B).
- Ninguna variante extra después de mirar resultados; si aparece una idea, va a una ronda nueva con N acumulado.
