# PREREG 7R · ventana del fixing CF Benchmarks (BRR) de los ETF spot · familia 23 · @quant

Escrito 2026-11-30 05:50 UTC, antes de correr. N global 795 → **799** (4 variantes).

## Mecanismo (por qué el mercado reacciona tarde)
Los ETF spot de BTC (desde 2024-01-11) y ETH (desde 2024-07-23) valúan su NAV con el índice CF Benchmarks
(BRR/ETHUSD_RR), calculado con trades de 15:00-16:00 hora de Londres. Los participantes autorizados y los
emisores compran o venden spot dentro de esa ventana para crear o redimir al precio del fixing. Es flujo
sin información concentrado en una hora fija: empuja el precio durante la ventana y se deshace después,
como en el fixing de las 16:00 de divisas (Evans 2018, Melvin y Prins 2015). Lo arbitran poco porque el
tamaño del flujo no se conoce hasta el día siguiente (flujos publicados tras el cierre).

## No probado antes
H3 (ronda 4) momentum de sesión por precio; S1-S5 (6D) estacionalidad horaria sin la hora del fixing; S4/A3
flujos diarios de ETF (dato del día anterior); M1-M2 (7M) prima de Coinbase en la apertura de EE. UU.;
familia 22 (rebalanceo de ETF apalancados al cierre, 20:00 UTC) descartada por diseño. Ninguna usó la ventana
15-16 h de Londres.

## Regla (datos cerrados, ejecución en la barra siguiente)
- Pares: BTCUSDT (desde 2024-01-11), ETHUSDT (desde 2024-07-23). Velas 1 h USDT-M.
- Barra del fixing: la vela de 1 h que empieza a las 15:00 Europe/London (15:00 UTC en invierno, 14:00 UTC en
  verano), lunes a viernes (feriados de EE. UU. no se excluyen; declarado).
- r = close/open − 1 de esa barra; sd = desvío de r de 1 h en 720 barras.
- Si |r| ≥ k·sd: al cierre de la barra, posición −sign(r) (reversión), entrada en la apertura siguiente
  (16:00 Londres), salida tras H horas.
- Variantes: k ∈ {1,0; 1,5} × H ∈ {4; 12} = 4.
- Costos 0,14 % ida y vuelta + funding real. Elección por Sharpe diario IS; IS hasta 2026-05-31, OOS desde
  2026-06-01 sellado hasta congelar la variante.

## Controles (no suman a N)
- Falsación del mecanismo: la misma regla en BTC antes de los ETF (2021-06-01 → 2024-01-10) debe ganar
  bastante menos que después. Si gana igual, no es el fixing.
- Placebo de hora: la misma regla en las otras 23 horas del día (media y percentil de la hora real).
- ±20 % de k y H, costos ×2, mitades, toro/oso (BTC vs SMA200), sin 10 mejores días, corr. diaria con la 6.
- Walk-forward 730/182 (con IS desde 2024-01 da un solo tramo de prueba; declarado como límite).

## Movimiento esperado y prior
|r| ≥ 1 sd en 1 h de BTC ≈ 0,5-1 %; si se devuelve un 30-50 %, bruto 0,2-0,4 %/trade, en el borde de 3 × costo.
~1-1,5 ops/sem entre los dos pares. Prior bajo-medio. Veredicto: edge solo si pasa §2 de CRITERIO.md.
