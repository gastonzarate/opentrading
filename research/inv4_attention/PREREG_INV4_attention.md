# Pre-registro · Investigación familia #4 · Atención minorista (vistas de Wikipedia) · W1-W2

Escrito el 2026-11-30 04:50 UTC, antes de bajar los datos y de correr ningún backtest. Cola en memory/decisiones/busqueda-continua.md (Investigación 4).

## Qué ya se probó (no se repite)
- **K2-21 (ronda 3)**: vistas de Wikipedia de BTC como serie temporal, largo cuando saltan, 7 variantes. Refutada (p no solapado 0,11, IC OOS 0,00).
- **D8 (T-37)**: Google Trends y redes descartados por diseño: no hay serie point-in-time (Trends reescala hacia atrás; Pushshift de Reddit ya no existe). Esta tanda tampoco los usa.
- Ninguna ronda usó la atención en sección cruzada entre monedas ni la reversión tras un pico de atención de una moneda.

## Datos
- Wikimedia Pageviews API (en.wikipedia, all-access, agent=user, diario desde 2015-07). Las cifras no se revisan hacia atrás. Fetch: `fetch_wiki_pageviews.py` (universo fijo de 50 perps con artículo propio, listado en el script; los títulos se resuelven por redirección y quedan en titles.json).
- Precio y funding: `~/.cache/opentrading_round5/allperps_daily.pkl` (cierre diario 00:00 UTC, hasta 2026-10-31).
- Una moneda entra al universo el día que tiene perp con precio y ≥ 90 días de vistas. Mínimo 10 monedas vivas para operar W1.

## Retraso de publicación
Las vistas del día t (UTC) se publican durante el día t+1. Se usan para operar al cierre de t+1 (00:00 UTC de t+2): 24 h de margen.

## Mecanismo
La atención minorista llega en picos (noticias, listados, memes). Los minoristas compran lo que acaban de ver (Barber y Odean 2008; Da, Engelberg y Gao 2011: la búsqueda anormal sube el precio 2 semanas y revierte en el año). En perps, ese flujo es apalancado y se deshace en días cuando se va la atención. La moneda con la atención más alta del corte relativo a su propia historia queda cara frente a las que nadie mira.

## Señal
Atención anormal A_i,t = log(media de vistas de los últimos L días / mediana de vistas de los 90 días previos a esa ventana).

## Hipótesis
**W1 · Sección cruzada contraria, semanal.** Cada lunes (cierre 00:00 UTC), con A_i medido hasta el sábado: corto el grupo de mayor A, largo el de menor A, igual peso por pata, neutral en dólares; mantener 7 días.
Variantes: L ∈ {3, 7} días × grupo ∈ {quintil (20 %), tercil (33 %)} → 4.

**W2 · Reversión tras pico de atención de una moneda.** Si el z de log(vistas) del día t contra los 90 días previos ≥ k y el retorno de la moneda en t fue > 0: corto la moneda y largo β·BTC (β de 60 días) al cierre de t+1; salida al cierre de t+1+H. Sin apilar por moneda (una señal nueva con posición abierta extiende la salida). BTC no se opera como pata corta en W2.
Variantes: k ∈ {3, 5} × H ∈ {3, 7} días → 4.

**Total: 8 reglas → N vigente 799 → 807.**
Robustez que no suma: ±20 % de L/k de cada elegida; placebo de 200 permutaciones (W1: A barajado entre monedas cada semana; W2: fechas de señal al azar por moneda, misma cantidad).

## Convenciones (CRITERIO §5.1 y busqueda-continua)
- IS: desde el primer día operable hasta 2026-05-31. OOS: 2026-06-01 → 2026-10-31, no se mira al elegir.
- Costos 0,14 % ida y vuelta por pata + funding real. Sharpe MTM diario √365.
- Veredicto: WF 730/182 Sharpe ≥ 0,7, OOS > 0, costos×2 > 0, ±20 % sin cambio de signo, sin los 10 mejores trades (W1: semanas) > 0, mitades > 0, DSR v2 con N vigente, placebo p < 0,05.
- Se reporta también la dirección de la señal (si el signo es el contrario al del mecanismo, es refutada aunque gane).

## Techo de frecuencia (declarado antes de correr)
W1: 1 rebalanceo/semana con 4-20 patas (cuenta como 1 op/semana por rebalanceo, más las patas que cambian). W2 k=3: estimado 2-4 señales/semana en 50 monedas; k=5: < 1/semana.

## Qué no se hace
- No se cambian reglas ni el universo tras ver resultados; no se mira OOS al elegir; no se toca código de ejecución ni configuración de producción.
- Sin Google Trends ni redes (D8).
