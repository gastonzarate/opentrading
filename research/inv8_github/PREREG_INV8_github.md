# PREREG Inv #8 · Actividad de desarrollo en GitHub → sección cruzada semanal de perps (D1-D2)

Escrito 2026-11-30 antes de correr el backtest. Familia 8 de la cola de Investigación (busqueda-continua.md). T-61.

## Hipótesis y mecanismo
La aceleración de la actividad de desarrollo del repo principal de una cadena (más trabajo integrado a la rama por default
que en su propio pasado reciente) anticipa lanzamientos y mejoras; es información pública que los traders de perps no siguen,
así que entra al precio con semanas de retraso. Predicción: largo en las cadenas con mayor aceleración, corto en las de menor.
No probado antes: ninguna ronda (1-9, 5A-5C, 6B-6D, 7E-7Y, Inv #2-#7; manifiesto de 342 variantes de la ronda 3) usó GitHub.

## Universo y repos (fijados antes de mirar precios ni actividad)
Criterio: cadenas L1/L2 con perp USDT-M en Binance cuyo nodo/protocolo principal es público en GitHub; un repo por token, el
repo del nodo oficial de la organización del proyecto. Fuera: tokens de aplicación (repo ambiguo), cadenas en GitLab (XTZ, BCH,
RUNE), tokens que comparten repo (KSM). Lista exacta: `repos.json` (48 tokens), sin cambios después de este commit.
Un token entra a la sección cruzada la semana en que tiene perp vivo (cierre diario en allperps_daily.pkl) y ≥ 30 semanas
de historia de aterrizajes.

## Point-in-time
- Unidad: «aterrizaje» = commit de la cadena first-parent de la rama por default (merge o squash). Se usa su committer date.
  Los commits que trae un merge cuentan en la fecha del merge, no en la suya (ver fetch_github.py), así que un commit
  antedatado en una rama no adelanta información.
- No hay fecha pública de push para toda la historia (la API de eventos da 90 días; GH Archive no se baja en este run), y el
  committer date del merge también se puede fijar a mano: retraso de seguridad de 7 días (lo que se usa el lunes t
  son aterrizajes con fecha ≤ t − 7 d).
- Importaciones de historia (un aterrizaje que trae > 500 commits, p. ej. el monorepo polkadot-sdk en 2023) cuentan como
  1 aterrizaje y no suman autores.

## Señal
Semana = lunes 00:00 UTC. Para cada token, con datos hasta t − 7 d:
- D1 (aterrizajes): a = log(1 + aterrizajes de las últimas 4 semanas) − log(1 + promedio por bloque de 4 semanas de las 26
  semanas previas).
- D2 (autores): lo mismo con autores únicos (email) de los commits aterrizados en cada ventana de 4 semanas vs el promedio de
  autores únicos por bloque de 4 semanas en las 26 previas.
Cartera: con ≥ 10 tokens elegibles, largo el tercio de mayor a (0,5 del capital repartido igual) y corto el tercio de menor
(−0,5), neutral en dólares. Rebalanceo cada H semanas (posición tomada al cierre del domingo, harness de Inv #4 W1).

## Variantes (4): D1, D2 × H ∈ {1, 4} semanas. N 863 → 867 al pre-registrar; DSR v2 con el N vigente al correr.

## Reglas de siempre
- Costo 0,14 % ida y vuelta por pata sobre el giro + funding real diario. IS hasta 2026-05-31; OOS 2026-06-01 → 2026-10-31
  sellado (se mira una vez, con la variante elegida por Sharpe IS).
- Placebo: 200 permutaciones de la señal entre tokens en cada rebalanceo (p = fracción con Sharpe IS ≥ real).
- WF 730/182 eligiendo por Sharpe en entrenamiento; ×2 costos; ±20 % en la ventana de 26 semanas; mitades del IS; IS sin
  las 10 mejores semanas (episodio = rebalanceo); beta frente a BTC de la cartera diaria.
- Filtros T-53/T-54: bruto ≥ 0,4 % por rebalanceo sobre el capital; ≥ 100 rebalanceos independientes en IS (H 1: ~230;
  H 4: ~58, así que H 4 solo puede ser «débil» como máximo). Criterio de candidata: CRITERIO.md §2.
