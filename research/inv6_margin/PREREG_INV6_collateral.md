# Pre-registro Inv #6 · recortes del ratio de colateral de Binance (Cross Margin / Portfolio Margin) → corto en el perp · @investigacion · 2026-11-30

Escrito antes de bajar precios. Lo único mirado hasta ahora: títulos y fechas del catálogo 49 del CMS de anuncios de Binance
(«Latest Binance News», 4.531 artículos, `fetch_cms.py`) y el cuerpo de **un** artículo (2026-11-24, ZIL 30 % → 10 %) para conocer
el formato. Ningún precio, funding ni retorno.
Código: `fetch_cms.py` (títulos), `fetch_bodies.py` (cuerpos y tabla antes/después, hora efectiva), `run_collateral.py` (runner).

## Familia y cambio respecto de la cola
Familia 6 de Investigación en `busqueda-continua.md` decía «tasas de interés de margen y ratios de colateral». En los títulos del
catálogo 49 no hay avisos de cambio de tasa de interés de margen (0 títulos con «Interest Rate»; Binance publica las tasas en una
página de datos, no en anuncios), así que esa mitad queda **sin datos** sin correr (+0 al N). Se corre solo la de colateral.

## Mecanismo
Bajar el ratio de colateral de un token en Cross Margin / Portfolio Margin reduce cuánto vale ese token como garantía, a una hora
efectiva conocida (en el cuerpo: «from AAAA-MM-DD HH:MM (UTC)»). Las cuentas que lo usan de colateral quedan con menos margen:
tienen que vender el token, depositar otro activo o cerrar posiciones; las que no lo hacen se liquidan vendiendo el colateral.
Es flujo vendedor forzado de un solo lado, y Binance suele recortar tokens chicos con poca liquidez, donde ese flujo mueve el precio.
Una suba del ratio no fuerza a nadie (solo da más capacidad) y no se opera.

## Movimiento esperado por trade
Tokens chicos con recortes de 10-50 puntos de ratio: si el flujo forzado deja −1 a −3 % de deriva en 1-3 días, el bruto supera
3 × 0,14 %. Si el mercado lo anticipa en el minuto del anuncio, no queda nada (prior medio-bajo).

## Episodios esperados en IS
69 avisos de colateral en los últimos ~600 artículos del catálogo, con 1-10 tokens cada uno; si la serie empieza en 2023-2024 y
cada (aviso, token) con recorte y perp USDT-M es un trade, se esperan 150-400 trades. Episodio independiente = aviso (cesta igual
peso de sus tokens recortados). Si hay < 100 episodios en IS, como mucho débil (CRITERIO §2).
Frecuencia: ~2-3 avisos al mes → 0,5-1 ops/semana como cesta, 1-3 si se cuenta por token.

## No probado antes
Ninguna ronda usó ratios de colateral (grep «collateral/colateral/haircut» en signal-hypotheses.md: 0). 7V usó deslistados (catálogo
161, incluye «Delist and Update the Leverage & Margin Tiers»); familia 29 (tramos de apalancamiento de futuros) se descartó por diseño
sin correr. Inv #2 son desbloqueos. Se excluyen de esta ronda los avisos que además deslistan el token (ya en 7V).

## Hipótesis y variantes (8, N global 843 → 851 (843 releído en contador-intentos.md 06:40 UTC, tras 7X))
Universo: tokens con recorte (After < Before en la tabla Cross Margin / Portfolio Margin) que tengan perp USDT-M con klines en t0.
- **C1 corto en el perp:** entrada en la apertura de la primera barra 1 h que empieza después de t0; salida a H horas.
  Grilla t0 ∈ {publicación del aviso; hora efectiva del recorte} × H ∈ {24 h; 72 h}.
- **C2 corto cubierto contra BTC:** igual que C1 pero con un largo en BTCUSDT por β × nocional (β de 30 días de retornos 1 h,
  calculado con datos anteriores a t0). Mide si el efecto es del token y no del mercado. Misma grilla (4).
Avisos con varios tokens: cesta igual peso. Avisos que solo suben ratios, o sin tabla legible: se omiten (se reporta cuántos).

## Reglas fijas
IS desde el primer aviso disponible → 2026-05-31; OOS desde 2026-06-01, sellado hasta escribir `out/inv6_IS_frozen.json`.
Costo 0,14 % RT por pata + funding real de cada símbolo. Elegida por Sharpe diario IS (capital 1, episodios simultáneos repartidos).
Pruebas: WF 730/182 (si el IS no llega a 730 d + 182 d, WF con 365/91 y se dice), ±20 % de H, costos ×2, mitades, placebo de tiempo
(200 corrimientos de −7 a −180 días del mismo token, misma regla), IS sin los 10 mejores episodios, DSR con el N vigente al correr
(851 o el que haya), corr. diaria con la 6, regímenes (SMA200 de BTC).
Edge = CRITERIO §2 completo; débil = IS > 0 y placebo p ≤ 0,05; refutada si no; sin datos si < 30 episodios con recorte y perp.
Riesgo de ejecución declarado: tokens chicos, spread mayor que 0,14 %; si hay candidata, @validacion lo mide con libro.
