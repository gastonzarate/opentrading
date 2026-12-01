# Pre-registro Inv #7 · propuestas de gobernanza aprobadas (fee switch, recompras, quema, emisión) → largo en el perp · @investigacion · 2026-11-30

Escrito antes de bajar precios. Lo único mirado: metadatos de Snapshot (título, inicio/fin, votos, opciones y puntajes) de 13.637
propuestas cerradas en una lista fija de 56 espacios de tokens con perp USDT-M posible (`fetch_snapshot.py`, lista escrita antes de
mirar títulos) y los conteos de `parse_events.py`. Ningún precio, funding ni retorno.

## Familia
Familia 7 de Investigación en `busqueda-continua.md`. Solo Snapshot (API GraphQL pública, sin key). Tally (on-chain) queda fuera:
pide key y en los tokens de la lista (UNI, COMP, ENS, ARB, OP) las votaciones on-chain llegan después de un temperature check de
Snapshot que ya está en la muestra.

## Mecanismo
Una propuesta aprobada que activa fees para el token, recompra o quema, o baja la emisión, sube el flujo de caja esperado o baja la
oferta futura. El dato está en foros y en Snapshot, no en pantallas de trading, así que el perp lo incorpora con días de retraso.

## Movimiento esperado
+2 a +5 % de deriva en 3-7 días en tokens DeFi medianos; bruto ≥ 3 × 0,14 % si existe. Prior bajo: muchas aprobaciones son
esperadas desde la apertura del voto (el resultado se ve en vivo).

## Universo y episodios (fijados con conteos, sin retornos)
- Título con KW = `fee switch|protocol fee|fee activation|activate fees|buyback|buy-back|buy back|burn|revenue shar|emission|
  inflation|tokenomics|staking reward|fee distribution|distribute fees|fee sharing|value accrual`.
- Sin palabra de rutina `weekly|monthly|gauge|epoch` (votos de gauge de BAL/CVX y quemas mensuales de CAKE no son noticia): −54.
- votes ≥ 100 (espacios con spam o votos internos): −205.
- Aprobada: la opción con más puntaje empieza con yes/for/approve/… (`YES` en `parse_events.py`): −97.
- Episodio = (token, día UTC de cierre). Resultado: 101 episodios, 97 en IS, 4 en OOS, 15 tokens (CAKE 25, AAVE 25, BAL 10,
  UNI 9, …). Los tokens sin perp en t0 se caen en el runner.
- **Con < 100 episodios en IS, como mucho débil (CRITERIO §2). Con 4 episodios OOS, el OOS no se puede juzgar.** Se corre igual
  porque la idea no se descarta sin probarla; frecuencia esperada ≈ 0,3 ops/semana (2025-26: ~0,1).

## Hipótesis y variantes (4, N global 859 → 863, 859 releído en contador-intentos.md 05:55 UTC, tras 8B)
- **G1 largo en el perp** desde la apertura de la primera barra 1 h después del fin de la votación, salida a H ∈ {72 h, 168 h}.
- **G2 largo cubierto:** igual con corto en BTCUSDT por β × nocional (β 30 d de retornos 1 h previos a t0). Misma grilla.

## Reglas fijas (iguales a Inv #6)
IS → 2026-05-31; OOS desde 2026-06-01, sellado hasta `out/inv7_IS_frozen.json`. Costo 0,14 % RT por pata + funding real.
Elegida por Sharpe diario IS. Controles: ±20 % de H, costos ×2, mitades, WF 730/182, placebo de tiempo (200 corrimientos de −7 a
−180 días del mismo token), IS sin los 10 mejores episodios, DSR con el N vigente al correr, corr. con la 6, regímenes SMA200.
Edge = CRITERIO §2 completo; débil = IS > 0 y placebo p ≤ 0,05; refutada si no; sin datos si < 30 episodios con perp en IS.
