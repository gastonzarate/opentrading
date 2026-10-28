# Relevamiento de datos K2-19…K2-24 (T3, apoyo a T5) — sin tests escritos

Sondeo del 2026-10-28 con el cliente HTTP del harness (40107ac). Ninguna requiere EDGAR.

| ID | fuente | resultado | notas para el test |
|---|---|---|---|
| K2-19 dificultad BTC | `https://mempool.space/api/v1/mining/difficulty-adjustments/all` | 200, 21 KB: [timestamp, height, difficulty, ratio] por ajuste | fecha real del ajuste = timestamp del bloque (conocida al minarse; la fecha se estima días antes, pero el *tamaño* solo se conoce en el ajuste). Alternativa `api.blockchain.info/charts/difficulty` (200, diario, 2009→). ~280 ajustes: n suficiente para evento. |
| K2-20 registries | npm `registry.npmjs.org/<pkg>` (campo `time` con fecha de cada versión), PyPI `pypi.org/pypi/<pkg>/json`, crates.io API | 200 (paquetes grandes pesan 1-12 MB) | el mapa paquete↔token es manual; N moderado. `time` de npm es la fecha de publicación (available_at). |
| K2-21 Wikipedia | `wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/<Art>/daily/<ini>/<fin>` | 200, diario desde 2015-07 | granularidad diaria (no horaria) en esta ruta; available_at = fin del día UTC. Hay que testear lead-lag contra precio. |
| K2-22 changelog API | `raw.githubusercontent.com/binance/binance-spot-api-docs/master/CHANGELOG.md` (137 KB, fechas por entrada); la página developers.binance.com responde 202 vacía | 200 | historial completo con fechas; Wayback no hace falta. Tipos de cambio (rate-limit, endpoint nuevo) se clasifican por texto: N chico, exploratorio. |
| K2-23 CT logs | `https://crt.sh/?q=%25.<dominio>&output=json` | 200 (1.6 MB para uniswap.org), con `not_before` (emisión) | retro parcial; lista de dominios por proyecto manual. crt.sh puede dar timeouts con consultas grandes. |
| K2-24 burns | BNB: `bnbburn.info` (200, calendario de auto-burn) y transferencias a 0x…dEaD vía BigQuery (`crypto_ethereum.token_transfers`) o RPC; BscScan API devuelve HTML sin key | parcial | las fechas del auto-burn trimestral de BNB están publicadas; otras burns requieren BigQuery (cupo T5 400 GB, usar `harness.data.bigquery.query`). |

Riesgos de causalidad: K2-19 (timestamp del bloque ≠ momento en que se sabe el tamaño exacto, usar el cierre de la vela posterior), K2-21 (pageview diario se conoce al cierre del día), K2-22/K2-23 (fecha del commit/certificado, no del hallazgo público).
