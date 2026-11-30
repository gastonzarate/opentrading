# Ronda 8G · picos de noticias por moneda (GDELT) → perp USDT-M (@quant, familia 26 del lead, T-70) — registro previo

Escrito el 2026-11-30 ~12:30 Europe/Madrid, **antes de bajar los datos**. CoinDesk ya no tiene plan gratis (T-70); el lead pide probar la familia solo con una fuente gratis, sin cuenta y con hora exacta por moneda. Fuente: GDELT DOC 2.0 (`mode=timelinevolraw`), gratis y sin cuenta. Con ventanas de < 7 días devuelve conteo **horario** de artículos que mencionan la palabra clave, con su total de artículos monitoreados (`norm`). Hora = hora de publicación/rastreo de GDELT (resolución 15 min agregada a 1 h).

Consultas: BTC `bitcoin`, ETH `ethereum`, SOL `solana`, BNB `(BNB OR "binance coin")`, XRP `XRP`, DOGE `dogecoin`. Desde 2022-10-01. Fetch: `r8g_fetch.py` → `~/.cache/opentrading_round4/r8g/`.

Presupuesto: 1 hipótesis × 8 variantes = **8 variantes**. N global se relee y se suma al correr (897 → 905 si nadie lo movió).

## Condición de datos (se mira antes de cualquier retorno)
Si GDELT no da resolución horaria para fechas de más de 3 meses (su documentación dice que la DOC API solo busca los últimos 3 meses), o si a 4 o más pares les falta > 20 % de las horas desde 2023-06-01, la familia queda **sin datos** y N +0.

## Mecanismo
Un pico de cobertura de una moneda trae atención minorista nueva (Barber-Odean, Da-Engelberg-Gao). El precio sigue la dirección del movimiento de la hora del pico mientras llega el flujo atrasado (continuación) o lo devuelve cuando la atención se apaga (reversión). Se prueban las dos direcciones como variantes declaradas. inv4 (Wikipedia, diaria, @investigacion) quedó refutada; esta usa noticias y horario, no páginas vistas diarias.

## Señal
Para cada par c y hora h (UTC, barra 1 h cerrada):
- share s = count / norm; z = (log(s + 1e-9) − media de la misma hora del día en los 28 días previos) / desvío de esos 28 valores (todo con shift ≥ 1 h).
- evento: z ≥ k y count ≥ 5. Enfriamiento: un evento por par cada 24 h.
- dirección: signo del retorno del perp en la hora h (cerrada). Entrada al open de h+1, salida a H horas. 1/6 del capital por par. Costo 0,14 % ida y vuelta + funding real de Binance.

## Variantes (8)
k ∈ {2,5; 4} × H ∈ {4; 24} × {continuación; reversión}.

## Reglas
IS hasta 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir `out/r8g_IS_frozen.json` con la variante elegida por Sharpe diario IS. Controles que no suman a N: ±20 % de k y H, placebo de tiempo (corrimiento circular de los eventos 7-180 días, 50 réplicas), costos ×2, mitades, toro/oso BTC SMA200, IS sin los 10 mejores días, WF 730/182 entre las 8, correlación diaria con la 6, DSR con el N releído. Veredictos edge / débil / refutada / sin datos como en 5A; edge exige además neto/trade ≥ 3× costo (0,42 %) o el criterio §5.1.

## Nota de datos (2026-11-30 ~16:00, antes de bajar series; no mira retornos)
Comprobado con una consulta: GDELT da `date_resolution: hour` para una ventana de 6 días de 2023-03 (144 horas); con 30 días pasa a diaria. Se mantienen ventanas de < 7 días. El límite real es 1 consulta cada 30 s (dato de @investigacion), no 5 s: el fetch espera 30 s. La descarga diaria parcial de @investigacion (research/data_handoff/gdelt_inv26b/) no se usa en 8G: es diaria y no hay pre-registro diario.

## Resultado de la condición de datos (2026-11-30 18:05, sin mirar retornos)
**Sin datos, N +0.** Desde ~12:30 hasta 18:00 el fetch obtuvo 2 ventanas de 7 días (solo BTC, 2022-10-01 → 2022-10-14, 336 horas); el resto fueron respuestas HTTP 429 con backoff de 90 → 600 s hasta agotar 12 intentos. Una prueba manual a las 18:02 sigue dando 429. Faltan el 100 % de las horas desde 2023-06-01 en los 6 pares (el umbral era > 20 % en 4 pares). Con el límite documentado (1 consulta/30 s) la serie completa son ~1.290 consultas, unas 11 h sin cortes; al ritmo observado no termina. La alternativa sin cuenta (archivos GKG crudos de 15 min) son ~140.000 archivos y varios TB, fuera de escala; BigQuery pide cuenta. No se escribió `r8g_run.py` ni se miró ningún retorno.
