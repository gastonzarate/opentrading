# PREREG 8D · posicionamiento de gestores de activos en CME (CFTC TFF) → BTC/ETH (familia 39) · @quant · 2026-11-30

Escrito y commiteado antes de cruzar el reporte con ningún precio (solo se bajaron los zips de la CFTC). N global 877 → 881 (4 variantes), releído en contador-intentos.md y n-vigente-dsr.md a las 07:08 UTC.

## Mecanismo (retraso de información + flujo que persiste)
El reporte Traders in Financial Futures de la CFTC (contrato Bitcoin CME, código 133741) da las posiciones del martes y sale el viernes 15:30 hora de Nueva York (19:30/20:30 UTC). Los gestores de activos (Asset Manager/Institutional) asignan de a poco: un aumento grande de su neto largo marca una asignación en curso que sigue comprando la semana siguiente (y al revés). El mercado cripto minorista no lee el COT; el dato llega con 3 días de retraso y se opera desde el cierre del viernes.

## Datos
- CFTC `fut_fin_txt_YYYY.zip` 2020-2026 (gratis). AM_net = (Asset_Mgr_Long − Asset_Mgr_Short) / Open_Interest_All.
- Señal semanal: Δ = AM_net(t) − AM_net(t−1); z = Δ / desvío de Δ en las 52 semanas previas (mín. 26, sin incluir t).
- Hora de la señal: cierre de la barra de 1 h que empieza a las 20:00 UTC del viernes de la semana del reporte (entrada 21:00 UTC). Si la semana tiene un feriado federal de EE. UU. (lun-vie), la señal pasa al lunes siguiente 20:00 UTC. Se descartan los reportes del cierre del gobierno de EE. UU. (fechas de reporte 2025-09-30 a 2025-11-25, publicados con semanas de atraso).
- Binance: velas de 1 h BTCUSDT y ETHUSDT (las de 7Q/8B) y funding real. Costo 0,14 % ida y vuelta + funding.

## Reglas y variantes declaradas (4)
C1: z ≥ +k → largo BTCUSDT y ETHUSDT (1/2 cada uno); z ≤ −k → corto. Salida a H horas. k ∈ {0 (siempre dentro, por signo); 0,5} × H ∈ {72; 120}. Se elige la mejor por Sharpe diario IS.

## Períodos y controles
- IS 2021-06-01 → 2026-05-31. OOS desde 2026-06-01 sellado: se calcula después de escribir `out/r8d_IS_frozen.json`.
- Placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), ±20 % de k y H, costos ×2, mitades, toro/oso (BTC vs SMA200), sin los 10 mejores días, por lado, WF 730/182 entre las 4, DSR con N 881, corr. diaria con la 6.
- Versión cubierta con BTC: no aplica, la señal es de dirección del mercado (BTC CME). Control equivalente: el resultado por lado frente a largo/corto a ciegas del mismo tamaño y duración (placebo de tiempo) y el PnL en toro/oso.
- Episodios independientes = semanas con señal. Estimado IS: k 0 ≈ 250, k 0,5 ≈ 150. Si la elegida tiene < 100, no puede ser candidata.

## Movimiento esperado y veredicto
Retorno semanal de BTC ~8 % de desvío; con una correlación de rango de 0,05-0,08 el bruto esperado es 0,4-0,6 %/trade. Edge solo si bruto ≥ 0,4 %/trade, neto > 0, placebo p ≤ 0,05, WF > 0, sin los 10 mejores días > 0 y OOS > 0; débil si IS > 0 y placebo p ≤ 0,05; si no, refutada.

## No probado antes
Ni signal-hypotheses.md, ni busqueda-continua.md, ni el manifiesto de 342 variantes de la ronda 3 mencionan CFTC, COT ni Commitments of Traders. S4/A3 (flujos diarios de ETF spot) miden otra cosa (creaciones/redenciones, no futuros CME, y con historia desde 2024). No toca funding ni la 6.

## Adenda 07:07 UTC · C2 (familia 40), escrita antes de correrla, después de ver C1 (refutada)
Mecanismo distinto con el mismo reporte (flujo forzado): los fondos apalancados (Leveraged Funds) en CME están casi siempre cortos por el basis trade (largo spot/ETF, corto futuro). Cuando el corto se achica fuerte en una semana, el trade se está desarmando: venden el spot/ETF que tenían, presión vendedora que sigue los días siguientes. Al revés, un corto que crece fuerte marca compras de spot para armar el trade.
LF_net = (Lev_Money_Long − Lev_Money_Short) / Open_Interest_All; z como en C1. Regla C2: z ≥ +k (el corto se achica) → corto BTC/ETH; z ≤ −k → largo. k ∈ {0; 0,5} × H ∈ {72; 120}: 4 variantes, N 881 → 885. Mismos horarios, controles, períodos y veredicto que C1. Episodios IS estimados: k 0 ≈ 250, k 0,5 ≈ 120.
No probado antes: igual que C1; 7J/7K midieron la base en Binance, no el posicionamiento CME.
