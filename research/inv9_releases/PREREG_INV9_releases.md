# PREREG Inv #9 · familia Investigación 10 · releases de nodo en GitHub → perp cubierto con β·BTC

Escrito antes de mirar cualquier precio alrededor de las releases. Hecho antes de escribir esto: sólo el conteo de
episodios por fecha y clase (fetch_releases.py → out_count.json), que manda la regla de busqueda-continua.md (≥ 100).

## Hipótesis y mecanismo
Retraso de información: la publicación de una versión del nodo (y con ella mejoras, activaciones y hard forks) se ve en
GitHub, no en las pantallas de los traders de perps. Si el mercado la incorpora tarde, el token sigue subiendo frente a BTC
durante días después de la release. Más fuerte en las «mayores» (salto de minor o major) que en los parches.

## Datos y universo (fijados)
- 47 repos de Inv #8 (repos.json; ICX sin repo público). GitHub Releases vía API, `published_at` (hora pública), sin
  drafts ni prereleases. Conteo previo IS (2020-01-01 → 2026-05-31, perp vivo ese día, 1 episodio por token y día):
  1.072 mayores, 1.950 menores, 255 sin versión (no se usan). OOS: 117 mayores, 185 menores.
- Clase: versión con patch = 0 (x.y.0 o x.0) = «mayor»; patch > 0 = «menor». Día con mayor y menor cuenta como mayor.
- Precios: cierres diarios UTC y funding de ~/.cache/opentrading_round5/allperps_daily.pkl (los de Inv #8).

## Regla
- Evento en el día d (UTC de published_at). Entrada al cierre de d (00:00 UTC de d+1): largo 1 en el perp del token y
  corto β en BTCUSDT; β = cov/var de retornos diarios del token contra BTC en los 90 días previos a d (acotado a [0, 3];
  si hay < 60 datos, β = 1). Salida al cierre de d + H.
- Sin solapamiento por token: si el token ya tiene una posición abierta, el evento se ignora.
- Variantes: clase ∈ {mayor, menor} × H ∈ {3, 10} días = **4 variantes, N 873 → 877**. BTCUSDT como token: sin cobertura
  (β = 0) para no anular la pata.
- Costos: 0,14 % ida y vuelta por pata sobre el nocional (largo 1 + corto β) y funding real diario de las dos patas.
- Cartera: retorno diario = media de las posiciones abiertas ese día (peso 1/n, n = abiertas); métricas por trade y
  Sharpe anualizado de la serie diaria (√365).

## Pruebas (mismas para las 4)
- IS hasta 2026-05-31. OOS 2026-06-01 → 2026-10-31 sellado: se mira una vez con la variante de mejor Sharpe IS.
- Placebo: 200 réplicas moviendo cada evento a un día al azar del mismo token con perp vivo en IS; p = fracción con
  neto medio por trade ≥ real.
- WF 730/182 eligiendo entre las 4 por Sharpe de entrenamiento; ×2 costos; mitades del IS; sin los 10 mejores trades;
  DSR con N 877.
- Filtros T-53/T-54: bruto ≥ 0,4 % por trade; ≥ 100 episodios en IS.

## Veredicto
Edge (pasa a @validacion) sólo si: neto IS > 0 con SR IS ≥ 1, placebo p ≤ 0,05, WF > 0, las dos mitades > 0, sin top-10
> 0, ×2 costos > 0, bruto ≥ 0,4 % y OOS no negativo. Débil si neto > 0 y falla alguna. Refutada si neto ≤ 0 o placebo
p > 0,2.
