# Ronda 8E · cuota de volumen de Upbit (manía minorista coreana) → perp USDT-M cubierto con BTC (@quant, familia 42, ronda 17) — registro previo

Escrito el 2026-11-30 ~08:22 Europe/Madrid, **antes de calcular la señal o mirar retornos**. Datos ya en caché de 8C (`~/.cache/opentrading_round4/r8c/upbit_*_1h.parquet`, columna `krw_vol`; velas 1 h de Binance en `r7p/`, `quote_vol`).

Presupuesto: 1 hipótesis × 4 variantes = **4 variantes**. Contador global 889 → **893** (releído a las 08:21: 889).

## Mecanismo (por qué el mercado reacciona tarde)
El minorista coreano opera detrás de controles de capital: cuando una moneda entra en manía en Upbit, la demanda local no se arbitra del todo y arrastra parcialmente al precio global por los arbitrajistas que sí pueden mover monedas. Al apagarse la manía, ese empuje se deshace en 1-2 días. La cuota de volumen de Upbit sobre Binance mide la manía con datos de volumen, no de precio.

## No probado antes
8C K2 usó la **prima** propia de Upbit (precio); A4 y 7W el **listado** KRW; Inv #4 la atención en Wikipedia. Ninguna usó el volumen relativo de Upbit. Filtro de duplicado declarado: si el solapamiento de horas con evento entre E (k 2) y K2 (k 2) es ≥ 50 % (Jaccard), la familia se declara duplicada de K2 aunque el resultado sea bueno (las 4 variantes cuentan igual en N).

## Señal
Para c ∈ {ETH, XRP, DOGE}: s_c(t) = log(Σ24h krw_vol_c / Σ24h quote_vol_c de Binance perp) − log(lo mismo para BTC). Se compara con BTC para quitar cambios de todo el mercado coreano. z_c = (s_c − media 720 h previas) / desvío 720 h previas (shift 1). Evento: z_c ≥ k al cierre de la vela 1 h. Entrada en el open siguiente, salida a H = 24 h. Patas: perp c con el lado y BTCUSDT con el contrario, mismo nocional; costo 0,14 % por pata + funding.

## Variantes (4)
lado ∈ {−1 contrario (el mecanismo), +1 seguir} × k ∈ {2; 3}, H 24 h.

## Reglas
IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir `out/r8e_IS_frozen.json` con la variante elegida por Sharpe diario IS. Controles que no suman a N: ±20 % de k y H, placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), costos ×3 (tres patas-equivalentes como 8C), mitades, toro/oso BTC SMA200, IS sin los 10 mejores días, WF 730/182 entre las 4, correlación diaria con la 6, DSR con N 893. Veredictos edge / débil / refutada / sin datos como en 5A; edge exige además neto/trade ≥ 3× costo de las dos patas (0,84 %) o el criterio §5.1.
