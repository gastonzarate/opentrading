# Ronda 8F · liquidaciones diarias reales (Coinalyze) → reversión en el perp USDT-M (@quant, familia 43) — registro previo

Escrito el 2026-11-30 ~08:35 Europe/Madrid, **antes de bajar los datos**. Fuente: API gratuita de Coinalyze (`/liquidation-history` y `/open-interest-history`, `interval=daily`, `convert_to_usd=true`, símbolos `<PAR>USDT_PERP.A` de Binance). Según su documentación, el diario no se borra; el intradía solo guarda 1.500-2.000 puntos, por eso la familia es diaria.

Presupuesto: 1 hipótesis × 4 variantes = **4 variantes**. El contador global se relee y se suma (893 → 897 si nadie lo movió) **en el momento de correr**, no al escribir este registro. Si los datos no alcanzan (abajo), veredicto «sin datos» y N +0.

## Condición de datos (se mira antes de cualquier retorno)
Solo fechas y conteo de filas no nulas por par. Si el primer día con liquidaciones de Binance es posterior a 2023-06-01 (menos de 3 años de IS hasta 2026-05-31) en 4 o más de los 6 pares, la familia queda **sin datos**.

## Mecanismo (por qué el mercado reacciona tarde)
Una cascada de liquidaciones es venta (o compra) forzada que no responde a información: el motor de riesgo cierra posiciones a mercado sin mirar el precio. Cuando la cascada fue grande frente al tamaño del mercado, el precio queda por debajo (o encima) de donde lo dejaría el flujo voluntario, y se recupera en 1-3 días. 7H usó un mapa **estimado** de liquidaciones y 7Y la capitulación de mercado entero por precio y OI; ninguna usó el monto **real** liquidado por par.

## Señal
Para cada par c ∈ {BTC, ETH, SOL, BNB, XRP, DOGE}, día d (UTC, dato cerrado):
- intensidad larga L_c(d) = liquidaciones de largos en USD / OI en USD del cierre de d−1; corta S_c(d) igual con cortos.
- z = (log(x + 1e-6) − media 90 días previos) / desvío 90 días previos (shift 1).
Entrada al open de d+1 (00:00 UTC + barra siguiente), salida a H días. 1/6 del capital por par. Costo 0,14 % ida y vuelta + funding real de Binance.

## Variantes (4)
- V1: z(L) ≥ 2 → largo, H 1 (reversión de la cascada de largos).
- V2: z(S) ≥ 2 → corto, H 1 (reversión del squeeze de cortos).
- V3: V1 y V2 juntas, H 1.
- V4: V1 y V2 juntas, H 3.

## Filtro de duplicado
Si el solapamiento (Jaccard) de días-par con evento de V3 contra los eventos de 7Y o 7H es ≥ 50 %, la familia se declara duplicada aunque el resultado sea bueno (las 4 variantes cuentan igual en N).

## Reglas
IS desde el primer día con datos → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir `out/r8f_IS_frozen.json` con la variante elegida por Sharpe diario IS. Controles que no suman a N: ±20 % de k y H, placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), costos ×2, mitades, toro/oso BTC SMA200, IS sin los 10 mejores días, WF 730/182 entre las 4, correlación diaria con la 6, DSR con el N releído. Veredictos edge / débil / refutada / sin datos como en 5A; edge exige además neto/trade ≥ 3× costo (0,42 %) o el criterio §5.1.
