# Pre-registro ronda 7W · anuncios de listado spot (Upbit KRW y Binance) de monedas que ya tienen perp USDT-M (familia 30) · @quant · 2026-11-30

Escrito antes de correr (solo se bajaron los avisos para contar episodios; no se miró ningún precio). Código: `r7w_run.py`.
Datos: avisos de la categoría «거래» de Upbit (`api-manager.upbit.com/api/v1/announcements`, `first_listed_at` con hora KST),
catálogo 48 «New Cryptocurrency Listing» de Binance (bapi cms, `releaseDate` en ms); klines 1 h y funding USDT-M de data.binance.vision.
Fuera de los 6 pares del encargo (BTC, ETH, SOL, BNB, XRP y DOGE nunca se listan de nuevo): si diera edge, @validacion decide si el universo es operable.

## Mecanismo
Flujo de compra concentrado y de un solo lado: un listado en el mercado KRW de Upbit abre la moneda a minoristas coreanos
(o un listado spot en Binance a su base de usuarios). El salto del anuncio ocurre en minutos y la ejecución en la barra
siguiente no lo captura. Lo que se prueba es la deriva posterior en el perp: o se revierte (la compra minorista se agota y
los que estaban largos venden en la noticia) o sigue (el flujo del mercado nuevo tarda horas en llegar, sobre todo en Upbit,
donde la cotización empieza 1-3 h después del aviso).

## Movimiento esperado por trade
Monedas medianas que saltan 10-40 % en minutos. Una reversión o continuación de 2-5 % en 24 h supera 3 × 0,14 %.

## Episodios independientes
Upbit: avisos «신규 거래지원 안내» o «디지털 자산 추가» cuyo título incluye KRW. Binance: títulos «Binance Will List …» y
«Binance Will Add … on … Spot» (excluye futuros, margin, earn, convert, bStocks, TradFi). Un aviso con varios símbolos = 1
episodio (cesta igual peso). Solo cuentan los símbolos con perp USDT-M ya cotizando: klines 1 h del perp en t0 − 24 h.
Si alguna fuente tiene < 100 episodios en IS, esa variante como mucho puede ser débil (CRITERIO §2).

## No probado antes
H18 (4c) y la familia 26 son listados nuevos de perps (la moneda empieza a cotizar en el perp). Acá el perp ya existe y el
evento es el listado spot en otra plaza. Ninguna ronda usó avisos de Upbit.

## Hipótesis y variantes (4, N global 823 → 827)
- **L1:** decisión con la hora de publicación t0; entrada en la apertura de la primera barra 1 h que empieza después de t0;
  salida a 24 h. Grilla fuente ∈ {Upbit KRW; Binance spot} × dirección ∈ {revertir = corto; seguir = largo}.
- Un símbolo listado a la vez en Upbit y Binance dentro de 24 h queda en ambas fuentes (son variantes distintas, no se suman).

## Reglas fijas
IS 2021-01-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir `out/r7w_IS_frozen.json`. Costo 0,14 % RT + funding
real del símbolo. Mejor por Sharpe diario IS (capital 1, cesta igual peso por episodio, episodios simultáneos repartidos).
WF 730/182, ±20 % de H (19 h y 29 h), costos ×2, mitades, placebo de tiempo (50 corrimientos de −7 a −180 días, misma regla),
DSR con N 827, IS sin los 10 mejores episodios, corr. diaria con la 6.
Edge = CRITERIO §2 y neto ≥ 0,42 %/trade; débil = IS > 0 y placebo p ≤ 0,05; refutada si no.
Riesgo de ejecución declarado: el spread y el slippage en la primera hora tras un salto de 20 % superan el 0,14 %.
