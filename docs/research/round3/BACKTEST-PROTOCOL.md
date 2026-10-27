# Ronda 3 — Protocolo de backtest e2e de las 100 hipótesis

> Canal del Hub: `opentrading-100-hacks` · TL: `sockeye-tl` · Arranque: 2026-10-27
> Decisión de la persona: **se prueban las 100 hipótesis de punta a punta**
> (incluidas las 7 que K5 descartó por redundancia y las research-only). Una
> hipótesis solo se descarta con un test o con la evidencia documentada de que
> los datos no existen ni se pueden conseguir.

## Línea roja (igual que §4g)

Solo datos públicos/observables o comprados legalmente a un vendor. Nada de
insider/MNPI, acceso no autorizado, explotar vulnerabilidades ni MEV contra usuarios.
Ningún secreto (API keys, credenciales) se escribe en el repo, en logs ni en el
Hub: se leen de variables de entorno y se referencian por nombre.

## Infraestructura compartida (la construye H)

- **Código:** `research/round3/harness/` (paquete Python). Scripts por hipótesis en
  `research/round3/tests/<ID>.py` (p. ej. `K3-07.py`).
- **Entorno:** venv compartido en `~/.cache/opentrading-research/venv`
  (pandas, numpy, scipy, statsmodels, pyarrow, requests). Fuera del repo.
- **Caché de datos:** `~/.cache/opentrading-research/data/<fuente>/...` en parquet,
  compartida entre worktrees. Descargas idempotentes, con lock de archivo, para que
  dos testers no bajen lo mismo a la vez. Los datos **no** se commitean.
- **Resultados:** `research/round3/results/<ID>.json` + una línea en
  `research/round3/results/<bloque>.md`. Sí se commitean.

## Batería obligatoria (la misma para las 100)

Toda señal se define **causalmente**: en t solo se usa información disponible en t,
incluido el retraso de publicación del dato (p. ej. COT se publica el viernes con
datos del martes, CPI a las 8:30 ET).

1. **Event-study** si la hipótesis es de evento: CAR por horizonte con placebo de
   fechas aleatorias (mismo número de eventos, mismo régimen).
2. **IC continuo** (Spearman señal → retorno forward) en los horizontes de la ficha
   (por defecto 1d, 3d y 7d): **solapado y NO solapado**. Manda el no solapado.
3. **Permutación / bloque-bootstrap** del IC no solapado: p-valor con ≥1000 réplicas.
4. **OOS:** primer 60 % in-sample y último 40 % out-of-sample, o walk-forward. El
   signo y el orden de magnitud tienen que sostenerse en OOS.
5. **Control por volatilidad realizada:** el IC parcial controlando por la vol
   realizada no debe desaparecer (descarta que la señal sea vol disfrazada).
6. **P&L neto:** regla simple derivada de la ficha, 0.08 % de costo round-trip más
   funding cuando aplique, tamaño fijo; Sharpe, maxDD, retorno anual, n trades;
   partido en BULL/BEAR (200dMA).
7. **Comparaciones múltiples:** reportar cuántas variantes se probaron; no elegir la
   mejor a posteriori sin decirlo.

## Veredictos

| Veredicto | Criterio |
|---|---|
| ✅ EDGE | IC no solapado con p<0.05 por permutación, mismo signo en OOS, sobrevive al control por vol y P&L neto > 0. |
| 🟡 DÉBIL-REAL | Pasa algunos tests (p. ej. no solapado significativo) pero falla OOS, costos o vol. Sirve como feature. |
| ❌ REFUTADA | Null limpio, efecto solo en ventanas solapadas, signo invertido respecto del mecanismo o placebo igual de fuerte. |
| ⛔ DATA-GATED | No hay datos tras agotar las fuentes. Debe listar cada fuente intentada (gratis, alternativa, vendor/trial) con su resultado (URL, error, precio). |
| 🔬 RESEARCH-ONLY | Señal sub-minuto: se testea igual si los datos existen; se marca no ejecutable por el scheduler. |

Un ✅ o 🟡 lo **re-corre el revisor R** de forma independiente antes de aceptarlo.

## Datos difíciles: búsqueda exhaustiva

Orden: (1) API pública del venue; (2) dumps gratis (data.binance.vision, GH
Archive, Wayback Machine, Kaggle/HuggingFace, repos de GitHub, papers con datos);
(3) muestras gratis o trials de vendors (Tardis, Laevitas, Amberdata, Kaiko,
Coinglass, CryptoQuant, Glassnode, Dune); (4) **compra**: nadie compra nada. Se
reporta al TL vendor, dataset, cobertura y precio, y el TL le pide aprobación a la
persona con el monto.

## BigQuery (tope total 1 TB, tier gratis)

- Siempre `dry_run` antes de ejecutar y `maximum_bytes_billed` en cada consulta.
- Registrar cada consulta en `~/.cache/opentrading-research/bq-ledger.csv`
  (fecha, tester, ID, GB) y no superar el cupo: T4 400 GB, T5 400 GB, resto 50 GB c/u.
- Hoy no hay credenciales de GCP en la máquina. Si BigQuery es imprescindible,
  intentar primero RPC público o subgraph; si no alcanza, marcar
  `waiting: bigquery-credentials` y seguir con las demás.

## Reparto de las 100 hipótesis

| Tester | Fuente de datos | Hipótesis |
|---|---|---|
| T1 | Perps CEX: funding, OI, liquidaciones, ratios (Binance/Bybit/OKX) | K1-01, K1-02, K1-03, K1-04, K1-05, K1-06, K1-11, K1-12, K1-13, K1-14, K1-18, K1-19, K1-20, K1-21, K1-22, K1-24, K3-03, K3-24, K2-25, K4-20 (20) |
| T2 | Opciones/vol (Deribit) y perps DEX (Hyperliquid, GMX) | K1-07, K1-08, K1-09, K1-10, K1-15, K1-16, K1-17, K1-23, K1-25, K3-01, K3-02, K3-05, K3-06, K3-25, K4-23 (15) |
| T3 | Macro, TradFi y calendario (CFTC, CME, FRED, Fed/BLS, ETFs, índices) | K3-04, K3-07, K3-08, K3-09, K3-10, K3-11, K3-12, K3-13, K3-14, K3-15, K3-16, K3-17, K3-18, K3-19, K3-20, K3-21, K3-22, K3-23, K2-12 (19) |
| T4 | On-chain DeFi (lending, oráculos, LST, bridges, L2, gas, gobernanza) | K4-01 … K4-19, K4-21, K4-22, K4-24, K4-25 (23) |
| T5 | Timing y metadata pública (anuncios, status pages, GitHub, gobernanza, EDGAR, registries, CT logs) | K2-01 … K2-11, K2-13 … K2-24 (23) |

H valida el harness con K3-07 y K3-12 (que después T3 da por cerradas tras revisar).

## Coordinación por el Hub

- Cada miembro reporta en su `work_thread_id` del canal, mencionando al TL:
  inicio, bloqueos (con la acción, el error exacto y lo que falta), cada 5
  hipótesis cerradas y la entrega final.
- Los testers **esperan** el aviso de H con el commit del harness
  (`waiting_for='agent'`), luego hacen `git merge <commit>` en su worktree.
- Commits chicos en la rama de cada worktree; **no push**. El TL integra.
- Dudas de alcance o compras → al TL por el hilo, nunca directo a la persona.
