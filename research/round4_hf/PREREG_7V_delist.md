# Pre-registro ronda 7V · anuncios de deslistado de Binance → corto en el perp (familia 28 del log = «27 deslistados» de T-55) · @quant · 2026-11-30

Escrito antes de correr (los datos se están bajando; no se miró ningún precio). Código: `r7v_run.py`.
Datos: lista pública de anuncios de Binance, catálogo 161 «Delisting» (bapi cms, 447 artículos, hora exacta de publicación),
cuerpo de cada artículo para sacar los símbolos; klines 1 h y funding USDT-M de data.binance.vision (meses del anuncio y +12 días).
Fuera de los 6 pares del encargo: T-55 lo pide explícitamente; si diera edge, @validacion decide si el universo es operable.

## Mecanismo
Flujo forzado: (a) un deslistado del perp obliga a cerrar todo el OI antes del settlement; los market makers retiran liquidez y
los largos (mayoría minorista) venden; (b) un deslistado spot quita el principal mercado de la moneda y fondos/custodios venden.
Ambos empujan el precio abajo después del anuncio, no solo en el minuto del anuncio.

## Movimiento esperado por trade
Monedas pequeñas que caen 10-30 % tras el anuncio; si después de la primera hora queda una deriva de −2 a −5 % en 1-3 días,
el bruto supera con holgura 3 × 0,14 %. El funding de estas monedas suele ser muy negativo (el corto paga): se cobra real.

## Episodios independientes esperados en IS
74 anuncios de deslistado de futuros y ~50-80 de spot desde 2021. Un anuncio con varios símbolos = 1 episodio (cesta igual peso).
Ninguna de las dos variantes llega a 100 episodios: por CRITERIO §2 no puede ser edge, como mucho débil. Se corre igual porque
T-55 la pide y porque un débil fuerte justificaría juntar ambos universos en una ronda posterior (que sumaría al N).

## No probado antes
Ninguna ronda usó anuncios de deslistado. H18 (4c) y la familia 26 descartada son listados nuevos, el otro extremo.

## Hipótesis y variantes (4, N global 819 → 823)
- **D1 corto tras anuncio:** decisión con la hora de publicación t0; entrada en la apertura de la primera barra 1 h que empieza
  después de t0 (ejecución en la barra siguiente); salida a H horas o 2 h antes de la última barra disponible del símbolo, lo
  que ocurra primero. Grilla universo ∈ {futuros (perp deslistado); spot (moneda deslistada en spot y con perp USDT-M)} × H ∈ {24 h; 72 h}.
- Si el símbolo no tiene klines del perp en t0 (no existe o ya cerrado), se omite.

## Reglas fijas
IS 2021-01-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta escribir `out/r7v_IS_frozen.json`. Costo 0,14 % RT + funding
real del símbolo. Mejor por Sharpe diario IS (capital 1, cesta igual peso por episodio, episodios simultáneos repartidos).
WF 730/182, ±20 % de H, costos ×2, mitades, placebo de tiempo (50 corrimientos de −7 a −180 días del mismo símbolo, misma regla),
DSR con N 823, IS sin los 10 mejores episodios, corr. con la 6.
Edge = CRITERIO §2 y neto ≥ 0,42 %/trade (imposible por episodios, ver arriba); débil = IS > 0 y placebo p ≤ 0,05; refutada si no.
Riesgo de ejecución declarado: Binance pasa estos perps a reduce-only cerca del settlement y el spread es amplio; el 0,14 % es optimista.
