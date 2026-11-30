# Ronda 5B · on-chain — pre-registro (T-41, @investigacion)

Escrito y commiteado **antes de correr ningún backtest** de esta ronda. Un valor por parámetro, sin grilla.
Los ±20 % se corren solo como robustez y no eligen nada. N vigente antes de esta ronda: **533**
(memory/decisiones/n-vigente-dsr.md tras A4-A5 de T-37); cada hipótesis corrida suma 1, aunque dé sin datos parcial.
Presupuesto fijo: **8 hipótesis** (O1-O8). No se agregan otras en esta ronda.

## Marco común (igual que T-37)

- Perpetuos USDT-M de Binance (BTCUSDT, ETHUSDT y, en O8, el perp del token), velas 15m, harness
  `research/round4_hf/hf_lib.py` (trades_from_signals, daily_series, summarize).
- Señal con dato cerrado y publicado; entrada en la apertura de la vela 15m siguiente al momento de publicación.
- Costo 0,14 % ida y vuelta + funding real; variante 0,075 % maker y ×2 (0,28 %) como chequeo.
- Una posición a la vez por par; tamaño 1/N_pares; PnL diario mark-to-market; Sharpe sobre serie diaria (√365).
- Para evitar el bloqueo de reentrada de `busy_until` (hallazgo de A3), toda salida a «24 h» es a **95 velas**
  (y 72 h → 287 velas) cuando la señal es diaria.
- **IS = inicio del dato → 2026-05-31. OOS = 2026-06-01 → último dato, no se mira al fijar nada; se reporta.**
- Veredicto con §5.1 de CRITERIO: edge si trades ≥100, PnL>0, ambas mitades >0, WF 730/182 Sharpe ≥0,5,
  costos ×2 ≥0, DSR v2 ≥0,50 con N vigente, ops/sem últimos 90 d ≥2 (o aporte ≥1 al total si es
  complementaria), |corr| <0,5 con 6, X7, R7c y F1; refutada si WF Sharpe ≤0 o costos ×2 <0; débil en otro caso;
  sin datos si no hay histórico point-in-time gratis (y se pide el pago con access_request, precio incluido).

## Fuentes y look-ahead

| Fuente | Qué | Coste | Riesgo de look-ahead |
|---|---|---|---|
| Coin Metrics Community API (`community-api.coinmetrics.io/v4`, sin clave) | BTC y ETH diarios: FlowInExNtv, FlowOutExNtv, SplyExNtv, SplyCur, desde 2011/2015 | gratis | **Alto**: las etiquetas de wallets de exchange se agregan con el tiempo y se reescribe la historia. Mitigación: publicación supuesta a las 06:00 UTC de t+1; los resultados con este dato son cota superior y cualquier edge necesita prueba en adelante con el valor bajado en vivo. |
| BGeometrics (`bitcoin-data.com/v1`) | STH-SOPR diario | historia gratis; últimos 7 días solo con suscripción | Bajo (se calcula del UTXO set). En vivo requiere el plan pago (se cotiza si da edge). |
| BigQuery público `crypto_ethereum` con la cuenta de servicio `bq-reader` del proyecto | transferencias ERC-20/ETH a wallets etiquetadas (dawsbot/eth-labels) | gratis hasta 1 TB/mes | Medio: las etiquetas son de hoy. Mitigación: solo wallets con etiqueta de exchange o market maker conocida desde antes de 2023; se reporta. |

## Hipótesis

Por qué el mercado reacciona tarde, en todas: el dato on-chain es público pero **lo procesan pocos** (requiere
etiquetado y agregación diaria, que hoy venden Glassnode/CryptoQuant), y el acto on-chain **precede** al acto en el
mercado (depositar antes de vender; retirar después de comprar; MM transfiere inventario antes de distribuirlo).

### O1 · Netflow a exchanges de BTC y ETH (Coin Metrics)

- **Mecanismo:** un depósito neto grande a exchanges es inventario que se pone a la venta en las horas/días
  siguientes; el retiro neto grande es compra que se lleva a custodia. El perp lo ve recién cuando el spot se vende.
- **Por qué tarde:** el depósito y la venta están separados por la confirmación (BTC ~1 h) y por la decisión del
  vendedor; el dato diario agregado no lo mira el flujo minorista del perp.
- **Regla:** NF_t = FlowInExNtv_t − FlowOutExNtv_t; z_t = (NF_t − media 90 d)/desvío 90 d (ventana sin el día t).
  z ≥ +2 → short del perp del mismo activo; z ≤ −2 → long. Entrada 06:00 UTC de t+1, salida 95 velas. Pares BTC, ETH (1/2 cada uno).
- **Diferencia con #4 (ronda 2, refutada):** aquel usó ~20 wallets de ETH y midió IC; aquí son las etiquetas completas
  de Coin Metrics, BTC y ETH, con eventos z y el harness con costos. Se cuenta como hipótesis nueva en N.
- **Robustez (no elige):** umbral 1,6/2,4; ventana 72/108 d; salida 76/114 velas.

### O2 · Tendencia de reservas en exchanges (Coin Metrics, régimen)

- **Mecanismo:** reservas en exchanges que bajan = oferta líquida que se seca (acumulación); que suben = distribución.
- **Por qué tarde:** es un cambio de stock lento que el precio incorpora a lo largo de semanas, no en el día.
- **Regla:** R_t = SplyExNtv_t / SplyCur_t. Si ΔR(30 d) < 0 y ΔR(7 d) < 0 → long; si ambos > 0 → short; si no, flat.
  Se evalúa a diario (06:00 UTC de t+1); la posición se mantiene mientras la señal no cambie; trades = cambios de señal.
  Pares BTC, ETH (1/2 cada uno).
- **Robustez:** ventanas 24/36 d y 6/8 d.

### O3 · Netflow relativo ETH vs BTC (par neutral)

- **Mecanismo:** si entra a exchanges mucho más ETH que BTC (en z), la presión vendedora es relativa a ETH.
- **Por qué tarde:** el arbitraje ETH/BTC lo hacen pocos y mira precio, no flujos.
- **Regla:** d_t = z_ETH,t − z_BTC,t (z de O1). d ≥ +2 → short ETHUSDT y long BTCUSDT (1/2 cada pata); d ≤ −2 → al revés.
  Entrada 06:00 UTC de t+1, salida 287 velas (72 h).
- **Robustez:** umbral 1,6/2,4; salida 230/344 velas.

### O4 · STH-SOPR en el punto de equilibrio (BGeometrics)

- **Mecanismo:** los holders de corto plazo venden al recuperar su costo (aversión a la pérdida): en bajista
  STH-SOPR ≈ 1 desde abajo es resistencia; en alcista, STH-SOPR < 1 es capitulación de manos débiles que se agota.
- **Por qué tarde:** el costo base de los holders recientes no es visible en el precio; el SOPR lo revela un día después.
- **Regla:** con BTC cierre diario > SMA200 (de t): STH-SOPR_t < 1 → long BTCUSDT. Con BTC < SMA200:
  STH-SOPR_t ≥ 1 → short. Entrada 06:00 UTC de t+1, salida 287 velas (72 h). Solo BTCUSDT (100 %).
- **Robustez:** umbral 0,99/1,01 (±1 %, el ±20 % no tiene sentido en un ratio centrado en 1); SMA 160/240; salida 230/344.

### O5 · Flujos de mineros a exchanges

- **Mecanismo:** el minero que deposita en un exchange vende para cubrir costos; ráfagas de depósito anticipan oferta.
- **Por qué tarde:** pocas entidades, dato que solo etiquetan proveedores pagos.
- **Regla:** z (90 d) del flujo minero→exchanges diario ≥ +2 → short BTCUSDT 95 velas; nada en el otro lado.
- **Dato:** no hay histórico gratis conocido (Coin Metrics Community no lo publica; CryptoQuant y Glassnode son pagos).
  Si no aparece gratis en el run de datos → **sin datos** y access_request con proveedor, plan y precio.

### O6 · Reservas de stablecoins en exchanges (poder de compra)

- **Mecanismo:** USDT/USDC que llegan a exchanges son poder de compra listo; su salida, demanda que se va.
- **Por qué tarde:** el depósito de stablecoins precede a la compra; nadie lo agrega en tiempo real gratis.
- **Distinto de D2/L4/4d (emisión y tesorería, ya probadas):** aquí es el saldo en wallets de exchange, no la oferta total.
- **Regla:** S_t = saldo USDT+USDC (ERC-20) en wallets etiquetadas de exchange al cierre de t (BigQuery);
  g_t = ΔS(1 d)/S_{t−1}; z de g sobre 90 d; z ≥ +2 → long BTCUSDT y ETHUSDT (1/2 cada uno) 95 velas; z ≤ −2 → short.
  Entrada 01:00 UTC de t+1 (el dato es de la cadena, disponible en minutos).
- **Robustez:** umbral 1,6/2,4; ventana 72/108 d.

### O7 · Depósitos de ballenas ETH, resolución horaria (BigQuery)

- **Mecanismo y diferencia con #4:** el depósito individual grande (≥1.000 ETH) a un exchange etiquetado es una
  venta inminente; #4 midió netflow diario y perdió el timing. Aquí la señal es el evento en la hora.
- **Regla:** si en la hora h hay ≥1 depósito ≥1.000 ETH a una wallet de exchange (desde una wallet no-exchange),
  short ETHUSDT en la apertura de h+1h15m, salida 16 velas (4 h). Una posición a la vez.
- **Robustez:** umbral 800/1.200 ETH; salida 13/19 velas.

### O8 · Market makers y fondos depositando tokens a exchanges (BigQuery)

- **Mecanismo:** cuando un MM o fondo conocido (Wintermute, Jump, Amber, DWF, GSR, Alameda, etc., etiquetas de
  eth-labels) transfiere un ERC-20 a un exchange, distribuye inventario en las horas siguientes.
- **Por qué tarde:** el perp del token lo ve cuando el inventario llega al libro; seguir esas wallets es trabajo
  que hoy venden Arkham/Nansen.
- **Regla:** transferencia de un token con perp USDT-M en Binance, de wallet MM/fondo a wallet de exchange, por
  ≥ US$1 M (precio del perp al cierre de la hora) → short del perp en h+1h15m, salida 95 velas. Tamaño fijo 1/5 del
  capital por evento, máximo 5 abiertas.
- **Robustez:** umbral US$0,8/1,2 M; salida 76/114 velas.

## Orden de ejecución

1. O1, O2, O3 (Coin Metrics, misma descarga). 2. O4 (BGeometrics). 3. O6, O7, O8 (BigQuery). 4. O5 (datos).
Cada una: commit en `research/r5b-onchain`, entrada en docs/research/experiments-log.md, signal-hypotheses.md
§«Ronda 5B · on-chain», memoria y N vigente actualizado.
