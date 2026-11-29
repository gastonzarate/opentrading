# Ronda 9b-alt · ventajas por información (datos alternativos) — pre-registro (T-37, @quant)

Escrito y commiteado **antes de correr ningún backtest** de esta ronda. Un valor por parámetro, sin grilla.
Los ±20 % se corren solo como robustez y no eligen nada. OOS = desde 2026-06-01, ya mirado en rondas previas
para otras reglas: aquí se reporta pero no elige nada. N vigente antes de esta ronda: 523
(memory/decisiones/n-vigente-dsr.md); cada hipótesis corrida suma 1.

Marco común (igual que T-35/T-36): perpetuos USDT-M de Binance, velas 15m, señal con dato cerrado,
entrada en la apertura de la barra siguiente a la disponibilidad del dato, costo 0,14 % ida y vuelta
+ funding real (y 0,075 % maker como variante de costo), una posición a la vez por par, tamaño igual
por par (1/N_pares del capital), PnL diario mark-to-market, Sharpe sobre serie diaria. IS = inicio de datos → 2026-05-31.
Veredicto: edge si pasa §5.1 (trades ≥100, PnL>0, ambas mitades >0, WF 730/182 Sharpe ≥0,5, costos ×2 ≥0,
DSR v2 ≥0,50 con N vigente, ops/sem últimos 90 d ≥2, |corr| <0,5 con 6, X7, R7c y F1);
refutada si WF Sharpe ≤0 o costos ×2 <0; débil en otro caso; sin datos si el histórico point-in-time no existe gratis.

## Hipótesis consideradas

| # | Idea | Estado | Motivo |
|---|---|---|---|
| A1 | Prima de Coinbase (BTC, ETH) | **se corre** | dato gratis 1h desde 2015, hora exacta |
| A2 | Prima coreana (Upbit KRW vs Binance × USD/KRW) | **se corre** (siguiente run) | Upbit velas públicas; USD/KRW diario de FRED (DEXKOUS) con 1 día de rezago |
| A3 | Flujos diarios de ETF spot BTC | **se corre** si Farside baja por el Chrome de la persona | en ronda 1 quedó data-gated (403 desde el entorno) |
| A4 | Anuncio de listado en Upbit de un token con perp en Binance | **se corre si** el histórico de avisos de Upbit tiene hora | mecanismo de demanda minorista coreana |
| A5 | Anuncio de listado spot en Binance de un token que ya tiene perp | **se corre si** la API CMS de Binance da histórico con hora | |
| D1 | Desbloqueos de tokens | descartada | ya refutada (F4, ronda 1: 1.544 eventos, placebo p=0,57); los 6 pares base no tienen unlocks |
| D2 | Emisión/quema USDT y USDC | descartada | ya probada: stablecoin flow débil (4d) y tesorería Tether refutada (L4) |
| D3 | Depósitos de ballenas a exchanges | descartada | ya refutada (#4, netflow BigQuery) |
| D4 | Copiar grandes cuentas de Hyperliquid | descartada | ya probada (L7, débil/refutada); sin histórico point-in-time de posiciones |
| D5 | Calendario macro (CPI, FOMC) | descartada | el dato se procesa en segundos (no hay rezago informativo) y da ~2 eventos/mes |
| D6 | Skew de opciones Deribit | descartada | sin histórico gratis (F2, data-gated) |
| D7 | Funding, basis, OI | descartada | familia de la 6, F1, F3, F6: fuera de alcance de T-37 |
| D8 | Google Trends / redes sociales | descartada | no hay serie point-in-time intradía; los valores se reescalan retroactivamente |
| D9 | Hashrate / capitulación de mineros | descartada | el hashrate es estimado y se revisa; diario y lento (no da 2 ops/sem) |

## A1 · Prima de Coinbase

- **Dato:** velas 1h de Coinbase Exchange BTC-USD y ETH-USD (`api.exchange.coinbase.com/products/{p}/candles`, pública, sin clave), desde 2020-01-01 (hay desde 2015/2016). La vela de la hora h se conoce al cierre h+1h:00 UTC.
- **Mecanismo:** el flujo de compra/venta de EE.UU. (instituciones, ETF, tesorerías) entra por Coinbase en USD; el precio del perp offshore en Binance lo sigue con rezago porque el arbitraje USD↔USDT pasa por rieles fiat y por pocos arbitrajistas. Una prima anómala de Coinbase indica demanda spot informada que todavía no llegó al perp.
- **Regla:** P_h = close_CB(h) / close_Binance_perp(h) − 1 (cierre de la última vela 15m de la hora). z_h = (P_h − media(P, últimas 168 h)) / desvío(P, últimas 168 h). Si z_h ≥ +2 → long del perp; si z_h ≤ −2 → short. La señal se decide en la vela 15m que cierra a h+1h:15 (15 min de margen por latencia del dato), entrada en la apertura de la siguiente, salida 16 velas (4 h) después. Una posición a la vez por par.
- **Pares:** BTCUSDT, ETHUSDT. Tamaño 1/2 del capital por par.
- **Robustez ±20 % (no elige):** umbral 1,6 / 2,4; ventana 134 / 202 h; salida 13 / 19 velas.

## A2 · Prima coreana

- **Dato:** velas 1h de Upbit KRW-BTC y KRW-ETH (`api.upbit.com/v1/candles/minutes/60`, pública); USD/KRW diario FRED DEXKOUS. Enmienda antes de correr: DEXKOUS sale en el H.10 semanal (lunes, semana previa), así que se usa el valor con **10 días corridos de rezago** (USDKRW_{d−10}, último disponible con ffill); el z de 168 h absorbe el nivel.
- **Mecanismo:** el control de capitales coreano impide el arbitraje directo; la demanda minorista coreana empuja la prima y su variación anticipa flujo que luego se filtra a los mercados en USDT por los pocos arbitrajistas autorizados.
- **Regla:** K_h = close_Upbit(h) / (close_Binance_perp(h) × USDKRW_{d−10}) − 1; z sobre 168 h como A1; z ≥ +2 → long, z ≤ −2 → short; misma latencia (15 min), salida a 4 h, una posición por par. Pares BTCUSDT, ETHUSDT. Robustez igual que A1.

## A3 · Flujos de ETF spot de BTC

- **Dato:** flujo neto diario total (US$ M) de ETF spot BTC de EE.UU., farside.co.uk, desde 2024-01-11. Se considera público a las 00:00 UTC del día t+1 (los últimos emisores reportan tras el cierre de EE.UU.).
- **Mecanismo:** el flujo de ETF del día t obliga a los emisores/AP a comprar o vender BTC spot en t y t+1 (creación en efectivo con rezago); además es un dato de demanda institucional que el perp incorpora a lo largo del día siguiente.
- **Regla:** si flujo_t ≥ +US$100 M → long BTCUSDT; si ≤ −US$100 M → short. Entrada en la apertura de la vela 15m de las 13:30 UTC de t+1 (apertura de EE.UU., margen para la publicación), salida 24 h después. Tamaño 100 % en BTCUSDT. Robustez: umbral 80 / 120; salida 19,2 h / 28,8 h (77 / 115 velas).
- Histórico IS ≈ 2,4 años: el WF 730/182 tiene un solo segmento; se reporta así.

## A4 · Listado en Upbit (KRW) de un token con perp en Binance

- **Dato:** avisos de Upbit (título y hora de publicación). Se verifica si hay histórico con hora; si no, **sin datos**.
- **Mecanismo:** el listado en KRW abre el token a la demanda minorista coreana; el perp de Binance sube pero con rezago de minutos a horas.
- **Regla:** long del perp USDT-M del token en la apertura de la vela 15m siguiente a la hora del aviso + 15 min, salida 24 h después. Tamaño fijo 1/5 del capital por evento.

## A5 · Listado spot en Binance de un token que ya tiene perp

- **Dato:** avisos de la categoría «New Cryptocurrency Listing» de Binance (API CMS pública), con hora de publicación. Si no hay histórico, **sin datos**.
- **Mecanismo:** el listado spot amplía el acceso de compradores sin apalancamiento; el perp ya cotiza y descuenta parte, pero la demanda spot llega en las horas siguientes.
- **Regla:** long del perp en la vela 15m siguiente al aviso + 15 min, salida 24 h después. Tamaño 1/5 del capital por evento.
