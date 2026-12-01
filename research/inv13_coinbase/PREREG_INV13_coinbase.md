# PREREG familia Investigación 13 · listados spot USD en Coinbase de monedas con perp USDT-M

Escrito antes de bajar o mirar precios del perp alrededor de los listados. Hecho antes: sólo el conteo de episodios por
fecha (../inv9_releases/count_coinbase.py → out_coinbase.json, commit 77f2ad2): 144 en IS, 3 en OOS.

## Hipótesis y mecanismo
Retraso de información y flujo nuevo: la demanda minorista de EE. UU. sólo llega cuando abre el libro USD de Coinbase.
- «Seguir» (largo): el perp de Binance incorpora esa demanda con horas de retraso.
- «Revertir» (corto): el salto del listado lo hace flujo minorista sin información y se deshace en 1 día.
Las dos direcciones cuentan como variantes (no se elige después de mirar).

## Datos (fijados)
- Episodios: filas `episodio = true` de out_coinbase.json (primera vela diaria de <BASE>-USD posterior al primer día del
  perp). Hora del inicio: primera vela de 1 h de Coinbase Exchange (API pública) en el día de cb_first → t0.
  Point-in-time: t0 es la hora pública de apertura del libro; la primera vela se ve al cerrar, entrada en t0 + 1 h.
- Perp: velas de 1 h de Binance USDⓈ-M (fapi/v1/klines, 1.500 velas desde t0 − 45 d). Funding real (eventos de
  allperps_daily.pkl, `funding`) entre entrada y salida. β contra BTC: 90 días diarios antes de t0, acotado [0, 3]
  (< 60 datos → 1).
- IS hasta 2026-05-31; OOS 2026-06-01 → 2026-10-31 sellado (3 episodios: se reportan, no deciden).

## Regla
- Entrada a la apertura de la vela de 1 h que empieza en t0 + 1 h. Salida a la apertura de t0 + 1 h + H.
- Variantes: dirección ∈ {seguir, revertir} × H ∈ {4 h, 24 h} = **4 variantes, N 877 → 881**.
- Versión principal sin cubrir (en 4-24 h el β importa poco); robustez obligatoria cubierta con β·BTC (no suma N).
- Costos: 0,14 % ida y vuelta por pata sobre el nocional + funding real de las patas.

## Pruebas
- Placebo local (no hay 1 h de toda la historia): 200 réplicas; cada episodio se mueve a una hora al azar del mismo
  token dentro de su ventana de 1.500 velas, fuera de ±72 h de t0; p = fracción con neto medio ≥ real.
- Sin los 10 mejores episodios; ×2 costos; cubierta con β·BTC.
- **Corte por fecha (pedido de @lead):** el neto medio tiene que ser > 0 en el tramo anterior a 2025 (73 episodios) y en
  2025-2026 (71), no sólo en el agregado.
- DSR con N 881 sobre la serie de trades (métrica de Inv #9, sin cambios). Filtros T-53/T-54: bruto ≥ 0,4 %/trade.

## Veredicto
Edge (pasa a @validacion) sólo si: neto IS > 0, placebo p ≤ 0,05, sin top-10 > 0, ×2 costos > 0, cubierta > 0, los dos
tramos por fecha > 0 y bruto ≥ 0,4 %. Débil si neto > 0 y falla alguna. Refutada si neto ≤ 0 o placebo p > 0,2.
Frecuencia esperada: ~0,4 episodios/semana; aunque pase, aporta poco a 5 ops/semana (se reporta).
