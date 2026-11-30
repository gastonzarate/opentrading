# PREREG 7Y · capitulación o squeeze de mercado entero (familia 33) · @quant · 2026-11-30

Escrito y commiteado antes de correr `r7y_run.py`. N global 851 → 855 (4 variantes).

## Mecanismo (flujo forzado)
Cuando 5 o más de los 6 pares hacen en la misma barra de 1 h un movimiento extremo en la misma dirección, la causa probable es una cascada
de liquidaciones en margen cruzado y Portfolio Margin: al caer el colateral, el motor de riesgo cierra todas las posiciones de la cuenta a la vez,
en todos los pares, sin información propia de cada moneda. Ese flujo forzado lleva los precios más allá del valor y se devuelve en horas,
cuando terminan las liquidaciones. Lo mismo al alza con cortos liquidados (squeeze).

## Regla
- Barras de 1 h, 6 pares (BTC, ETH, SOL, BNB, XRP, DOGE USDT-M). z_i = ret_1h_i / σ(ret_1h_i, 168 barras previas, sin la actual).
- Evento bajista: n(z_i ≤ −k) ≥ 5 → largo en los 6 pares. Evento alcista: n(z_i ≥ +k) ≥ 5 → corto en los 6 pares.
- Entrada en la apertura de la barra siguiente, salida a H horas. Una posición por par. Costo 0,14 % ida y vuelta + funding real.

## Variantes declaradas (4)
(k, H) ∈ {(2, 6), (2, 24), (3, 6), (3, 24)}. Se elige por Sharpe diario IS.

## Períodos y controles
- IS 2021-06-01 → 2026-05-31. OOS desde 2026-06-01 sellado: se calcula después de escribir `out/r7y_IS_frozen.json`.
- Placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), ±20 % de k y H, costos ×2, mitades, toro/oso, sin los 10 mejores días,
  WF 730/182 entre las 4, DSR con N 855, corr. diaria con la 6, lado largo vs corto por separado.
- Episodios independientes: eventos separados > 4 h.

## Movimiento esperado y filtros de diseño
Rebote de 0,5-2 % en 6-24 h tras la cascada. Episodios IS estimados: k 2 ≈ 200-400, k 3 ≈ 80-150 (si k 3 da < 100 episodios, no puede ser candidata).
Veredicto: edge solo si bruto ≥ 0,4 %/trade, neto > 0, placebo p ≤ 0,05, WF > 0, sin los 10 mejores días > 0 y OOS > 0; débil si IS > 0 y placebo p ≤ 0,05; si no, refutada.

## No probado antes
H1/H2 (ronda 4) revertían el extremo de cada par por separado (z ≤ −k en un par, 2-8 barras) y quedaron refutadas; 7F revirtió el shock
residual frente a BTC (lo contrario: lo propio de una alt); M7/H8 caídas de OI. Ninguna ronda condicionó a que el extremo sea simultáneo en
casi todo el mercado ni usó 24 h. Riesgo de solapamiento con H1: los eventos de 7Y son un subconjunto de los de H1 k 2-3; prior bajo-medio.
